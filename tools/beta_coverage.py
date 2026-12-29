"""Beta-2 원본·Linux 기본·서비스·호스팅 회귀 근거를 실행별로 판독한다."""

import argparse
from collections import Counter
from hashlib import file_digest, sha256
from importlib import import_module
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import native_compare as native, reactor51, receipt_archive
from .provenance import unique_object
from .validation_inputs import update_tree


# 원본 clean verify의 (testcase, XML) 수. 다른 실행의 통과 수는 사용하지 않는다.
BASELINE = {
    'org.egovframe.rte.fdl.excel': (65, 15),
    'org.egovframe.rte.ptl.mvc': (212, 33),
    'org.egovframe.rte.ai.langchain4j': (57, 13),
    'org.egovframe.rte.ai.springai': (60, 12),
}
COUNTS = native.run.COUNTS
FULL = native.PROJECTS['line51']
DEFAULT_TESTS = FULL - native.WITHOUT_XML['line51'].keys()
SERVICES = native.run.BETA_SKIPS
service = import_module('verification.runtime.beta-services.report')

# 617153f5: 루트·모듈 POM과 src 전체 1,575개. 대조군은 각각 IO 시험 하나, 서비스 POM 네 개만 바뀐다.
INPUTS = {
    'original': '69a11a15e427262ca606e36d3a271034d1487b8c32133632537afe6e76bbf518',
    'default': '9868408addb7276d0fbe44698630c520c0b511e10b7748776af6de3480f022ee',
    'services': '5de27a757170e5891cad8c3a20f85bfc8e32c4d644496ca0ecbbed8876e31ecc',
}
# 원본 clean verify의 3,104개 ID·Windows 전용 5개 ID와 원본 Java의 비활성 시험 37개 ID.
DEFAULT_IDS = '4b1e2db08d55951fa89a2cf44a710f04a09d7d36d21513b0acf827104562a8e9'
SKIPPED_IDS = '8c60ac4a9b8207d5fc82abe28eacdd424cd35be97b4987b186e2307fa1f59a41'
SERVICE_IDS = '7edb7c8b6d029a7d13a2cc45199d95adb9d9bb01e2e45b9998ed4402bb707ad8'


def checked_modules(source, group):
    modules = reactor51.projects(source)
    if modules.keys() != FULL:
        raise ValueError(f'{group}: Beta-2 프로젝트 목록 불일치')
    paths = [module / 'pom.xml' for module in modules.values()]
    for module in modules.values():
        paths.extend(path for path in (module / 'src').rglob('*') if path.is_file())
    digest = sha256()
    for path in sorted(paths, key=Path.as_posix):
        with path.open('rb') as stream:
            update_tree(digest, path.relative_to(source).as_posix(), file_digest(stream, 'sha256').hexdigest())
    if digest.hexdigest() != INPUTS[group]:
        raise ValueError(f'{group}: Beta-2 POM·src 입력 불일치')
    return modules


def case_digest(projects):
    digest = sha256()
    for name, cases in sorted(projects.items()):
        for case in sorted(cases):
            digest.update(f'{name}\t{case}\n'.encode())
    return digest.hexdigest()


