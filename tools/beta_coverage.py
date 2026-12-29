"""Beta-2 전체 실행 하나에서 Excel·MVC·AI 연동 시험 도달 여부를 판독한다."""

import argparse
from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from . import reactor51
from .provenance import unique_object


# 원본 clean verify의 (testcase, XML) 수. 다른 실행의 통과 수는 사용하지 않는다.
BASELINE = {
    'org.egovframe.rte.fdl.excel': (65, 15),
    'org.egovframe.rte.ptl.mvc': (212, 33),
    'org.egovframe.rte.ai.langchain4j': (57, 13),
    'org.egovframe.rte.ai.springai': (60, 12),
}
COUNTS = (*reactor51.FIELDS, 'passed', 'xml')


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_object)


def local_report(directory):
    modules = reactor51.projects(directory / 'source51')
    with (directory / 'verify.log').open(encoding='utf-8') as lines:
        data = reactor51.report(lines, modules)
    if data != read_json(directory / 'results.json'):
        raise ValueError('보관된 집계와 로그·XML 재판독 결과 불일치')
    return data


def native_report(path):
    data = read_json(path)
    if data['line'] != 'line51' or data['stage'] != 'report':
        raise ValueError('Beta-2 시험 판독 결과 필요')
    failed = data['build'] == 'FAILURE'
    if (data['status'] != ('maven-failure' if failed else 'success') or
            data['package_exit'] != 0 or data['provider_exit'] != 0 or data['exit_code'] != int(failed)):
        raise ValueError('실행 상태·종료 코드 불일치')
    return data


def check_counts(name, row):
    if any(type(row[key]) is not int or row[key] < 0 for key in COUNTS):
        raise ValueError(f'{name}: 음이 아닌 정수 집계 필요')
    if (row['tests'] != row['passed'] + row['failures'] + row['errors'] + row['skipped'] or
            row['tests'] and not row['xml']):
        raise ValueError(f'{name}: 시험·XML 수 불일치')


def coverage(data):
    projects = data['projects']
    if len(projects) != 34 or not BASELINE.keys() <= projects.keys():
        raise ValueError('Beta-2 전체 프로젝트 필요')
    states = {row['reactor'] for row in projects.values()}
    if (not states <= {'SUCCESS', 'FAILURE', 'SKIPPED'} or
            data['build'] != ('FAILURE' if 'FAILURE' in states else 'SUCCESS') or
            'SKIPPED' in states and 'FAILURE' not in states):
        raise ValueError('빌드·프로젝트 상태 불일치')
    totals = Counter()
    skipped_cases = {}
    skipped_projects = []
    for name, row in projects.items():
        check_counts(name, row)
        state, kind = row['reactor'], row['classification']
        if state == 'SKIPPED':
            valid = kind == 'reactor-skipped' and not row['xml']
        elif row['tests']:
            valid = (kind == reactor51.classify({'status': state, 'packaging': 'jar'}, row)
                     and (state == 'FAILURE') == bool(row['errors'] or row['failures']))
        elif state == 'FAILURE':
            valid = kind in ('compile', 'testCompile') and not row['xml']
        else:
            valid = kind in ('pom', 'no-tests', 'tests-skipped') and not row['xml'] and name not in BASELINE
        if not valid:
            raise ValueError(f'{name}: 시험 분류·프로젝트 상태 불일치')
        if row['skipped']:
            skipped_cases[name] = row['skipped']
        if kind == 'tests-skipped':
            skipped_projects.append(name)
        totals.update({key: row[key] for key in COUNTS})
    check_counts('totals', data['totals'])
    if any(totals[key] != data['totals'][key] for key in COUNTS):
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
    return {'build': data['build'], 'totals': totals, 'skipped_cases': skipped_cases,
            'tests_skipped_projects': sorted(skipped_projects), 'targets': targets,
            'all_reached': all(row['reached'] for row in targets.values()),
            'all_passed': all(row['all_passed'] for row in targets.values())}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--local', type=Path, help='source51·verify.log·results.json 보관 경로')
    source.add_argument('--result', type=Path, help='native work/result.json 한 개')
    args = parser.parse_args(argv)
    try:
        data = local_report(args.local) if args.local else native_report(args.result)
        result = coverage(data)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as exc:
        parser.exit(2, f'Beta-2 시험 근거 오류: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(not result['all_passed'] or result['build'] != 'SUCCESS')


if __name__ == '__main__':
    raise SystemExit(main())
