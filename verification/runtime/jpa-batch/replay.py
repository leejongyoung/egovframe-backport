"""4.3.2 전체 또는 두 모듈과 선행 프로젝트의 실행 로그·기본 시험 XML을 읽기 전용으로 대조한다."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from tools import reactor43, runtime43_tests as runtime
from verification.runtime.controls.windows_data import PROJECTS
from verification.runtime.native.run import read_log


DATA, JPA, BATCH = PROJECTS
LOGGING = 'org.egovframe.rte.fdl.logging'
COMMON = 'org.egovframe.rte.fdl.cmmn'
IDGNR = 'org.egovframe.rte.fdl.idgnr'
VALIDATION = reactor43.VALIDATION
REQUIRES = {JPA: (LOGGING, DATA), BATCH: (LOGGING, COMMON, DATA, IDGNR, VALIDATION)}
SELECTED = (reactor43.ROOT, *REQUIRES[BATCH], BATCH, JPA)
# 34c80d0f: 별도 고정한 validation과 루트를 제외한 여섯 모듈의 src/ 전체.
INPUTS = '9cc331059f441197950b406c8c3f3bf1721dcded1c88170affe47ae06c7b0afe'


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_inputs(source, paths):
    hashes = {}
    for name in SELECTED:
        if name in (reactor43.ROOT, VALIDATION):
            continue
        module = paths[name]
        for file in (module / 'src').rglob('*'):
            if file.is_symlink():
                raise ValueError('소스 링크 불가')
            if file.is_dir():
                continue
            key = file.relative_to(source).as_posix()
            if key == runtime.INDEX_OUTPUT:  # 시험이 새로 쓰는 파일은 입력이 아니다.
                continue
            if key == runtime.ROW_OUTPUT:
                copied = module / 'target/test-classes' / file.relative_to(module / 'src/test/resources')
                if copied.is_file():
                    file = copied
            hashes[key] = file_hash(file)
    if runtime.tree_sha256(hashes) != INPUTS:
        raise ValueError('4.3.2 소스·시험 리소스 불일치')


def environment(suite, required):
    properties = suite.findall('properties/property')
    props = {node.get('name'): node.get('value', '') for node in properties}
    os_name, arch, java = (props[key] for key in ('os.name', 'os.arch', 'java.version'))
    if (len(properties) != len(props) or 'test' in props or 'surefire.includes' in props or 'surefire.excludes' in props
            or not re.fullmatch(r'Linux|Mac OS X|Windows (?:Server )?\d+(?: R2)?', os_name)
            or arch not in ('aarch64', 'amd64', 'x86_64') or not re.fullmatch(r'1\.8\.0_\d+', java)
            or props['file.encoding'] != 'UTF-8'):
        raise ValueError('시험 선택·JVM 속성 불일치')
    separator = ';' if os_name.startswith('Windows') else ':'
    classpath = {Path(entry) for entry in props['surefire.test.class.path'].split(separator)}
    if not required <= classpath:
        raise ValueError('같은 리액터의 시험·선행 클래스 경로 필요')
    return os_name, arch, java


def ids_hash(ids):
    return hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()


def target(paths, name, suites, row, platforms):
    # runtime.project(strict=True)가 basedir, 파일명, 클래스, 중복, 결과와 로그 집계를 확인한 뒤다.
    module = paths[name]
    required = {paths[dep] / 'target/classes' for dep in REQUIRES[name]} | {module / 'target/test-classes'}
    expected = {f'{owner}#{method}' for owner, methods in suites.items() for method in methods}
    observed = {}
    for xml in (module / 'target/surefire-reports').glob('TEST-*.xml'):
        if xml.resolve() != xml or not xml.is_file():
            raise ValueError('다른 폴더의 XML 참조 불가')
        suite = ET.parse(xml).getroot()
        platforms.add(environment(suite, required))
        if suite.get('flakes', '0') != '0' or not suite.findall('testcase'):
            raise ValueError('재시도 또는 빈 시험 XML')
        for case in suite.iterfind('testcase'):
            key = f"{case.get('classname')}#{case.get('name')}"
            if key not in expected or 'status' in case.attrib:
                raise ValueError('기본 시험 외의 사례 또는 상태')
            observed[key] = next((item.tag for item in case if item.tag not in ('system-out', 'system-err')), 'passed')
    missing = sorted(expected - observed.keys())
    if row['tests'] != len(observed) or (row['classification'] == 'passed' and missing):
        raise ValueError('사례 ID와 리액터 집계 불일치')
    return dict(expected_sha256=ids_hash(expected), observed_sha256=ids_hash(observed) if observed else None,
                cases=dict(sorted(observed.items())), unreported=missing)


def index_output(path, windows):
    if not path.is_file():
        return 'absent'
    if file_hash(path) == runtime.INDEX_SHA256:
        return 'matches-linux'
    if windows:
        data = path.read_bytes()
        if data.count(b'\r\n') == data.count(b'\n') and hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest() == runtime.INDEX_SHA256:
            return 'crlf'
    return 'different'


def replay(source, kind, scope, text, exit_code):
    source = source.resolve(strict=True)
    if kind == 'services' and scope != 'default':
        raise ValueError('서비스 대조군은 전체 실행만 허용')
    paths, modules = runtime.inventory(source, kind, after=True)
    if kind != 'services':  # services는 inventory에서 모든 모듈의 src/를 이미 대조했다.
        check_inputs(source, paths)
    if kind == 'derived':
        runtime.rebuilt_classes(source, paths[VALIDATION] / 'src/main/resources')
    plan = modules if scope == 'default' else {name: modules[name] for name in SELECTED}
    build, builds = runtime.reactor(text, plan, exit_code, require_clean=True)
    if kind in ('derived', 'services') and builds[VALIDATION]['reactor'] == 'SUCCESS':
        runtime.rebuilt_classes(source, paths[VALIDATION] / 'target/classes')

    projects, platforms = {}, set()
    for name in SELECTED:
        row = runtime.project(paths[name], modules[name], builds[name], strict=True)
        row.pop('exceptions')  # 경로·원문 예외를 출력하지 않는다.
        row.pop('missing')
        if name in REQUIRES:
            row.update(target(paths, name, modules[name]['suites'], row, platforms))
            row['blocked_by'] = [dep for dep in REQUIRES[name] if builds[dep]['reactor'] != 'SUCCESS']
            if row['blocked_by'] and row['reactor'] != 'SKIPPED':
                raise ValueError('선행 프로젝트 실패 뒤 실행된 모듈')
        projects[name] = row
    if len(platforms) > 1:
        raise ValueError('서로 다른 시험 OS·JDK')
    platform = next(iter(platforms), None)
    index = index_output(source / runtime.INDEX_OUTPUT, platform and platform[0].startswith('Windows'))
    if projects[BATCH]['reactor'] == 'SKIPPED' and index != 'absent':
        raise ValueError('미실행 프로젝트의 출력 잔존')
    complete = all(row['classification'] in ('passed', 'pom', 'no-test-source') for row in projects.values())
    return dict(kind=kind, scope=scope, build=build, exit_code=exit_code, target_jvm=platform,
                projects=projects, index_output=index, targets_and_prerequisites_passed=complete)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--kind', required=True, choices=('original', 'native', 'derived', 'services'))
    parser.add_argument('--scope', required=True, choices=('default', 'selected'), help='전체 또는 JPA·Batch -am')
    parser.add_argument('--log', required=True, type=Path)
    parser.add_argument('--exit-code', required=True, type=int, choices=(0, 1))
    args = parser.parse_args()
    try:
        result = replay(args.source, args.kind, args.scope, read_log(args.log), args.exit_code)
    except (OSError, ValueError, ET.ParseError, KeyError) as error:
        parser.exit(2, f'JPA·Batch 실행 입력·로그·XML 대조 불가: {type(error).__name__}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result['build'] != 'SUCCESS' or not result['targets_and_prerequisites_passed']
               or result['index_output'] not in ('matches-linux', 'crlf'))


if __name__ == '__main__':
    raise SystemExit(main())
