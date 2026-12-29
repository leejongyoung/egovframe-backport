"""4.3.2 Excel 선별·전체 실행 또는 beta 명령으로 Beta-2 Excel·MVC 기본 시험을 대조한다."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import beta_coverage, native_compare, phase2, reactor43, reactor51, receipt_archive
from . import review_packet, runtime43_tests, validation_inputs
from .reactor51 import FIELDS
from .recovery43 import COMMIT


EXCEL = 'org.egovframe.rte.fdl.excel'
SELECTED = (reactor43.ROOT, *('org.egovframe.rte.' + name for name in (
    'fdl.logging', 'fdl.cmmn', 'psl.dataaccess', 'fdl.string', 'fdl.filehandling')), EXCEL)
# git archive 34c80d0f: 모듈 기준 상대 경로와 파일별 SHA-256. testdata는 실행 중 바뀐다.
SOURCE = 'c4ea6671f6b66633cd3b8142efd9ddc4b776520fd712c56c4287d1daf22f3342'
WORKBOOKS = 'a6ea01adc5ffd9c46c53189fcc56ecbd52eb94f3db5f8aa8196e8b33c1c2e49e'
OUTCOMES = {'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}
# Beta-2 git archive 617153f5: 모듈별 src 트리와 pom.xml. 실행 중 바뀌는 testdata는 제외한다.
BETA = {
    EXCEL: ('25a86ef4f3ddd585a4a551ce8e7e12bb4e19d2b8b7e3dd7ec8b01675869f905a',
            'f7b6b45d92f91764d7d865f80e385f70078032ded4d4e09c0a9e4f2890d146cb'),
    reactor43.MVC: ('e7a7a7e9dc69464d7b648d4ad1079d9e7561d1b43ca9beb431137658421b4b24',
                    'ad9fa32acf4e56aaa13ea685afb0f9fb4a4c934663d13d893fceb84e25926df6'),
}


def tree(module, directory):
    digest = hashlib.sha256()
    for path in sorted((module / directory).rglob('*')):
        if path.is_file():
            with path.open('rb') as stream:
                sha = hashlib.file_digest(stream, 'sha256').hexdigest()
            validation_inputs.update_tree(digest, path.relative_to(module).as_posix(), sha)
    return digest.hexdigest()


def selector(suites):
    return ','.join(sorted(suites))


def environment(suite, module, selection, beta_os):
    props = {}
    for node in suite.findall('properties/property'):
        key = node.get('name')
        if key in props:
            raise ValueError('XML 환경 속성 중복')
        props[key] = node.get('value', '')
    module = module.resolve()
    basedir = module
    if beta_os:
        if (props.get('test') is not None or props.get('java.version', '').split('.')[0] != '17'
                or props.get('os.name') != beta_os or props.get('os.arch') != 'aarch64'):
            raise ValueError('Beta-2 기본 시험·JDK 17·실행 OS 불일치')
        if beta_os == 'Linux':  # 격리 사본의 컨테이너 마운트
            basedir = Path('/source') / module.parent.name / module.name
    elif props.get('test') != selection or not props.get('java.version', '').startswith('1.8.'):
        raise ValueError('Excel 시험 선택 또는 JDK 8 불일치')
    if not props.get('basedir') or Path(props['basedir']).resolve() != basedir:
        raise ValueError('모듈과 XML 실행 경로 불일치')
    if selection:
        run = module.parents[2]  # 작업 폴더/source43/Foundation/모듈
        for key, folder in (('user.home', 'home'), ('java.io.tmpdir', 'tmp'), ('maven.repo.local', 'repo')):
            if not props.get(key) or Path(props[key]).resolve() != run / folder:
                raise ValueError(f'선별 실행의 전용 경로 불일치: {key}')
    keys = ('java.version', 'os.name', 'os.arch')
    if not all(props.get(key) for key in keys):
        raise ValueError('XML 실행 환경 누락')
    return {key: props[key] for key in keys}


def xml_cases(module, suites, remaining, *, selection=None, beta_os=None):
    cases, runtime = {}, None
    reports = sorted((module / 'target/surefire-reports').glob('TEST-*.xml'))
    for path in reports:
        suite = ET.parse(path).getroot()
        owner = suite.get('name')
        if suite.tag != 'testsuite' or owner not in suites or path.name != f'TEST-{owner}.xml':
            raise ValueError(f'{path.name}: 기본 대상 밖의 XML 또는 클래스 불일치')
        props = environment(suite, module, selection, beta_os)
        if runtime is not None and runtime != props:
            raise ValueError('XML 간 실행 환경 불일치')
        runtime = props
        counts = Counter()
        for node in suite.findall('testcase'):
            cls = node.get('classname', '')
            case = f"{cls}#{node.get('name')}"
            if (cls.partition('$')[0] if beta_os else cls) != owner or case not in remaining:
                raise ValueError(f'{case}: 메서드·소속 클래스 불일치 또는 중복')
            remaining.remove(case)
            outcomes = [child.tag for child in node if child.tag not in ('system-out', 'system-err')]
            if len(outcomes) > 1 or (outcomes and outcomes[0] not in OUTCOMES):
                raise ValueError(f'{case}: 복수 결과 또는 미확인 결과')
            cases[case] = outcomes[0] if outcomes else 'passed'
            counts['tests'] += 1
            if outcomes:
                counts[OUTCOMES[outcomes[0]]] += 1
        if suite.get('flakes', '0') != '0' or any(suite.get(key) != str(counts[key]) for key in FIELDS):
            raise ValueError(f'{owner}: XML 집계와 메서드 결과 불일치')
    totals = Counter(OUTCOMES.get(status, status) for status in cases.values())
    totals['tests'] = len(cases)
    return {'environment': runtime, 'xml': len(reports),
            **{key: totals[key] for key in (*FIELDS, 'passed')}, 'missing': sorted(remaining),
            'cases': dict(sorted(cases.items()))}


def audit(module, suites, build, selection=None):
    expected = {f'{owner}#{method}' for owner, methods in suites.items() for method in methods}
    row = xml_cases(module, suites, expected, selection=selection)
    if row['xml'] or 'counts' in build:
        if (build.get('phase') != 'test' or build['reactor'] == 'SKIPPED' or build.get('reason') in
                ('tests-skipped', 'no-tests') or build.get('counts') != tuple(row[k] for k in FIELDS)):
            raise ValueError('Excel Maven 실행·합계와 XML 불일치')
    complete = (bool(row['tests']) and not row['missing'] and row['passed'] == row['tests']
                and build['reactor'] == 'SUCCESS')
    return {'reactor': build['reactor'], **row, 'excel_complete': complete}


def report(paths, modules, kind, text, exit_code):
    targeted = kind == 'original'
    active = {name: modules[name] for name in SELECTED} if targeted else modules
    # -pl/-am에 들어가는 프로젝트는 모두 4.3.2이므로 요약에 공통 버전만 표시된다.
    result, builds = runtime43_tests.reactor(text, active, exit_code, control=targeted)
    suites = modules[EXCEL]['suites']
    if targeted:
        if tuple(builds) != SELECTED or any('counts' in builds[name] for name in SELECTED[:-1]):
            raise ValueError('선별 빌드 순서 또는 선행 모듈 시험 실행 불일치')
        if any(any((paths[name] / 'target/surefire-reports').glob('TEST-*.xml')) for name in SELECTED[:-1]):
            raise ValueError('선별 범위 밖의 선행 모듈 XML')
        clean = re.findall(r'^\[INFO] --- clean:\S+:clean \(default-clean\) @ (\S+) ---$', text, re.M)
        if clean != [name for name in SELECTED if builds[name]['reactor'] != 'SKIPPED']:
            raise ValueError('선별 빌드 clean 기록 불일치')
    module = paths[EXCEL]
    row = audit(module, suites, builds[EXCEL], selector(suites) if targeted else None)
    return {'revision': COMMIT, 'kind': kind, 'build': result, 'exit_code': exit_code,
            'testdata_sha256': tree(module, 'testdata'), **row}


def beta_inventory(module):
    """고정 태그의 무인자 @Test와 한 단계 @Nested만 해석한다."""
    root = module / 'src/test/java'
    suites, ids = set(), set()
    for path in sorted(root.rglob('*Test.java')):
        if path.name.startswith('Abstract'):
            continue
        suite = '.'.join(path.relative_to(root).with_suffix('').parts)
        text = path.read_text(encoding='utf-8')
        blocks = re.split(r'^\s*@Nested\s+(?:@DisplayName\([^\n]*\)\s+)?class (\w+)\s*\{', text, flags=re.M)
        owners = [suite, *(f'{suite}${nested}' for nested in blocks[1::2])]
        start = len(ids)
        for owner, block in zip(owners, blocks[::2], strict=True):
            methods = re.findall(r'^\s*@Test\s+(?:@\w+\([^\n]*\)\s+)*(?:public )?void (\w+)\(\)', block, re.M)
            ids.update(f'{owner}#{method}' for method in methods)
        if (len(ids) == start or len(ids) - start != len(re.findall(r'^\s*@Test\b', text, re.M))
                or len(owners) - 1 != len(re.findall(r'^\s*@Nested\b', text, re.M))):
            raise ValueError(f'{suite}: 시험 선언 누락·중복 또는 지원하지 않는 형식')
        suites.add(suite)
    if not suites:
        raise ValueError(f'{module.name}: 기본 시험 선언 없음')
    return {'suites': sorted(suites), 'classes': len({key.partition('#')[0] for key in ids}),
            'methods': sorted(ids)}


def beta_summary(data, reference):
    summary = beta_coverage.coverage(data)
    rows = data['projects']
    return {key: summary[key] for key in ('build', 'totals', 'skipped_cases', 'tests_skipped_projects')} | {
        'reactor_skipped': sorted(name for name, row in rows.items() if row['reactor'] == 'SKIPPED'),
        'denominator_delta': {name: row['tests'] - reference[name]['tests'] for name, row in rows.items()
                              if row['tests'] != reference[name]['tests']},
        'targets': {name: summary['targets'][name] for name in BETA},
    }


def beta_local(directory, *, linux=False):
    source = directory / ('source' if linux else 'source51')
    modules = reactor51.projects(source)
    if modules.keys() != native_compare.PROJECTS['line51']:
        raise ValueError('Beta-2 전체 프로젝트 불일치')
    with (directory / ('maven.log' if linux else 'verify.log')).open(encoding='utf-8') as log:
        data = reactor51.report(log, modules)
    saved = native_compare.read_object(directory / 'results.json')
    if any(saved[key] != value for key, value in data.items()):
        raise ValueError('Beta-2 Maven 로그·XML과 보관 집계 불일치')
    if linux:
        status = int((directory / 'maven.status').read_text(encoding='ascii'))
        if status != saved['exit_code'] or status != int(data['build'] == 'FAILURE'):
            raise ValueError('Linux Maven 종료 코드 불일치')
    for name, (src, pom) in BETA.items():
        module = modules[name]
        if tree(module, 'src') != src or hashlib.sha256((module / 'pom.xml').read_bytes()).hexdigest() != pom:
            raise ValueError(f'{name}: Beta-2 원본 src·POM 불일치')
    return modules, data


def beta_archives(directory, variant, run, pins, inventory, reference):
    record = receipt_archive.approved(run, '1', pins)
    if record['variant'] != variant:
        raise ValueError('호스팅 실행 구분 불일치')
    for name, job in record['jobs'].items():
        if job['line'] != 'line51':
            continue
        # 원장의 ZIP 해시가 revision·result·cases를 한 시도에 묶는다.
        with (directory / f'{name}.zip').open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != job['zip_sha256']:
                raise ValueError(f'{name}: 보관 ZIP SHA-256 불일치')
            stream.seek(0)
            with ZipFile(stream) as archive:
                data = native_compare.summarize(json.loads(archive.read('work/result.json')), 'line51')
                cases = json.loads(archive.read('work/cases.json')) if variant != 'original' else None
        if data['totals'] != job['totals'] or data['exit_code'] != job['maven_exit']:
            raise ValueError(f'{name}: 원장과 전체 집계 불일치')
        result = beta_summary(data, reference)
        if cases is not None:
            patches = native_compare.patches('line51')
            if variant == 'diagnostic':
                cases.pop('diagnostic')
                platform = {'macos': 'darwin', 'windows': 'win32'}[job['os']]
                for stem in native_compare.run.DIAGNOSTICS['line51', platform]:
                    path = phase2.ROOT / f'verification/runtime/controls/{stem}.patch'
                    patches[path.name] = hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            native_compare.check_cases(cases, data['projects'], job['os'], 'line51', patches)
        for module, target in result['targets'].items():
            target['issues'] = None
            if cases is not None:
                issues = {}
                for item in cases['issues']:
                    if item['module'] != module:
                        continue
                    key = f"{item['classname']}#{item['name']}"
                    if key not in inventory[module]['methods'] or key in issues:
                        raise ValueError(f'{name}: 미통과 사례 ID 불일치')
                    issues[key] = item['status']
                target['issues'] = issues
            # 통과 사례 ID는 ZIP에 없다. SKIPPED일 때만 전체 미보고를 확정한다.
            omitted = target['reactor'] == 'SKIPPED'
            target.update(ids_match=False if omitted else None,
                          missing_count=len(inventory[module]['methods']) if omitted else None)
        yield name, dict(result, run=run, attempt=record['attempt'], os=job['os'], arch=record['arch'])


def beta_report(local, linux, original, control, diagnostic):
    modules, data = beta_local(local)
    inventory = {name: beta_inventory(modules[name]) for name in BETA}
    reference = data['projects']
    runs = {}
    for label, os_name in (('local', 'Mac OS X'), ('linux', 'Linux')):
        if label == 'linux':
            modules, data = beta_local(linux, linux=True)
        result = beta_summary(data, reference)
        for name, target in result['targets'].items():
            expected = inventory[name]
            row = xml_cases(modules[name], expected['suites'], set(expected['methods']), beta_os=os_name)
            if any(row[key] != target[key] for key in beta_coverage.COUNTS):
                raise ValueError(f'{name}: Maven 집계와 사례 대조 불일치')
            target.update(environment=row['environment'], ids_match=not row['missing'],
                          missing_count=len(row['missing']), missing=row['missing'],
                          issues={key: value for key, value in row['cases'].items() if value != 'passed'})
        runs[label] = result
    pins = native_compare.sources()
    for variant, folder, run in (('original', original, native_compare.RUNS['original']['id']),
                                 ('control', control, native_compare.RUNS['control']['id']),
                                 ('diagnostic', diagnostic, '52477356831')):
        runs.update(beta_archives(folder, variant, run, pins, inventory, reference))
    return dict(decision='HOLD', revision=pins['line51']['commit'], inventory=inventory, runs=runs)


def beta_main(argv):
    parser = argparse.ArgumentParser(prog='python -m tools.excel_coverage beta',
                                     description='Beta-2 원본·격리 기본 실행과 보관 ZIP의 Excel·MVC 대조',
                                     allow_abbrev=False)
    for key, help_text in (('local', 'macOS 원본 전체 실행'), ('linux', 'Linux 기본 시험 사본'),
                           ('original', '원본 ZIP 폴더'), ('control', '1차 대조군 ZIP 폴더'),
                           ('diagnostic', '추가 진단 ZIP 폴더')):
        parser.add_argument('--' + key, type=Path, required=True, help=help_text)
    parser.add_argument('--output', type=Path, help='build/phase12/20 아래의 JSON')
    args = parser.parse_args(argv)
    try:
        data = beta_report(args.local, args.linux, args.original, args.control, args.diagnostic)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            target = review_packet.local_file(phase2.ROOT, args.output, '.json')
            if not target.is_relative_to(phase2.ROOT / 'build/phase12/20'):
                raise ValueError('출력은 build/phase12/20 아래만 허용합니다.')
            review_packet.save(target, encoded.encode())
        else:
            print(encoded, end='')
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, ET.ParseError) as exc:
        parser.exit(2, f'Beta-2 Excel·MVC 근거 오류: {exc}\n')
    return int(any(not row['all_passed'] or row['ids_match'] is False
                   for run in data['runs'].values() for row in run['targets'].values()))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == 'beta':
        raise SystemExit(beta_main(argv[1:]))
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', type=Path, required=True, help='실행 트리 루트')
    parser.add_argument('--kind', choices=('original', 'derived', 'services'), default='original',
                        help='원본 선별 / validation 보충 전체 / 서비스 대조 전체')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--selector', action='store_true', help='새 원본 트리에서 -Dtest 값 출력')
    mode.add_argument('--log', type=Path, help='한 실행의 -B -ntp -fae Maven 로그')
    parser.add_argument('--exit-code', type=int, choices=(0, 1))
    parser.add_argument('--output', type=Path, help='저장소 build/ 아래의 JSON')
    args = parser.parse_args(argv)
    if args.selector and (args.kind != 'original' or args.exit_code is not None or args.output):
        parser.error('--selector는 --source와 함께 원본에서만 사용하세요.')
    if args.log and args.exit_code is None:
        parser.error('--log와 --exit-code를 함께 지정하세요.')
    try:
        paths, modules = runtime43_tests.inventory(args.source, args.kind, after=args.log is not None)
        if tree(paths[EXCEL], 'src') != SOURCE:
            raise ValueError('4.3.2 Excel 소스·시험·리소스 SHA-256 불일치')
        if args.selector:
            if tree(paths[EXCEL], 'testdata') != WORKBOOKS or any((paths[name] / 'target').exists() for name in SELECTED):
                raise ValueError('실행 이력이 없는 새 Git 아카이브가 필요합니다.')
            print(selector(modules[EXCEL]['suites']))
            return
        data = report(paths, modules, args.kind, args.log.read_text(encoding='utf-8'), args.exit_code)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            target = review_packet.local_file(phase2.ROOT, args.output, '.json')
            if target.is_relative_to(args.source.resolve()) or target == args.log.resolve():
                raise ValueError('입력과 출력 경로를 분리하세요.')
            review_packet.save(target, encoded.encode())
        else:
            print(encoded, end='')
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.exit(2, f'Excel 시험 근거 오류: {exc}\n')
    if not data['excel_complete']:
        parser.exit(1)


if __name__ == '__main__':
    main()
