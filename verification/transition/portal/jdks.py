"""포털 두 판의 JVM 교체 로그인 또는 JDK 21·25 전체 업무 시험을 대조한다."""

import argparse
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from http.client import HTTPException
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from tools import jdk_vendors, jdks, provenance
from tools.repeat_build import sha256
from verification.maven.run import VERSION, session
from . import parity, rollback, run as portal

MAJORS = (17, 21, 25)


def installations(majors=MAJORS):
    found = {}
    for major, _, home in jdks.discover(majors):
        if major in found:
            continue
        # java.home도 실제 실행 파일의 설치 경로와 대조하되 개인 경로는 기록하지 않는다.
        home, runtime = jdk_vendors.probe(home)
        del runtime['java.home']
        found[major] = home, runtime
        if len(found) == len(majors):
            return found
    raise ValueError(f'필요한 JDK 미확인: {sorted(set(majors) - found.keys())}')


def check(rows):
    inputs = {}
    for (major, phase), row in zip(product(MAJORS, portal.PHASES), rows, strict=True):
        if row['phase'] != phase or jdks.major(row['runtime']['java.version']) != major:
            raise ValueError(f'JDK {major} / {phase}: 실행 JVM 또는 포털 판 불일치')
        expected = {'username': 'editor', 'role': 'EDITOR', 'boot': portal.PHASES[phase]}
        if row['me'] != expected:
            raise ValueError(f'JDK {major} / {phase}: /api/me 사용자·권한·Boot 불일치')
        if inputs.setdefault(phase, row['sha256']) != row['sha256']:
            raise ValueError(f'JDK {major} / {phase}: JDK 교체 중 클래스·설정·의존성 변경')
    if inputs['baseline']['dependencies'] == inputs['migrated']['dependencies']:
        raise ValueError('기준판과 이행판의 의존성 미전환')
    if len({row['pid'] for row in rows}) != len(rows):
        raise ValueError('JVM 프로세스 식별자 중복')


def exercise(root, work):
    root = root.resolve(strict=True)
    evidence = parity.compare(root)
    homes = installations()
    rows = []
    for major, phase in product(MAJORS, portal.PHASES):
        home, runtime = homes[major]
        try:
            row = rollback.activate(root, home, work, f'jdk-{major}-{phase}', phase)
        except (OSError, HTTPException, ValueError) as exc:
            raise ValueError(f'JDK {major} / {phase}: {exc}') from exc
        rows.append({**row, 'runtime': runtime})
    check(rows)
    return {'revision': evidence['revision'], 'run': root.name, 'src_sha256': evidence['src_sha256'],
            'war_sha256': {r['phase']: r['war_sha256'] for r in evidence['runs']},
            'runs': rows, 'release': 'HOLD'}


def run_tests(original, module, maven, home):
    shutil.copytree(original / 'src', module / 'src')
    shutil.copyfile(original / 'pom.xml', module / 'pom.xml')
    shutil.copyfile(original.parent / 'pom.xml', module.parent / 'pom.xml')
    settings = maven / 'conf/settings.xml'
    mvn = maven / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    with session(portal.BASE, original.parent.name, home) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        # default-test는 WAR 조립 뒤 integration-test에 연결되어 있다.
        cmd = [mvn, '-B', '-ntp', '-V', '-o', '-s', settings, '-gs', settings, '-Dstyle.color=never',
               f'-Dmaven.repo.local={repo}', '-Dmaven.compiler.release=17', '-DincludeScope=test',
               '-Dmdep.outputFile=target/classpath.txt', 'clean', 'verify', portal.starters.CLASSPATH]
        with (module / 'maven.log').open('xb') as log:
            code = subprocess.run(cmd, cwd=module, env=env, stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT).returncode
        (module / 'exit.txt').write_text(f'{code}\n', encoding='ascii')
        if code:
            raise ValueError(f'Maven 종료 {code}: {module / "maven.log"}')


