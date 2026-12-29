"""Beta-2 원본·Linux 기본·서비스·호스팅 회귀 근거를 실행별로 판독한다."""

import argparse
from collections import Counter
from hashlib import file_digest
from importlib import import_module
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import native_compare as native, reactor51, receipt_archive
from .provenance import unique_object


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


def local_report(directory):
    modules = reactor51.projects(directory / 'source51')
    with (directory / 'verify.log').open(encoding='utf-8') as lines:
        data = reactor51.report(lines, modules)
    if data != native.read_object(directory / 'results.json'):
        raise ValueError('보관된 집계와 로그·XML 재판독 결과 불일치')
    return data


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
    if inventory.keys() != SERVICES:
        raise ValueError('서비스 시험 네 모듈의 원본 사례 목록 필요')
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
    result['excluded_prerequisites'] = {name: row['tests'] for name, row in data['projects'].items()
                                        if name not in SERVICES}
    return result


def linux_report(root, group, expected):
    services = import_module('verification.runtime.beta-services.report')
    directory = root / group
    modules = reactor51.projects(directory / 'source')
    if modules.keys() != FULL:
        raise ValueError(f'{group}: Beta-2 프로젝트 목록 불일치')
    if group == 'services':
        modules = {name: modules[name] for name in SERVICES | services.PREREQUISITES}
    with (directory / 'maven.log').open(encoding='utf-8') as lines:
        data = reactor51.report(lines, modules)
    status = int((directory / 'maven.status').read_text(encoding='ascii'))
    saved = native.read_object(directory / 'results.json')
    if status != int(data['build'] == 'FAILURE') or saved['exit_code'] != status:
        raise ValueError(f'{group}: Maven 종료 코드 불일치')
    if group == 'default':
        result = coverage(data, expected)
        data['pom_skips'] = result['tests_skipped_projects']
    else:
        inventory = native.read_object(root / 'expected.json')['services']
        observed = {name: services.cases(modules[name]) for name in SERVICES}
        result = service_coverage(data, inventory, observed)
        data['service_totals'] = result['totals']
        for name, diff in result['case_differences'].items():
            data['projects'][name].update(diff)
    if any(saved[key] != value for key, value in data.items()):
        raise ValueError(f'{group}: 보관된 집계와 로그·XML 재판독 결과 불일치')
    return result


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


def inventory(baseline, linux, hosted):
    data = local_report(baseline)
    expected = {name: data['projects'][name]['tests'] for name in DEFAULT_TESTS}
    original = coverage(data, expected)
    if original['build'] != 'SUCCESS' or original['missing_projects'] or not original['all_passed']:
        raise ValueError('기본 시험 프로젝트가 모두 도달한 원본 기준 필요')
    return dict(decision='HOLD', baseline=original, default_linux=linux_report(linux, 'default', expected),
                service_only=linux_report(linux, 'services', None), native=hosted_reports(hosted, expected))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--local', type=Path, help='source51·verify.log·results.json 보관 경로')
    source.add_argument('--result', type=Path, help='native work/result.json 한 개')
    source.add_argument('--inventory', type=Path, help='전체 회귀 재집계: 로컬 원본 보관 경로')
    parser.add_argument('--linux', type=Path, help='default·services를 함께 보관한 경로')
    parser.add_argument('--hosted', type=Path, nargs=3, help='호스팅 원본·대조군·추가 진단 ZIP의 실행 ID 폴더')
    args = parser.parse_args(argv)
    if bool(args.inventory) != bool(args.linux) or bool(args.inventory) != bool(args.hosted):
        parser.error('--inventory·--linux·--hosted는 함께 지정하세요.')
    try:
        if args.inventory:
            result = inventory(args.inventory, args.linux, args.hosted)
        else:
            result = coverage(local_report(args.local) if args.local else native_report(args.result))
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, BadZipFile) as exc:
        parser.exit(2, f'Beta-2 시험 근거 오류: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.inventory:
        return 0
    return int(not result['all_passed'] or result['build'] != 'SUCCESS')


if __name__ == '__main__':
    raise SystemExit(main())