def case_ids(module, group):
    base = module.resolve() if group == 'original' else Path('/source') / module.parent.name / module.name
    system = 'Mac OS X' if group == 'original' else 'Linux'
    cases = Counter()
    for path in (module / 'target/surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(path).getroot()
        properties = suite.findall('properties/property')
        props = {node.get('name'): node.get('value') for node in properties}
        if (len(props) != len(properties) or props.get('basedir') != str(base) or 'test' in props
                or props.get('os.name') != system or props.get('os.arch') != 'aarch64'
                or suite.get('flakes', '0') != '0'):
            raise ValueError(f'{path.name}: XML 실행 환경·선택·재시도 불일치')
        for node in suite.iterfind('testcase'):
            owner = node.attrib['classname']
            case = f"{owner}#{node.attrib['name']}"
            if (owner.partition('$')[0] != suite.attrib['name'] or case in cases
                    or any(child.tag not in ('failure', 'error', 'skipped', 'system-out', 'system-err')
                           for child in node)):
                raise ValueError(f'{case}: 시험 소속·중복·결과 오류')
            cases[case] += 1
    return cases


def default_identity(observed, data, group):
    skipped = {name: sorted(item['case'] for item in data['projects'][name]['exceptions']
                            if item['outcome'] == 'skipped') for name in DEFAULT_TESTS}
    ids = case_digest(observed)
    same_skips = case_digest(skipped) == SKIPPED_IDS
    if group == 'original' and (ids != DEFAULT_IDS or not same_skips or data['totals']['xml'] != 374):
        raise ValueError('원본 기본 시험 3,104건·조건부 생략 5건·XML 374개 불일치')
    return dict(case_ids_sha256=ids, baseline_ids_match=ids == DEFAULT_IDS,
                baseline_skips_match=same_skips, skipped_ids={k: v for k, v in skipped.items() if v})


def local_report(directory):
    modules = checked_modules(directory / 'source51', 'original')
    with (directory / 'verify.log').open(encoding='utf-8') as lines:
        data = reactor51.report(lines, modules)
    if data != native.read_object(directory / 'results.json'):
        raise ValueError('보관된 집계와 로그·XML 재판독 결과 불일치')
    return modules, data


def native_report(path):
    return native.summarize(native.read_object(path), 'line51')


def counts(projects):
    return {key: sum(row[key] for row in projects.values()) for key in COUNTS}


def accounting(data, names, expected):
    """집계 분모에는 선택한 시험 프로젝트만, Maven 실패에는 선행 프로젝트도 포함한다."""
    projects = data['projects']
    selected = {name: projects[name] for name in sorted(names)}
    totals = counts(selected)
    missing = {name: row['classification'] for name, row in selected.items()
               if row['tests'] == row['skipped']}
    failed = {name: {key: row[key] for key in ('classification', 'failures', 'errors')}
              for name, row in projects.items() if row['reactor'] == 'FAILURE'}
    result = {
        'build': data['build'], 'reactor': Counter(row['reactor'] for row in projects.values()),
        'test_projects': len(selected), 'reached_projects': len(selected) - len(missing),
        'totals': totals, 'executed': totals['tests'] - totals['skipped'],
        'missing_projects': missing, 'failed_projects': failed,
        'skipped_cases': {name: row['skipped'] for name, row in selected.items() if row['skipped']},
        'tests_skipped_projects': sorted(name for name, row in projects.items()
                                         if row['classification'] == 'tests-skipped'),
    }
    if expected is not None:
        result['expected_tests'] = sum(expected.values())
        result['count_differences'] = {
            name: dict(expected=expected[name], reported=row['tests'])
            for name, row in selected.items() if row['tests'] != expected[name]
        }
    return result


def coverage(data, expected=None):
    projects = data['projects']
    if projects.keys() != FULL:
        raise ValueError('Beta-2 전체 프로젝트 필요')
    states = {row['reactor'] for row in projects.values()}
    if (data['build'] != ('FAILURE' if 'FAILURE' in states else 'SUCCESS') or
            'SKIPPED' in states and 'FAILURE' not in states):
        raise ValueError('빌드·프로젝트 상태 불일치')
    for name, row in projects.items():
        native.check_project('line51', name, {key: row[key] for key in ('reactor', 'classification', *COUNTS)})
    native.check_counts('totals', data['totals'])
    result = accounting(data, DEFAULT_TESTS, expected)
    if result['totals'] != data['totals']:
        raise ValueError('프로젝트 합계 불일치')

    targets = {}
    for name, (tests, xml) in BASELINE.items():
        row = projects[name]
        executed = row['tests'] - row['skipped']
        matches = (row['tests'], row['xml']) == (tests, xml)
        targets[name] = {
            **{key: row[key] for key in ('reactor', 'classification', *COUNTS)},
            'executed': executed, 'reached': executed > 0,
            'baseline_counts_match': matches,
            'all_passed': matches and row['classification'] == 'passed',
        }
    return dict(result, targets=targets,
                all_reached=all(row['reached'] for row in targets.values()),
                all_passed=all(row['all_passed'] for row in targets.values()))


def service_coverage(data, inventory, observed):
    if (data['projects'].keys() != SERVICES | service.PREREQUISITES or observed.keys() != SERVICES
            or inventory.keys() != SERVICES):
        raise ValueError('서비스 시험 네 모듈과 선행 프로젝트 세 곳 필요')
    differences = {}
    for name in sorted(SERVICES):
        expected = Counter(inventory[name])
        if not expected or any(n != 1 for n in expected.values()):
            raise ValueError(f'{name}: 서비스 사례 누락 또는 중복')
        actual = observed[name]
        if actual.total() != data['projects'][name]['tests']:
            raise ValueError(f'{name}: 서비스 사례 수 불일치')
        if actual != expected:
            differences[name] = dict(missing=sorted((expected - actual).elements()),
                                     unexpected=sorted((actual - expected).elements()))
    result = accounting(data, SERVICES, {name: len(cases) for name, cases in inventory.items()})
    result['case_differences'] = differences
    result['reactor_totals'] = counts(data['projects'])
    result['all_passed'] = (data['build'] == 'SUCCESS' and not differences
                            and result['totals']['passed'] == result['expected_tests'])
    result['excluded_prerequisites'] = {name: row['tests'] for name, row in data['projects'].items()
                                        if name not in SERVICES}
    return result


def service_report(modules, data, inventory, issues):
    if (not isinstance(inventory, dict) or inventory.keys() != SERVICES
            or not all(isinstance(ids, list) for ids in inventory.values()) or case_digest(inventory) != SERVICE_IDS):
        raise ValueError('서비스 원본 시험 ID 37건 불일치')
    observed = {name: case_ids(modules[name], 'services') for name in SERVICES}
    result = service_coverage(data, inventory, observed)
    result['case_ids_sha256'] = case_digest(observed)
    data['service_totals'] = result['totals']
    for name in sorted(SERVICES):
        row = data['projects'][name]
        if 'scope' in data:
            row['case_ids'] = sorted(observed[name])
        if name in result['case_differences']:
            row.update(result['case_differences'][name])
            issues.append(f'{name}: 원본 사례와 XML 불일치')
        if row['passed'] != len(inventory[name]):
            issues.append(f'{name}: 서비스 시험 미통과')
    result['all_passed'] = result['all_passed'] and not issues
    return result


def linux_report(root, group, expected, *, scoped=False):
    directory = root / group
    commit, image, run = (root / 'inputs').read_text(encoding='ascii').splitlines()
    if commit != native.sources()['line51']['commit']:
        raise ValueError(f'{group}: Beta-2 커밋 불일치')
    modules = checked_modules(directory / 'source', group)
    plan = native.read_object(root / 'expected.json')
    if group == 'services':
        paths = ','.join(modules[name].relative_to(modules[reactor51.ROOT]).as_posix() for name in sorted(SERVICES))
        if (root / 'projects').read_text(encoding='ascii').strip() != paths:
            raise ValueError('서비스 모듈 선택 불일치')
        modules = {name: modules[name] for name in SERVICES | service.PREREQUISITES}
    elif plan['default_controls'] != native.patches('line51'):
        raise ValueError('기본 사본 시험 수정안 불일치')
    with (directory / 'maven.log').open(encoding='utf-8') as lines:
        data = reactor51.report(lines, modules)
    status = int((directory / 'maven.status').read_text(encoding='ascii'))
    saved = native.read_object(directory / 'results.json')
    if status != int(data['build'] == 'FAILURE') or saved['exit_code'] != status:
        raise ValueError(f'{group}: Maven 종료 코드 불일치')
    rows = data['projects']
    issues = []
    for name, row in rows.items():
        kind = native.WITHOUT_XML['line51'].get(name, 'passed') if group == 'default' else (
            'pom' if name == reactor51.ROOT else 'passed')
        if row['classification'] != kind:
            issues.append(f"{name}: {row['classification']}")
    if scoped or 'scope' in saved:
        data['scope'] = group
    if group == 'default':
        result = coverage(data, expected)
        observed = {name: case_ids(modules[name], group) for name in DEFAULT_TESTS}
        result.update(default_identity(observed, data, group))
        if (not observed[service.FILES][service.IO_CASE] or
                any(item['case'] == service.IO_CASE for item in rows[service.FILES]['exceptions'])):
            issues.append(f'{service.IO_CASE}: 1건 통과 필요')
        data['pom_skips'] = result['tests_skipped_projects']
    else:
        result = service_report(modules, data, plan['services'], issues)
    data.update(exit_code=status, issues=issues)
    if saved != data:
        raise ValueError(f'{group}: 보관된 집계와 로그·XML 재판독 결과 불일치')
    return dict(result, run=run, image=image, inputs_sha256=INPUTS[group])


def hosted_reports(directories, expected):
    pins = native.sources()
    reports = {}
    for directory in directories:
        record = receipt_archive.approved(directory.name, '1', pins)
        variant = record['variant']
        if variant in reports:
            raise ValueError(f'{variant}: 호스팅 실행 중복')
        systems = {}
        for name, job in record['jobs'].items():
            if job['line'] != 'line51':
                continue
            with (directory / f'{name}.zip').open('rb') as stream:
                if file_digest(stream, 'sha256').hexdigest() != job['zip_sha256']:
                    raise ValueError(f'{name}: 원장 ZIP 해시 불일치')
                stream.seek(0)
                with ZipFile(stream) as archive:
                    raw = json.loads(archive.read('work/result.json'), object_pairs_hook=unique_object)
            data = native.summarize(raw, 'line51')
            if data['totals'] != job['totals'] or data['exit_code'] != job['maven_exit']:
                raise ValueError(f'{name}: 원장과 시험 결과 불일치')
            systems[job['os']] = coverage(data, expected)
        reports[variant] = dict(run=record['run'], attempt=record['attempt'], systems=systems)
    if reports.keys() != {'original', 'control', 'diagnostic'}:
        raise ValueError('호스팅 원본·대조군·추가 진단 각각 한 실행 필요')
    return reports


def inventory(baseline, linux, hosted, services=None):
    modules, data = local_report(baseline)
    expected = {name: data['projects'][name]['tests'] for name in DEFAULT_TESTS}
    original = coverage(data, expected)
    if original['build'] != 'SUCCESS' or original['missing_projects'] or not original['all_passed']:
        raise ValueError('기본 시험 프로젝트가 모두 도달한 원본 기준 필요')
    observed = {name: case_ids(modules[name], 'original') for name in DEFAULT_TESTS}
    original.update(default_identity(observed, data, 'original'), inputs_sha256=INPUTS['original'])
    return dict(decision='HOLD', commit=native.sources()['line51']['commit'], baseline=original,
                default_linux=linux_report(linux, 'default', expected),
                service_only=linux_report(services or linux, 'services', None, scoped=services is not None),
                native=hosted_reports(hosted, expected))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--local', type=Path, help='source51·verify.log·results.json 보관 경로')
    source.add_argument('--result', type=Path, help='native work/result.json 한 개')
    source.add_argument('--inventory', type=Path, help='전체 회귀 재집계: 로컬 원본 보관 경로')
    parser.add_argument('--linux', type=Path, help='Linux 기본 대조군 보관 경로')
    parser.add_argument('--services', type=Path, help='별도 서비스 실행 경로 (생략 시 --linux의 서비스 사본)')
    parser.add_argument('--hosted', type=Path, nargs=3, help='호스팅 원본·대조군·추가 진단 ZIP의 실행 ID 폴더')
    args = parser.parse_args(argv)
    if (bool(args.inventory) != bool(args.linux) or bool(args.inventory) != bool(args.hosted)
            or args.services and not args.inventory):
        parser.error('--inventory·--linux·--hosted는 함께 지정하세요.')
    try:
        if args.inventory:
            result = inventory(args.inventory, args.linux, args.hosted, args.services)
        elif args.local:
            _, data = local_report(args.local)
            result = coverage(data)
        else:
            result = coverage(native_report(args.result))
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, BadZipFile) as exc:
        parser.exit(2, f'Beta-2 시험 근거 오류: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.inventory:
        return 0
    return int(not result['all_passed'] or result['build'] != 'SUCCESS')


if __name__ == '__main__':
    raise SystemExit(main())