def report_runtime(module, major, installation=None):
    identity = None
    for path in (module / 'target/surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(path).getroot()
        cases = suite.findall('testcase')
        if (suite.tag != 'testsuite' or path.name != f"TEST-{suite.get('name')}.xml" or not cases
                or suite.get('tests') != str(len(cases))
                or any(suite.get(key) != '0' for key in ('failures', 'errors', 'skipped'))
                or any(node.tag not in ('system-out', 'system-err') for case in cases for node in case)):
            raise ValueError(f'{path.name}: 시험 누락·생략·오류 또는 재시도')
        props = {}
        for key in jdk_vendors.PROPERTIES:
            fields = suite.findall(f"properties/property[@name='{key}']")
            if len(fields) != 1 or not fields[0].get('value'):
                raise ValueError(f'{path.name}: JVM 속성 누락 또는 중복: {key}')
            props[key] = fields[0].get('value')
        home = Path(props.pop('java.home'))
        if not home.is_absolute() or jdks.major(props['java.version']) != major:
            raise ValueError(f'{path.name}: JDK {major} 실행 기록 불일치')
        if identity is None:
            identity = installation or (home, props)
        if (home, props) != identity:
            raise ValueError(f'{path.name}: 시험 JVM 불일치')
    if identity is None:
        raise ValueError(f'{module}: Surefire XML 누락')
    return identity


def check_reports(module, row, expected, major, installation=None):
    identity = report_runtime(module, major, installation)
    methods, jars = parity._reports(module, row)
    if methods != expected:
        raise ValueError(f'{module}: 원본과 전체 시험 ID 불일치')
    return identity, methods, jars


def check_build(module, home, runtime):
    log = (module / 'maven.log').read_text(encoding='utf-8', errors='replace')
    banner = f"Java version: {runtime['java.version']}, vendor: {runtime['java.vendor']}, runtime: {home}"
    outputs = re.findall(r'^\[INFO] Compiling \d+ source files? with javac \[[^]]*release 17] to (.+)$', log, re.M)
    if ((module / 'exit.txt').read_text().strip() != '0'
            or not re.search(rf'^Apache Maven {re.escape(VERSION)} ', log, re.M)
            or re.findall(r'^Java version: .+$', log, re.M) != [banner]
            or re.findall(r'^\[INFO] BUILD .+$', log, re.M) != ['[INFO] BUILD SUCCESS']
            or ':war (default-war) @ portal ---' not in log or ':test (default-test) @ portal ---' not in log
            or list(map(Path, outputs)) != [Path('target/classes'), Path('target/test-classes')]):
        raise ValueError(f'{module}: Maven·JVM 또는 release 17 컴파일 기록 불일치')
    for output in outputs:
        found = False
        for path in (module / output).rglob('*.class'):
            found = True
            with path.open('rb') as stream:
                if stream.read(8) != b'\xca\xfe\xba\xbe\x00\x00\x00\x3d':
                    raise ValueError(f'{path.name}: Java 17 클래스 형식 불일치')
        if not found:
            raise ValueError(f'{module}: {output} 클래스 누락')


def business(root, work, maven=None):
    root = root.resolve(strict=True)
    evidence = parity.compare(root)
    majors = MAJORS[1:]
    homes = {}
    if maven is not None:
        maven = maven.resolve(strict=True)
        homes = installations(majors)
        work.mkdir()
    rows = []
    for major, row in product(majors, evidence['runs']):
        phase = row['phase']
        original = root / phase / 'portal'
        module = work / str(major) / phase / 'portal'
        if maven is not None:
            run_tests(original, module, maven, homes[major][0])
        if (portal.starters.tree_digest(module / 'src') != evidence['src_sha256']
                or any((module / file).read_bytes() != (original / file).read_bytes()
                       for file in ('pom.xml', '../pom.xml', 'target/classpath.txt'))):
            raise ValueError(f'{module}: 원본 소스·POM·시험 의존성 불일치')
        identity, methods, jars = check_reports(module, row, evidence['methods'], major, homes.get(major))
        homes[major] = identity
        check_build(module, *identity)
        packages = {name: sha256(jars[f'trial-{name}-1.jar']) for name in portal.starters.SOURCES}
        war = portal.check_war(module, packages, row['boot'])
        rows.append({'phase': phase, 'boot': row['boot'], 'runtime': identity[1], 'compiler_release': 17,
                     'methods': methods, 'counts': row['counts'], 'war_sha256': war,
                     'reports_sha256': portal.starters.tree_digest(module / 'target/surefire-reports')})
    return {'revision': evidence['revision'], 'run': root.name, 'src_sha256': evidence['src_sha256'],
            'war_sha256': {r['phase']: r['war_sha256'] for r in evidence['runs']},
            'runs': rows, 'release': 'HOLD'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', type=Path, required=True, help='기준판·이행판을 함께 빌드한 포털 실행 폴더')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output', type=Path, help='새 JSON 파일 (기존 파일 덮어쓰기 금지)')
    mode.add_argument('--verify', type=Path, help='전체 업무 시험 JSON과 실행 근거 재대조')
    parser.add_argument('--maven', type=Path, help='로그인 대신 Maven 3.9.16으로 두 판의 전체 업무 시험 실행')
    args = parser.parse_args(argv)
    if args.verify and args.maven:
        parser.error('--verify는 --maven과 함께 쓸 수 없습니다.')
    try:
        output = (args.output or args.verify).absolute()
        work = output.parent.resolve() / (output.name + '.work')
        if args.maven and output.resolve().is_relative_to(args.run.resolve()):
            raise ValueError('포털 원본 실행 폴더 밖에 결과를 저장하세요.')
        if args.verify:
            result = business(args.run, work)
            if output.read_bytes() != provenance.encode(result):
                raise ValueError('전체 업무 시험 영수증 불일치')
        else:
            if output.exists():
                raise ValueError('새 출력 파일을 지정하세요.')
            output.parent.mkdir(parents=True, exist_ok=True)
            if args.maven:
                result = business(args.run, work, args.maven)
            else:
                with TemporaryDirectory(dir=output.parent) as folder:
                    result = exercise(args.run, Path(folder))
            with output.open('xb') as stream:
                stream.write(provenance.encode(result))
    except (OSError, subprocess.SubprocessError, KeyError, ValueError, BadZipFile, ET.ParseError) as exc:
        parser.error(str(exc))
    for row in result['runs']:
        label = f"JDK {row['runtime']['java.version']} · {row['phase']}"
        if 'methods' in row:
            print(f"{label} Boot {row['boot']} · 전체 업무 시험 {len(row['methods'])}건 · HOLD")
        else:
            print(f"{label} Boot {row['me']['boot']} · 로그인 확인 · HOLD")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
