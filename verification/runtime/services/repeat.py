"""4.3.2 서비스 대조군의 두 독립 실행을 사례별로 비교한다."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from tools import provenance, reactor43, runtime43_tests as runtime
from tools.method_inventory import PLATFORM
from tools.windows_cases import PACKAGE
from verification.runtime.native.cases import WINDOWS_CLASS, WINDOWS_METHODS


# 원본·보충본·서비스 두 번의 method_inventory에서 declared=true인 ID를 정렬해 LF로 연결.
CASE_IDS = '3285d33bd3b318f789675287f337deecf92ff84d08029b720dd4e9562806169a'
WINDOWS = frozenset(f'{PACKAGE}:{WINDOWS_CLASS}#{method}' for method in WINDOWS_METHODS)


def ids_sha256(cases):
    return hashlib.sha256('\n'.join(sorted(cases)).encode()).hexdigest()


def case_inventory(cases, platform, assumptions):
    digest = ids_sha256(cases)
    skipped = sorted(key for key, outcome in cases.items() if outcome == 'skipped')
    # 입력 지문을 확인한 Windows 전용 메서드에서만 Assume 메시지를 OS 조건으로 해석한다.
    linux = platform['os.name'] == 'Linux'
    reasons = {key: 'windows-required' if linux and key in WINDOWS and key in assumptions else 'unverified'
               for key in skipped}
    return {'case_ids_sha256': digest, 'full_inventory': len(cases) == 1957 and digest == CASE_IDS,
            'platform': platform, 'skipped': skipped, 'skip_reasons': reasons,
            'windows_only_skips': linux and reasons.keys() == WINDOWS == assumptions}


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=provenance.unique_object)


def logged_suites(text, paths):
    """모듈 합계와 별도로 이 사본의 실행 경로와 각 Surefire 클래스의 시작·종료를 대조한다."""
    suites = {}
    module = running = None
    bound = set()
    for line in text.splitlines():
        if match := reactor43.BUILD.fullmatch(line):
            if running:
                raise ValueError(f'{running}: Surefire 종료 기록 누락')
            module = match[1]
        elif line.startswith('[INFO] argLine set to '):
            if (module not in paths or module in bound or
                    line.partition('=destfile=')[2] != str(paths[module] / 'target/jacoco.exec')):
                raise ValueError(f'{module}: Maven 로그와 실행 사본 경로 불일치')
            bound.add(module)
        elif line.startswith('[INFO] Running '):
            if running or module not in bound:
                raise ValueError(f'{module}: Surefire 시작 기록 중복 또는 실행 경로 누락')
            running = line.removeprefix('[INFO] Running ')
        elif (match := runtime.TOTAL.match(line)) and ' -- in ' in line:
            suite = line.rpartition(' -- in ')[2]
            key = module, suite
            if not suite or suite != running or key in suites:
                raise ValueError(f'{module}:{suite}: Surefire 시작·종료 불일치 또는 중복')
            suites[key] = match.groups()
            running = None
    if running or reactor43.ROOT not in bound:
        raise ValueError('Surefire 종료 또는 Maven 루트 실행 경로 누락')
    return suites


def execution(root):
    source = root / 'input/source43'
    for path in (source, root / 'run/maven.log', root / 'run/maven.status', root / 'results.json',
                 root / 'inventory.json', root / 'assembly.json', root / 'input/prepared.json'):
        if path.resolve() != path:
            raise ValueError('다른 실행의 사본·기록 참조 불가')
    log = (root / 'run/maven.log').read_bytes()
    text = log.decode()
    finished = re.findall(r'^\[INFO\] Finished at: (\S+)\s*$', text, re.M)
    if len(finished) != 1:
        raise ValueError('Maven 종료 시각 한 건 필요')
    status = (root / 'run/maven.status').read_bytes()
    if status not in (b'0\n', b'1\n'):
        raise ValueError('Maven 종료 코드 오류')
    report = runtime.report(source, 'services', text, int(status))
    if provenance.encode(report) != provenance.encode(read_json(root / 'results.json')):
        raise ValueError('저장된 결과와 Maven 로그·XML 재판정 불일치')
    paths, modules = runtime.inventory(source, 'services', after=True)
    inventory = {'kind': 'services', 'inventory': report['inventory'], 'projects': modules}
    if inventory != read_json(root / 'inventory.json'):
        raise ValueError('실행 전후 시험 입력 목록 불일치')
    assembly = read_json(root / 'assembly.json')
    if assembly != read_json(root / 'input/prepared.json'):
        raise ValueError('조립 기록 불일치')

    suites = logged_suites(text, paths)
    xml_hashes = {}
    cases, missing, projects = {}, {}, {}
    platforms, assumptions = set(), set()
    for module, row in report['projects'].items():
        projects[module] = [row['reactor'], row['classification']]
        if row['missing']:
            missing[module] = row['missing']
        for xml in (paths[module] / 'target/surefire-reports').glob('TEST-*.xml'):
            if xml.resolve() != xml:
                raise ValueError('다른 실행의 XML 참조 불가')
            raw = xml.read_bytes()
            xml_hashes[xml.relative_to(source).as_posix()] = hashlib.sha256(raw).hexdigest()
            suite = ET.fromstring(raw)
            if suites.pop((module, suite.get('name')), None) != tuple(suite.get(k) for k in runtime.FIELDS):
                raise ValueError(f'{xml.name}: Surefire 클래스별 로그와 XML 집계 불일치')
            if suite.get('flakes', '0') != '0':
                raise ValueError(f'{xml.name}: 재시도 기록')
            properties = {}
            for prop in suite.findall('properties/property'):
                name = prop.get('name')
                if name in PLATFORM or name == 'basedir':
                    if name in properties or not prop.get('value'):
                        raise ValueError(f'{xml.name}: {name} 중복 또는 빈 값')
                    properties[name] = prop.get('value')
            platforms.add(tuple(properties[field] for field in PLATFORM))
            for case in suite.findall('testcase'):
                key = f"{module}:{case.attrib['classname']}#{case.attrib['name']}"
                if key in cases:
                    raise ValueError('중복 시험 사례')
                cases[key] = next((node.tag for node in case if node.tag not in ('system-out', 'system-err')), 'passed')
                skip = case.find('skipped')
                if skip is not None and skip.get('message') == 'got: <false>, expected: is <true>':
                    assumptions.add(key)
    if suites:
        raise ValueError('Surefire 로그에만 있는 시험 클래스')
    if not cases:
        raise ValueError('비교할 시험 사례 없음')
    if len(platforms) != 1:
        raise ValueError('XML의 OS·아키텍처·JDK가 서로 다름')
    summary = {key: report[key] for key in ('build', 'exit_code', 'complete', 'totals', 'inventory')}
    summary.update(finished=finished[0], log_sha256=hashlib.sha256(log).hexdigest(),
                   xml_tree_sha256=runtime.tree_sha256(xml_hashes), run=root.name,
                   reactor={name: state[0] for name, state in projects.items()},
                   assembly_sha256=assembly['supplement']['sha256'], missing=missing,
                   **case_inventory(cases, dict(zip(PLATFORM, platforms.pop())), assumptions))
    return summary, assembly, projects, cases


def changes(left, right):
    return {key: [left.get(key), right.get(key)] for key in sorted(left.keys() | right.keys())
            if left.get(key) != right.get(key)}


def compare(first, second, *, case_ids=False):
    if (first / 'input/source43').samefile(second / 'input/source43'):
        raise ValueError('서로 다른 실행 사본 필요')
    result = compare_runs(execution(first.resolve()), execution(second.resolve()), case_ids=case_ids)
    left, right = result['runs']
    if left['platform'] != right['platform']:
        raise ValueError('두 실행의 OS·아키텍처·JDK 불일치')
    result['skip_reason_changes'] = changes(left['skip_reasons'], right['skip_reasons'])
    result['reproducible'] &= not result['skip_reason_changes']
    return result


def compare_runs(first, second, *, case_ids=False):
    a, inputs_a, projects_a, cases_a = first
    b, inputs_b, projects_b, cases_b = second
    if a['finished'] == b['finished'] or a['log_sha256'] == b['log_sha256']:
        raise ValueError('동일 종료 시각 또는 동일 로그는 독립 실행으로 판정 불가')
    for run, cases in ((a, cases_a), (b, cases_b)):
        if run['complete'] and (run['build'] != 'SUCCESS' or run['exit_code'] or run['missing'] or
                                len(cases) != 1957 or ids_sha256(cases) != CASE_IDS or
                                any(value != 'passed' for value in cases.values())):
            raise ValueError('전체 통과와 사례별 결과 불일치')
    projects = changes(projects_a, projects_b)
    cases = changes(cases_a, cases_b)
    same = (inputs_a == inputs_b and not projects and not cases and
            all(a[key] == b[key] for key in ('missing', 'totals', 'build', 'exit_code', 'complete')))
    result = {'runs': [a, b], 'source_sha256': runtime.SERVICE_INPUTS, 'assembly_equal': inputs_a == inputs_b,
              'project_changes': projects, 'case_changes': cases, 'reproducible': same,
              'both_complete': a['complete'] and b['complete']}
    if case_ids:
        groups = defaultdict(list)
        for key in sorted(cases_a.keys() | cases_b.keys()):
            groups[cases_a.get(key, 'absent'), cases_b.get(key, 'absent')].append(key)
        result['case_groups'] = [{'before': before, 'after': after, 'count': len(ids), 'ids': ids}
                                 for (before, after), ids in sorted(groups.items())]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    parser.add_argument('--case-ids', action='store_true', help='결과 조합별로 보고된 모든 사례 ID 포함')
    args = parser.parse_args(argv)
    try:
        result = compare(args.first, args.second, case_ids=args.case_ids)
    except (OSError, ValueError, ET.ParseError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['reproducible'] and result['both_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
