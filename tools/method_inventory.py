"""같은 OS의 4.3.2 원본·validation 보충본·서비스 대조군 두 번의 회귀와 보고 범위를 대조한다."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from . import provenance, reactor43, recovery43, review_packet, runtime43_tests as runtime


KINDS = ('original', 'derived', 'services', 'services_repeat')
COUNTS = (*runtime.FIELDS, 'passed', 'xml')
PLATFORM = ('os.name', 'os.arch', 'java.version')


def method_ids(name, module, suites):
    for suite, methods in suites.items():
        nested = module['enclosed'].get(suite, {})
        for method in methods:
            yield f'{name}:{nested.get(method, suite)}#{method}'


def project_cases(name, path, module, build, platforms):
    expected = set()
    for key in method_ids(name, module, module['suites']):
        if key in expected:
            raise ValueError(f'{key}: 메서드 ID 중복')
        expected.add(key)
    missing_xml = set(module['suites'])
    observed, cases = set(), {}
    # project는 예외와 미실행만 열거한다. 통과도 실제 testcase에서만 읽는다.
    for xml in (path / 'target/surefire-reports').glob('TEST-*.xml'):
        if not xml.resolve().is_relative_to(path):
            raise ValueError(f'{name}: 다른 프로젝트의 XML 참조')
        missing_xml.discard(xml.stem.removeprefix('TEST-'))
        suite = ET.parse(xml)
        props = {}
        for prop in suite.findall('properties/property'):
            field = prop.get('name')
            if field in PLATFORM:
                if field in props or not prop.get('value'):
                    raise ValueError(f'{xml.name}: {field} 중복 또는 빈 값')
                props[field] = prop.get('value')
        if len(props) != len(PLATFORM):
            raise ValueError(f'{xml.name}: OS·아키텍처·JDK 기록 누락')
        platforms.add(tuple(props[field] for field in PLATFORM))
        for node in suite.findall('testcase'):
            owner = f"{name}:{node.attrib['classname']}#"
            method = node.attrib['name']
            key = owner + method
            outcomes = [child.tag for child in node if child.tag not in ('system-out', 'system-err')]
            if len(outcomes) > 1:
                raise ValueError(f'{key}: 결과 중복 {outcomes}')
            outcome = outcomes[0] if outcomes else 'passed'
            if key in cases:
                raise ValueError(f'{key}: 사례 ID 중복 ({cases[key]}, {outcome})')
            cases[key] = outcome
            observed.add(owner + method.partition('[')[0])
    # 매개변수 목록·중첩 클래스·XML과 로그의 건수는 기존 엄격 검사로 확인한다.
    row = runtime.project(path, module, build, strict=True)
    missing = set(method_ids(name, module, row['missing']))
    if expected - observed != missing or len(cases) != row['tests']:
        raise ValueError(f'{name}: 사례·미실행 메서드 대조 불일치')
    return row, expected, missing, missing_xml, cases


def replay(root, kind):
    source = root / ('input/source43' if kind == 'services' else 'source43')
    run = root / 'run' if kind == 'services' else root
    paths, modules = runtime.inventory(source, kind, after=True)
    status = (run / 'maven.status').read_bytes()
    if status not in (b'0\n', b'1\n'):
        raise ValueError(f'{kind}: Maven 종료 코드 오류')
    log = (run / 'maven.log').read_bytes()
    text = log.decode()
    finished = re.findall(r'^\[INFO] Finished at: (\S+)\s*$', text, re.M)
    if len(finished) != 1:
        raise ValueError(f'{kind}: Maven 종료 시각 한 건 필요')
    result, builds = runtime.reactor(text, modules, int(status), require_clean=True)
    if kind != 'original':
        validation = paths[reactor43.VALIDATION]
        if kind == 'derived':
            runtime.rebuilt_classes(source, validation / recovery43.RESOURCES)
        if builds[reactor43.VALIDATION]['reactor'] == 'SUCCESS':
            runtime.rebuilt_classes(source, validation / 'target/classes')

    saved = json.loads((root / 'results.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    methods, missing_methods, missing_xml, cases = set(), [], [], {}
    projects, totals, platforms = {}, Counter(), set()
    for name, module in modules.items():
        row, expected, missing, absent, observed = project_cases(name, paths[name], module, builds[name], platforms)
        methods.update(expected)
        missing_methods.extend(missing)
        missing_xml.extend(f'{name}:{suite}' for suite in absent)
        cases.update(observed)
        projects[name] = row
        totals.update({key: row[key] for key in COUNTS})
    totals['missing_methods'] = len(missing_methods)
    complete = (result == 'SUCCESS' and totals['passed'] > 0 and
                all(p['classification'] in ('passed', 'pom', 'no-test-source') for p in projects.values()))
    summary = {'kind': kind, 'build': result, 'exit_code': int(status), 'complete': complete, 'totals': totals}
    if (not isinstance(saved, dict) or any(saved.get(k) != v for k, v in summary.items())
            or saved.get('projects') != projects):
        raise ValueError(f'{kind}: results.json과 로그·XML 재집계 불일치')
    if len(platforms) != 1:
        raise ValueError(f'{kind}: XML의 OS·아키텍처·JDK가 없거나 서로 다름')
    summary.update(reactor=Counter(p['reactor'] for p in projects.values()), projects=projects,
                   missing_methods=sorted(missing_methods), missing_xml=sorted(missing_xml),
                   platform=dict(zip(PLATFORM, platforms.pop())), finished=finished[0],
                   log_sha256=hashlib.sha256(log).hexdigest())
    if kind != 'original':
        prepared = json.loads((source.parent / 'prepared.json').read_bytes(), object_pairs_hook=provenance.unique_object)
        summary['classes_sha256'] = prepared['supplement']['tree_sha256']['classes']
    return methods, summary, cases


def expected_cases(methods, observed):
    # 엄격 검사로 이름까지 확인한 매개변수 사례만 메서드 하나 대신 펼친다.
    expected = methods.copy()
    for key in observed:
        base, bracket, _ = key.partition('[')
        if bracket and base in methods:
            expected.discard(base)
            expected.add(key)
    if any(key.partition(':')[2].partition('#')[0] == runtime.PARAMETERIZED and '[' not in key
           for key in expected):
        raise ValueError(f'{runtime.PARAMETERIZED}: 네 실행 모두 매개변수 사례 목록 누락')
    return expected


def comparison(groups, before, after):
    counts = dict.fromkeys(('added', 'lost', 'both_absent', 'unchanged', 'regressed', 'recovered', 'other_changes'), 0)
    for group in groups:
        if not group['declared']:
            continue
        left, right = group[before], group[after]
        if left == right:
            status = 'both_absent' if left == 'absent' else 'unchanged'
        elif left == 'absent':
            status = 'added'
        elif right == 'absent':
            status = 'lost'
        elif left == 'passed':
            status = 'regressed'
        elif right == 'passed':
            status = 'recovered'
        else:
            status = 'other_changes'
        counts[status] += group['count']
    return {'before': before, 'after': after, **counts}


def reconcile(executions):
    methods = executions['original'][0]
    for label, (actual, _, _) in executions.items():
        if actual != methods:
            raise ValueError(f'{label}: 원본과 메서드 ID 불일치 (누락 {sorted(methods - actual)}, '
                             f'추가 {sorted(actual - methods)})')
    runs = {label: executions[label][1] for label in KINDS}
    if any(run['platform'] != runs['original']['platform'] for run in runs.values()):
        raise ValueError('다른 OS·아키텍처·JDK의 결과는 함께 비교할 수 없음')
    if any(runs[label]['classes_sha256'] != runs['derived']['classes_sha256'] for label in KINDS[2:]):
        raise ValueError('보충본과 서비스 대조군의 validation 클래스 불일치')
    first, second = runs['services'], runs['services_repeat']
    if (first['log_sha256'] == second['log_sha256'] or
            datetime.fromisoformat(first['finished']) == datetime.fromisoformat(second['finished'])):
        raise ValueError('서비스 대조군의 로그 또는 종료 시각 중복')
    cases = {label: executions[label][2] for label in KINDS}
    observed = set().union(*cases.values())
    expected = expected_cases(methods, observed)
    for label, results in cases.items():
        missing = expected.difference(results)
        runs[label] = {**runs[label], 'reported_methods': len(methods) - len(runs[label]['missing_methods']),
                       'reported_cases': len(expected) - len(missing), 'missing_cases': sorted(missing),
                       'runner_cases': sorted(results.keys() - expected)}
    groups = defaultdict(list)
    for key in sorted(expected | observed):
        groups[key in expected, tuple(results.get(key, 'absent') for results in cases.values())].append(key)
    rows = [{'declared': declared, **dict(zip(KINDS, outcomes)), 'count': len(ids), 'ids': ids}
            for (declared, outcomes), ids in sorted(groups.items())]
    return {'revision': recovery43.COMMIT, 'methods': len(methods), 'expected_cases': len(expected),
            'runs': runs, 'case_groups': rows,
            'comparisons': [comparison(rows, a, b) for a, b in combinations(KINDS, 2)],
            'complete': all(run['complete'] and not run['missing_cases'] and not run['runner_cases']
                            for run in runs.values())}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for label in KINDS:
        parser.add_argument('--' + label.replace('_', '-'), type=Path, required=True,
                            help='해당 실행의 results.json이 있는 폴더')
    parser.add_argument('--output', type=Path, help='입력 밖 저장소 build/ 아래의 JSON')
    args = parser.parse_args(argv)
    try:
        roots = {kind: getattr(args, kind).resolve() for kind in KINDS}
        if args.output:
            target = review_packet.local_file(recovery43.ROOT, args.output, '.json')
            if any(target.is_relative_to(root) for root in roots.values()):
                raise ValueError('입력과 출력 경로를 분리하세요.')
        if (roots['services'] / 'input/source43').samefile(roots['services_repeat'] / 'input/source43'):
            raise ValueError('서비스 대조군은 서로 다른 실행 사본 필요')
        executions = {}
        for label, root in roots.items():
            try:
                executions[label] = replay(root, 'services' if label == 'services_repeat' else label)
            except (OSError, ValueError, ET.ParseError, KeyError) as exc:
                raise ValueError(f'{label}: {exc}') from exc
        data = reconcile(executions)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            review_packet.save(target, encoded.encode())
        else:
            print(encoded, end='')
    except (OSError, ValueError, ET.ParseError, KeyError) as exc:
        parser.exit(2, f'4.3.2 시험 대조 근거 오류: {exc}\n')
    return 0 if data['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
