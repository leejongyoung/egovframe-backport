"""4.3.2 Data Access의 보관 근거 또는 격리한 MyBatis 삽입 두 건을 대조한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import native_compare, receipt_archive, repeat_build, runtime43_tests
from tools.phase2 import ROOT
from tools.recovery43 import COMMIT
from verification.runtime.native import run as native
from verification.runtime.native.run import read_log


DATA = 'org.egovframe.rte.psl.dataaccess'
PROJECTS = DATA, 'org.egovframe.rte.psl.data.jpa', 'org.egovframe.rte.bat.core'
HANDLERS = DATA + '.ibatis.RowHandlerTest', DATA + '.mybatis.ResultHandlerMapperTest'
# 34c80d0f: Maven이 시험 전에 복사한 입력과 실행 뒤의 파일을 구분한다.
OUTPUT = Path(runtime43_tests.ROW_OUTPUT).name
INPUTS = {
    OUTPUT: '910bb5be015985db11d9ee19b8d8a7377630b567feb3dc23967f3aca2291c9d3',
    'iBATIS-SqlMaps-2_en.pdf': 'ff9a896dc7f75f44961595e6b3b8e47f852848aeb498803bbf7034d6469aea18',
    'index-all.html': '49fa920be7cf9734d071b59defdb857ac83e94b71835170306bace1cf334cd7e',
}


SUITE = DATA + '.mybatis.ParameterMapTest'
METHODS = {'testParameterMapInsert': 96, 'testParameterMapInsertWithNullValue': 120}
JAVA = Path('Persistence') / DATA / 'src/test/java' / (SUITE.replace('.', '/') + '.java')
# 34c80d0f: 소스와 Surefire 클래스 경로의 입력 양쪽을 확인한다.
RESOURCES = {
    'sqlmap/mappers/testcase-parametermap.xml': 'c0a2ebb0c27983ee90e46f3e94da5a3aa34875416838827014037e1bd7fad846',
    'testdata/sample_schema_ddl_hsql.sql': 'e9c9b682e793f9aca789349356674cf73edab84ae5f2be5cb27f273cd0110635',
    'testdata/sample_schema_initdata_hsql.sql': '793d1c2d03953b54c034469adca38b2ec3481a22a0bdf896604a34047321e059',
    'spring/jdbc.properties': 'bb10fd031a1404aa10c1dc13cf0979b3a2c39e75903fe2722fd66f0616d1484d',
}


def hosted(path, variant):
    pins = native_compare.sources()
    pin = native_compare.DIAGNOSTIC if variant == 'diagnostic' else native_compare.RUNS[variant]
    record = receipt_archive.approved(pin['id'], pin['attempt'], pins)
    job = record['jobs'][f"{variant}-windows-line43-{pin['attempt']}"]
    summary, data = receipt_archive.read_job(path, record, job, pins['line43'])
    projects = summary['projects']
    result = dict(evidence='archived-windows-x64', run=record['run'], attempt=record['attempt'],
                  commit=pins['line43']['commit'], zip_sha256=job['zip_sha256'], exit_code=job['maven_exit'],
                  projects={name: projects[name] for name in PROJECTS}, cases=None)
    if variant == 'original':
        return result  # 원본 ZIP에는 메서드 목록이 없다.
    diagnostic = data.pop('diagnostic') if variant == 'diagnostic' else None
    native_compare.check_cases(data, projects, 'windows', 'line43', native_compare.patches('line43'))
    cases = {}
    for issue in data['issues']:
        if issue['module'] != DATA:
            continue
        method = issue['name']
        if (method not in METHODS or method in cases or issue['classname'] != SUITE or
                issue['line'] != METHODS[method] or issue['status'] != 'error' or
                issue['type'] != 'org.springframework.jdbc.BadSqlGrammarException' or
                issue['cause'] != 'org.hsqldb.HsqlException' or
                variant == 'diagnostic' and diagnostic[method] != ['sql-execute']):
            raise ValueError('Windows 삽입 오류 근거 불일치')
        cases[method] = dict(status='error', line=issue['line'], stage='sql-execute' if diagnostic else None,
                             sqlstate=None, vendor=None, readback=None)
    if cases.keys() != METHODS.keys():
        raise ValueError('Windows 삽입 오류 누락')
    result['cases'] = cases
    return result


def archives(paths):
    runs = {variant: hosted(path, variant)
            for variant, path in zip(('original', 'control', 'diagnostic'), paths, strict=True)}
    # 원본의 집계 일치와 나머지 두 실행에서 확인한 사례 ID 일치를 구분한다.
    if any(run['commit'] != COMMIT or run['projects'][DATA] != runs['original']['projects'][DATA]
           for run in runs.values()):
        raise ValueError('Windows Data Access 원본·집계 불일치')
    return dict(runs=runs, control_diagnostic_error_ids=[f'{SUITE}#{name}' for name in METHODS],
                native_repeat=None, decision='HOLD')


def insert_marker(lines, method, status):
    markers = [line for line in lines if 'EGOV_SQL' in line]
    if not markers:
        return None
    if len(markers) != 1 or status != 'error':
        raise ValueError('삽입 표식 중복 또는 상태 불일치')
    match = re.fullmatch(r'EGOV_SQL (\w+) ([0-9A-Z]{5}|-) (-|0|-?[1-9][0-9]{0,9})', markers[0])
    if not match or match[1] != method or (match[3] == '-' and match[2] != '-'):
        raise ValueError('삽입 표식 형식·사례 불일치')
    vendor = None if match[3] == '-' else int(match[3])
    if vendor is not None and not -(2**31) <= vendor < 2**31:
        raise ValueError('JDBC 오류 번호 범위 초과')
    return dict(sqlstate=None if match[2] == '-' else match[2], vendor=vendor)


def observation(case, method, status, replay):
    lines = [line for node in case.iterfind('system-err') for line in (node.text or '').splitlines()
             if any(tag in line for tag in ('EGOV_INSERT', 'EGOV_SQL', 'EGOV_READBACK'))]
    insert = insert_marker(lines, method, status)
    readback = f'EGOV_READBACK {method}'
    result = dict(status=status, insert=insert, readback=None)
    # 과거 단건 XML에서는 삽입 반환 여부를 소급하지 않는다.
    if replay or any('EGOV_INSERT' in line for line in lines):
        start, returned = f'EGOV_INSERT {method} start', f'EGOV_INSERT {method} returned'
        stages = [start, returned, readback]
        if insert:
            if len(lines) != 2 or lines[0] != start:
                raise ValueError('삽입 예외 표식 순서 불일치')
        elif (lines != stages[:len(lines)] or (status == 'passed') != (lines == stages)
              or (status == 'skipped' and lines)):
            raise ValueError('삽입·조회 표식 순서 또는 결과 불일치')
        result['insert_status'] = 'returned' if returned in lines else status if lines else None
    elif not insert and lines not in ([], [readback]):
        raise ValueError('조회 단언 표식·사례 불일치')
    if any('EGOV_READBACK' in line for line in lines):
        if status != 'passed' or lines[-1] != readback:
            raise ValueError('조회 단언 표식·사례 불일치')
        result['readback'] = '8/8'
    return result


def sql_report(xml, exit_code, *, replay=False):
    suite = ET.fromstring(xml)
    props = {p.get('name'): p.get('value', '') for p in suite.iterfind('properties/property')}
    if (suite.tag != 'testsuite' or suite.get('name') != SUITE or suite.get('flakes', '0') != '0'
            or not props.get('java.version', '').startswith('1.8.') or props.get('test') != SUITE):
        raise ValueError('JDK 8 선별 시험 근거 필요')
    cases = {}
    for case in suite.iterfind('testcase'):
        method = case.get('name')
        outcomes = [node.tag for node in case if node.tag not in ('system-out', 'system-err')]
        if (case.get('classname') != SUITE or method not in METHODS or method in cases or 'status' in case.attrib
                or len(outcomes) > 1 or (outcomes and outcomes[0] not in ('failure', 'error', 'skipped'))):
            raise ValueError('사례·상태·재시도 불일치')
        status = outcomes[0] if outcomes else 'passed'
        cases[method] = observation(case, method, status, replay)
    counts = {field: sum(c['status'] == status for c in cases.values())
              for field, status in [('errors', 'error'), ('failures', 'failure'), ('skipped', 'skipped')]}
    if (cases.keys() != METHODS.keys() or suite.get('tests') != str(len(cases))
            or any(suite.get(field) != str(n) for field, n in counts.items())
            or exit_code != int(bool(counts['errors'] or counts['failures']))):
        raise ValueError('삽입 사례·Maven 종료·XML 집계 불일치')
    system = props.get('os.name', '')
    os_name = 'Windows' if system.startswith('Windows ') else 'Linux' if system == 'Linux' else 'other'
    result = dict(os=os_name, exit_code=exit_code, cases=cases)
    if replay:
        expected = {'file.encoding': 'UTF-8', 'user.language': 'en', 'user.country': 'US',
                    'user.timezone': 'Asia/Seoul', 'os.arch': 'amd64' if os_name == 'Windows' else 'aarch64'}
        if (any(props.get(key) != value for key, value in expected.items())
                or not re.fullmatch(r'1\.8\.0_[0-9]+', props['java.version'])):
            raise ValueError('선별 시험 JVM 설정 불일치')
        result['jdk'] = props['java.version']
    return result


RUN = r'''
set -euo pipefail
export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul MAVEN_SKIP_RC=true
export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
export JAVA_TOOL_OPTIONS="-Duser.home=$HOME -Dfile.encoding=UTF-8 -Duser.language=en -Duser.country=US -Duser.timezone=Asia/Seoul"
mkdir "$HOME" /tmp/source /tmp/repo
cd /tmp/source
tar -xf /source.tar
cp /test.java "$1"
cp -R /cache/. /tmp/repo/
cp -Rn /surefire/. /tmp/repo/org/apache/maven/surefire/
module="Persistence/$2"
check() { (cd "$module/$1/META-INF" && printf '%s\n' "$2" | sha256sum --check --status -); }
check src/test/resources "$4"
status=0
mvn -V -B -ntp -o -fae -Dstyle.color=never -s /settings.xml -gs /settings.xml \
    -Dmaven.repo.local=/tmp/repo -pl ":$2" -am "-Dtest=$3" -Dsurefire.failIfNoSpecifiedTests=false \
    clean test >/tmp/maven.log 2>&1 || status=$?
grep -q '^Apache Maven 3\.9\.16 ' /tmp/maven.log
check target/test-classes "$4"
reports=(*/*/target/surefire-reports/TEST-*.xml)
test "${#reports[@]}" = 1
cat "$module/target/surefire-reports/TEST-$3.xml"
exit "$status"
'''


def replay_source(work, label, duplicate):
    if label == 'diagnostic':
        patch = Path(__file__).with_name('windows-sql.patch').read_bytes().replace(b'\r\n', b'\n')
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error', '-'], input=patch,
                       cwd=work, env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(work.parent)},
                       check=True, stderr=subprocess.DEVNULL)
    source = (work / JAVA).read_bytes()
    # 두 사본 모두 원래 단언을 유지하고 HSQL의 빈 문자열·센티널과 미지정 네 열까지 대조한다.
    check = b'        checkResult(vo, resultVO);'
    nullable = b'        //assertNull(resultVO.getComm());'
    before, after = b'        // insert\n', b'        // select\n'
    if (source.count(check) != 1 or source.count(nullable) != 1
            or source.count(before) != len(METHODS) or source.count(after) != len(METHODS)):
        raise ValueError('삽입·조회 단언 위치 불일치')
    for method in METHODS:
        marker = f'        System.err.println("EGOV_INSERT {method} '.encode()
        source = source.replace(before, marker + b'start");\n', 1)
        source = source.replace(after, marker + b'returned");\n', 1)
    source = source.replace(check, check + b'\n        System.err.println("EGOV_READBACK testParameterMapInsert");')
    source = source.replace(nullable, check +
                            b'\n        System.err.println("EGOV_READBACK testParameterMapInsertWithNullValue");')
    if duplicate:
        source, n = re.subn(rb'(?m)^ +empMapper\.insertEmp\([^\n]+;\n', rb'\g<0>\g<0>', source)
        if n != (2 if label == 'baseline' else 1):
            raise ValueError('음성 대조 호출 수 불일치')
    return source


def comparison(runs, system, duplicate):
    if any(run['os'] != system for run in runs.values()) or runs['baseline']['jdk'] != runs['diagnostic']['jdk']:
        raise ValueError('격리 OS·JDK 불일치')
    if any(case['insert'] for case in runs['baseline']['cases'].values()):
        raise ValueError('계측 전 진단 표식 발견')
    if duplicate and any(not case['insert'] or case['insert']['vendor'] is None
                         for case in runs['diagnostic']['cases'].values()):
        raise ValueError('음성 대조 진단 누락')
    evidence = 'local-linux-arm64' if system == 'Linux' else 'native-windows-x64'
    matches = {f'{SUITE}#{method}': all(runs['baseline']['cases'][method][key] ==
                                       runs['diagnostic']['cases'][method][key]
                                       for key in ('status', 'insert_status', 'readback'))
               for method in METHODS}
    return dict(evidence=evidence, commit=COMMIT, duplicate=duplicate, runs=runs, matching_outcomes=matches)


def repeated(first, second):
    if (any(first[key] != second[key] for key in ('evidence', 'commit', 'duplicate'))
            or first['runs']['baseline']['jdk'] != second['runs']['baseline']['jdk']):
        raise ValueError('반복 비교 실행 조건 불일치')
    stable = {label: {f'{SUITE}#{method}': run['cases'][method] == second['runs'][label]['cases'][method]
                      for method in METHODS}
              for label, run in first['runs'].items()}
    return dict(evidence=first['evidence'], commit=COMMIT, duplicate=first['duplicate'],
                rounds=[first, second], stable=stable, decision='HOLD')


def compare(duplicate):
    build = ROOT / 'build'
    image = (build / 'phase9/12/line43-arm64.iid').read_text().strip()
    if not os.getuid() or not os.getgid() or not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise ValueError('일반 사용자와 로컬 이미지 필요')
    parent = build / 'phase14/16'
    parent.mkdir(parents=True, exist_ok=True)
    runs = {}
    with tempfile.TemporaryDirectory(dir=parent) as directory:
        work = Path(directory)
        archive = work / 'source.tar'
        subprocess.run(['git', '-C', build / 'phase5/runtime/objects.git', 'archive',
                        f'--output={archive}', COMMIT], check=True, stderr=subprocess.DEVNULL)
        subprocess.run(['tar', '-xf', archive, '-C', work, JAVA], check=True, stderr=subprocess.DEVNULL)
        command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
                   '--log-driver=none', '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
                   '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,size=1g,mode=1777']
        for src, dst in [(archive, 'source.tar'), (work / 'test.java', 'test.java'),
                         (ROOT / 'verification/web-sample/settings.xml', 'settings.xml'),
                         (build / 'phase7/maven43', 'cache'),
                         (build / 'phase7/maven-control43/org/apache/maven/surefire', 'surefire')]:
            command.extend(['--mount', f'type=bind,src={src},dst=/{dst},readonly'])
        inputs = '\n'.join(f'{digest}  {name}' for name, digest in RESOURCES.items())
        command.extend(['--entrypoint', '/usr/bin/env', image, '-i', '/bin/bash', '-c', RUN,
                        'bash', JAVA, DATA, SUITE, inputs])
        for label in ('baseline', 'diagnostic'):
            (work / 'test.java').write_bytes(replay_source(work, label, duplicate))
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            runs[label] = sql_report(result.stdout, result.returncode, replay=True)
    return comparison(runs, 'Linux', duplicate)


def windows_compare():
    if (sys.platform != 'win32' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or os.environ.get('RUNNER_ARCH') != 'X64' or os.environ.get('LINE') != 'line43'):
        raise ValueError('Windows x64 line43 전용')
    base = Path(os.environ['BASE']).resolve(strict=True)
    cache = base / 'work/repo'
    native.check_providers('line43', cache)
    runs = {}
    with tempfile.TemporaryDirectory(dir=base) as directory:
        archive = Path(directory) / 'source.tar'
        pin, files = repeat_build.archive_source('line43', base / 'objects.git', archive)
        if pin['commit'] != COMMIT:
            raise ValueError('원본 커밋 불일치')
        for label in ('baseline', 'diagnostic'):
            with tempfile.TemporaryDirectory(dir=base) as folder:
                work = Path(folder)
                source, repo, log = work / 's', work / 'r', work / 'maven.log'
                repeat_build.extract(archive, source, files)
                test = source / JAVA
                test.write_bytes(replay_source(source, label, False))
                shutil.copytree(cache, repo)
                command = [str(base / 'maven/bin/mvn.cmd'), '-V', '-B', '-ntp', '-o', '-fae',
                           '-Dstyle.color=never', '-s', native.SETTINGS, '-gs', native.SETTINGS,
                           f'-Dmaven.repo.local={repo}', '-pl', ':' + DATA, '-am', '-Dtest=' + SUITE,
                           '-Dsurefire.failIfNoSpecifiedTests=false', 'clean', 'test']
                # SDK 컴파일러와 격리 확인 문구는 JSON 표준 출력에서 분리한다.
                stdout = os.dup(1)
                try:
                    os.dup2(2, 1)
                    code = native.windows.run(command, source, native.environment(work, source), log)
                finally:
                    os.dup2(stdout, 1)
                    os.close(stdout)
                module = source / 'Persistence' / DATA
                for folder in ('src/test/resources', 'target/test-classes'):
                    for name, digest in RESOURCES.items():
                        path = module / folder / 'META-INF' / name
                        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                            raise ValueError('HSQL 입력 불일치')
                report = module / f'target/surefire-reports/TEST-{SUITE}.xml'
                if (list(source.glob('*/*/target/surefire-reports/TEST-*.xml')) != [report]
                        or not re.search(r'^Apache Maven 3\.9\.16 ', read_log(log), re.M)):
                    raise ValueError('선별 실행 근거 불일치')
                runs[label] = sql_report(report.read_bytes(), code, replay=True)
    return comparison(runs, 'Windows', False)


def report_status(result):
    return int(result['exit_code'] != 0 or any(c['status'] != 'passed' for c in result['cases'].values()))


def fixture(path, *, count_lines=False):
    if not path.is_file():
        return {'present': False}
    result = {'present': True, 'bytes': path.stat().st_size}
    with path.open('rb') as stream:
        if count_lines:
            digest = hashlib.sha256()
            lines = 0
            for chunk in iter(lambda: stream.read(65536), b''):
                digest.update(chunk)
                lines += chunk.count(b'\n')
            result['lf'] = lines
        else:
            digest = hashlib.file_digest(stream, 'sha256')
    result['tag_bytes'] = digest.hexdigest() == INPUTS[path.name]
    return result


def diagnose(source, kind, text, exit_code):
    paths, modules = runtime43_tests.inventory(source, kind, after=True)
    build, rows = runtime43_tests.reactor(text, modules, exit_code, require_clean=True)
    projects = {}
    for name in PROJECTS:
        row = runtime43_tests.project(paths[name], modules[name], rows[name], strict=True)
        # 원문 예외·경로·출력 내용은 내보내지 않는다. 예외 형식과 행은 cases.json에서 확인한다.
        suites = modules[name]['suites']
        issues = []
        for issue in row.pop('exceptions'):
            owner, _, method = issue['case'].partition('#')
            case = issue['case'] if method in suites.get(owner, ()) else None
            issues.append({'case': case, 'status': issue['outcome']})
        projects[name] = {**row, 'issues': issues}

    order = [m[1] for m in re.finditer(r'^\[INFO] Running (\S+)$', text, re.M) if m[1] in HANDLERS]
    output = source / runtime43_tests.ROW_OUTPUT
    copies = paths[DATA] / 'target/test-classes/META-INF/testdata'
    inputs = {name: fixture(copies / name) for name in INPUTS}
    final = fixture(output, count_lines=True)
    return {'kind': kind, 'build': build, 'projects': projects, 'handler_order': order,
            'test_classes': inputs, 'source_after': final}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--source', type=Path, help='기존 전체 시험 루트')
    mode.add_argument('--artifact', type=Path, help='보관한 Windows 4.3.2 진단 ZIP')
    mode.add_argument('--control-artifact', type=Path, help='보관한 Windows 4.3.2 대조군 ZIP')
    mode.add_argument('--archives', type=Path, nargs=3, metavar=('ORIGINAL', 'CONTROL', 'DIAGNOSTIC'),
                      help='Windows 4.3.2 원본·대조군·진단 ZIP의 집계와 확인 가능한 사례 ID 비교')
    mode.add_argument('--windows-compare', action='store_true', help='격리한 호스팅 Windows 사본 두 개 비교')
    mode.add_argument('--sql-xml', type=Path, help='두 삽입만 선별한 Surefire XML')
    mode.add_argument('--compare', action='store_true', help='로컬 격리 사본에서 계측 전후 비교')
    parser.add_argument('--repeat', action='store_true', help='독립 사본으로 두 번째 비교 후 사례별 변동 판독')
    parser.add_argument('--duplicate', action='store_true', help='양쪽에서 같은 삽입을 반복하는 별도 음성 대조')
    parser.add_argument('--kind', choices=('original', 'native'))
    parser.add_argument('--log', type=Path)
    parser.add_argument('--exit-code', type=int, choices=(0, 1))
    args = parser.parse_args(argv)
    if (args.duplicate and not args.compare or args.repeat and not (args.compare or args.windows_compare)
            or bool(args.source) != bool(args.kind)
            or bool(args.source) != bool(args.log) or bool(args.source or args.sql_xml) != (args.exit_code is not None)):
        parser.error('실행별 입력 옵션을 확인하세요.')
    try:
        if args.archives:
            result = archives(args.archives)
            status = max(run['exit_code'] for run in result['runs'].values())
        elif args.artifact or args.control_artifact:
            result = hosted(args.artifact or args.control_artifact, 'control' if args.control_artifact else 'diagnostic')
            status = report_status(result)
        elif args.sql_xml:
            result = sql_report(args.sql_xml.read_bytes(), args.exit_code)
            status = report_status(result)
        elif args.compare or args.windows_compare:
            execute = windows_compare if args.windows_compare else lambda: compare(args.duplicate)
            result = execute()
            status = max(map(report_status, result['runs'].values()))
            if args.repeat:
                second = execute()
                result = repeated(result, second)
                status = max(status, *map(report_status, second['runs'].values()))
        else:
            result = diagnose(args.source, args.kind, read_log(args.log), args.exit_code)
            status = int(result['build'] != 'SUCCESS' or
                         any(row['classification'] != 'passed' for row in result['projects'].values()) or
                         sorted(result['handler_order']) != sorted(HANDLERS) or
                         not all(item.get('tag_bytes') for item in result['test_classes'].values()) or
                         result['source_after'].get('bytes', 0) <= 1_000_000 or result['source_after']['tag_bytes'])
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError,
            native.RunnerError, ET.ParseError) as error:
        print(f'실행 입력·로그·XML 대조 불가: {type(error).__name__}', file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return status


if __name__ == '__main__':
    sys.exit(main())
