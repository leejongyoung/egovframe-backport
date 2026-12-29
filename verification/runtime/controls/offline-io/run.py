"""Beta-2 파일 처리 URL 입력을 대조하고 새 사본에서만 로컬 입력 시험을 실행한다."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from tools.excel_coverage import OUTCOMES, beta_inventory
from tools.phase2 import ROOT
from tools.runtime43_tests import tree_sha256
from tools.windows_cases import MODULE, PACKAGE, REVISION, TESTS, windows_methods
from verification.runtime.native.run import apply_controls


BUILD = ROOT / 'build'
JAVA = TESTS / 'FilehandlingServiceTest.java'
SUITE = PACKAGE + '.' + JAVA.stem
PATCH = Path(__file__).resolve().parents[1] / 'beta-offline-io.patch'
PATCH_SHA = '5320acce2799043246f1e7910df94407078e8f9c50c65ea5fe4e789c2aa49f88'
# 루트·모듈 POM과 파일 처리 모듈 src/ 전체. 두 입력은 JAVA 한 파일만 다르다.
TREES = {'original': '71393f39e36b629a2e66e9f2df5b2309705ca71e7736eabeb54ee75995d0e952',
         'control': '510f56e137d73f12cc2609136174f71942e5a903373852447a96fbb8cc3d388b'}
METHODS = ('testIOUtils', 'testLineIterator', 'testUserAuthentication', 'testCaching', 'testCaching1', 'testCaching3')
SELECTOR = JAVA.stem + '#' + '+'.join(METHODS)
STREAM = SUITE + '#testIOUtils'
RUNTIME = {'os.name': 'Linux', 'os.arch': 'aarch64', 'java.specification.version': '17'}


def audit(source, kind):
    hashes = {}
    for path in (source / 'pom.xml', source / MODULE / 'pom.xml', *(source / MODULE / 'src').rglob('*')):
        if path.is_symlink():
            raise ValueError(f'소스에 심볼릭 링크가 있습니다: {path.name}')
        if path.is_file():
            hashes[path.relative_to(source).as_posix()] = sha256(path.read_bytes()).hexdigest()
    digest = tree_sha256(hashes)
    if digest != TREES[kind]:
        raise ValueError(f'Beta-2 {kind} POM·파일 처리 소스 불일치')
    # 고정된 태그의 실제 입력 위치만 분류한다. URL import나 라이선스 안내문은 호출이 아니다.
    sites = {}
    method = None
    for number, line in enumerate((source / JAVA).read_text(encoding='utf-8').splitlines(), 1):
        if match := re.search(r'public void (\w+)\(', line):
            method = match[1]
        for call, origin in (('new URL(', 'https'), ('.getResource(', 'classpath'), ('.getURL(', 'local-vfs'),
                             ('new ByteArrayInputStream(expected.getBytes(', 'memory-utf8')):
            if call in line:
                sites[method] = {'input': origin, 'line': number}
    if set(sites) != set(METHODS):
        raise ValueError('URL 관련 시험 목록 불일치')
    return dict(kind=kind, files=len(hashes), tree_sha256=digest, test_sha256=hashes[JAVA.as_posix()], sites=sites)


def prepare(work, run):
    git = ['git', '--no-replace-objects', '--no-lazy-fetch', '-C', BUILD / 'phase5/runtime/objects.git',
           '-c', 'core.autocrlf=false']
    if subprocess.check_output([*git, 'rev-parse', 'refs/tags/v5.1.0-Beta-2^{commit}'], text=True).strip() != REVISION:
        raise ValueError('Beta-2 태그 불일치')
    if sha256(PATCH.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != PATCH_SHA:
        raise ValueError('기존 Beta-2 대조 패치 불일치')
    archive = work / 'source.tar'
    paths = ['pom.xml', MODULE.as_posix()]
    subprocess.run([*git, 'archive', '-o', archive, REVISION, *([] if run else paths)], check=True)
    source = work / 'overlay'
    source.mkdir()
    subprocess.run(['tar', '-xf', archive, '-C', source, *paths], check=True)
    original = audit(source, 'original')
    patches = apply_controls(source, 'line51')
    if patches != {PATCH.name: PATCH_SHA}:
        raise ValueError('파일 처리 외 대조 패치 혼입')
    return dict(original_input=original, control_input=audit(source, 'control'), patches=patches)


def suite_cases(suite, owner, required):
    properties = suite.findall('properties/property')
    props = {p.get('name'): p.get('value') for p in properties}
    if (len(props) != len(properties) or any(props.get(k) != v for k, v in required.items())
            or ('test' not in required and ('test' in props or 'egov.offline.control' in props))):
        raise ValueError(f'{owner}: 실행 속성 중복·불일치')
    results = {}
    for case in suite.findall('testcase'):
        cls = case.get('classname', '')
        key = f"{cls}#{case.get('name')}"
        states = [node.tag for node in case if node.tag not in ('system-out', 'system-err')]
        if (cls.partition('$')[0] != owner or key in results or len(states) > 1
                or states and states[0] not in OUTCOMES):
            raise ValueError(f'{key}: 다른 시험·중복·재시도 또는 결과 유형 불일치')
        results[key] = states[0] if states else 'passed'
    counts = Counter(results.values())
    if (suite.tag != 'testsuite' or suite.get('name') != owner or not results
            or suite.get('tests') != str(len(results)) or suite.get('flakes', '0') != '0'
            or any(suite.get(field) != str(counts[state]) for state, field in OUTCOMES.items())):
        raise ValueError(f'{owner}: 시험 명단·집계 불일치')
    return results


def outcomes(xml):
    required = {**RUNTIME, 'basedir': '/tmp/control/' + MODULE.as_posix(),
                'test': SELECTOR, 'egov.offline.control': PATCH_SHA}
    results = suite_cases(ET.fromstring(xml), SUITE, required)
    if results.keys() != {f'{SUITE}#{method}' for method in METHODS}:
        raise ValueError('선별 시험 명단 불일치')
    return {key.partition('#')[2]: state for key, state in results.items()}


def external_failure(suite, line):
    error = suite.find(f"testcase[@classname='{SUITE}'][@name='testIOUtils']/error")
    frame = f'at {SUITE}.testIOUtils({JAVA.name}:{line})'
    if (error is None or error.get('type') != 'java.net.UnknownHostException'
            or error.get('message') != 'commons.apache.org'
            or not any(row.strip() == frame for row in (error.text or '').splitlines())):
        raise ValueError('외부 주소 해석 오류와 원본 위치 불일치')
    return dict(type=error.get('type'), host=error.get('message'), line=line)


def retained(source, kind):
    inputs = audit(source, kind)
    module = source / MODULE
    inventory = beta_inventory(module)
    reports = module / 'target/surefire-reports'
    expected = {f'TEST-{owner}.xml': owner for owner in inventory['suites']}
    if {path.name for path in reports.glob('TEST-*.xml')} != expected.keys():
        raise ValueError(f'{kind}: 소스 선언과 XML 목록 불일치')
    required = {**RUNTIME, 'basedir': str(module.resolve()), 'java.version': '17.0.20.1'}
    cases, hashes = {}, {}
    evidence = dict(source=inputs, xml=len(expected))
    for name, owner in expected.items():
        xml = (reports / name).read_bytes()
        hashes[name] = sha256(xml).hexdigest()
        suite = ET.fromstring(xml)
        cases.update(suite_cases(suite, owner, required))
        if kind == 'original' and owner == SUITE and cases.get(STREAM) == 'error':
            evidence['external_failure'] = external_failure(suite, inputs['sites']['testIOUtils']['line'])
    if sorted(cases) != inventory['methods']:
        raise ValueError(f'{kind}: @Test 선언과 XML의 클래스#메서드 불일치')
    evidence.update(xml_tree_sha256=tree_sha256(hashes), totals=dict(Counter(cases.values())))
    return cases, evidence


def comparison(original, control, windows):
    if original.keys() != control.keys() or STREAM not in original or not windows <= original.keys():
        raise ValueError('원본·대조군 시험 ID 불일치')
    changed, unexpected = {}, {}
    ids = sorted(original)
    for key in ids:
        state = 'skipped' if key in windows else 'passed'
        pair = (original[key], control[key])
        if pair[0] != pair[1]:
            changed[key] = pair
        expected = ('error', 'passed') if key == STREAM else (state, state)
        if pair != expected:
            unexpected[key] = pair
    return dict(case_ids=ids, unchanged=len(ids) - len(changed), changed=changed,
                windows_only=sorted(windows), unexpected=unexpected, matches=not unexpected)


SCRIPT = r'''
export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC MAVEN_SKIP_RC=true
export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin" MAVEN_OPTS="-Duser.home=$HOME"
mkdir "$HOME" /tmp/control
cd /tmp/control
tar -xf /source.tar
cp /control.java "$1"
printf '%s  %s\n' "$2" "$1" | sha256sum --check --status -
cp -R /cache /tmp/repo
chmod -R u+rwX /tmp/repo
status=0
mvn -V -B -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/repo \
    -pl :egovframe-rte-fdl-filehandling -am "-Dtest=$3" "-Degov.offline.control=$4" \
    -Dsurefire.failIfNoSpecifiedTests=false clean test >/tmp/maven.log 2>&1 || status=$?
grep -q '^Apache Maven 3\.9\.16 ' /tmp/maven.log
reports=(*/*/target/surefire-reports/TEST-*.xml)
test "${#reports[@]}" = 1 && test "${reports[0]}" = "$5" || exit 2
cat "$5"
exit "$status"
'''


def replay(work, control):
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    endpoint = os.getenv('DOCKER_HOST') or subprocess.check_output(
        ['docker', 'context', 'inspect', '-f', '{{.Endpoints.docker.Host}}'], text=True).strip()
    if (not endpoint.startswith('unix://') or not os.getuid() or not os.getgid()
            or not re.fullmatch('sha256:[a-f0-9]{64}', image)):
        raise ValueError('일반 계정·로컬 Docker 소켓·line51 이미지 필요')
    env = dict(os.environ, DOCKER_HOST=endpoint)
    env.pop('DOCKER_CONTEXT', None)
    command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
               '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nodev,nosuid,size=1g,mode=1777']
    for src, dest in [(work / 'source.tar', 'source.tar'), (work / 'overlay' / JAVA, 'control.java'),
                      (BUILD / 'phase7/maven51', 'cache'), (ROOT / 'verification/web-sample/settings.xml', 'settings.xml')]:
        command.extend(['--mount', f'type=bind,src={src},dst=/{dest},readonly,bind-recursive=disabled'])
    report = MODULE / f'target/surefire-reports/TEST-{SUITE}.xml'
    proc = subprocess.run([*command, '--entrypoint', '/usr/bin/env', image, '-i', '/bin/bash', '-euc', SCRIPT,
                           'bash', JAVA, control['test_sha256'], SELECTOR, PATCH_SHA, report], env=env, stdout=subprocess.PIPE)
    if proc.returncode not in (0, 1) or not proc.stdout:
        raise ValueError('격리 실행 또는 Maven XML 수집 실패')
    return dict(image=image, maven_exit=proc.returncode, suite=SUITE, cases=outcomes(proc.stdout),
                xml_sha256=sha256(proc.stdout).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit-original', type=Path, help='원본 소스 루트, 읽기 전용')
    mode.add_argument('--audit-control', type=Path, help='대조군 소스 루트, 읽기 전용')
    mode.add_argument('--compare', type=Path, nargs=2, metavar=('ORIGINAL', 'CONTROL'),
                      help='보존한 원본·대조군 소스 루트의 모듈 전체 시험 ID와 XML 결과 대조')
    mode.add_argument('--prepare', action='store_true', help='태그 사본에 대조 패치만 적용·확인')
    mode.add_argument('--run', action='store_true', help='새 사본에서 격리 시험까지 실행')
    args = parser.parse_args()
    try:
        result = dict(commit=REVISION, evidence='source-audit')
        status = 0
        if args.audit_original or args.audit_control:
            result['input'] = audit(args.audit_original or args.audit_control, 'original' if args.audit_original else 'control')
        elif args.compare:
            original, result['original'] = retained(args.compare[0], 'original')
            control, result['control'] = retained(args.compare[1], 'control')
            windows = {f'{cls}#{method}' for cls, names in windows_methods(args.compare[0]).items() for method in names}
            delta = comparison(original, control, windows)
            result.update(evidence='retained-linux-arm64-pair', decision='HOLD', comparison=delta)
            status = int(not delta['matches'])
        else:
            out = BUILD / 'phase14/22'
            out.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                work = Path(tmp)
                result.update(prepare(work, args.run))
                if args.run:
                    run = replay(work, result['control_input'])
                    result.update(evidence='local-linux-arm64-control', control_run=run)
                    status = int(run['maven_exit'] != 0 or any(state != 'passed' for state in run['cases'].values()))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return status
    except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'오프라인 파일 시험 입력·근거 확인 실패: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
