"""4.3.2 원본·validation 보충본·서비스 대조군의 기본 시험을 사례 ID별로 대조한다."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from . import provenance, reactor43, recovery43, review_packet, runtime43_tests as runtime


KINDS = ('original', 'derived', 'services')
COUNTS = (*runtime.FIELDS, 'passed', 'xml')


def method_ids(name, module, suites):
    for suite, methods in suites.items():
        nested = module['enclosed'].get(suite, {})
        for method in methods:
            yield f'{name}:{nested.get(method, suite)}#{method}'


def project_cases(name, path, module, build):
    # 세 실행 모두 매개변수 목록·중첩 클래스·XML과 로그의 건수를 확인한다.
    row = runtime.project(path, module, build, strict=True)
    expected = set(method_ids(name, module, module['suites']))
    missing = set(method_ids(name, module, row['missing']))
    missing_xml = set(module['suites'])
    observed, cases = set(), {}
    # project는 예외와 미실행만 열거한다. 통과도 실제 testcase에서만 읽는다.
    for xml in (path / 'target/surefire-reports').glob('TEST-*.xml'):
        if not xml.resolve().is_relative_to(path):
            raise ValueError(f'{name}: 다른 프로젝트의 XML 참조')
        missing_xml.remove(xml.stem.removeprefix('TEST-'))
        for node in ET.parse(xml).findall('testcase'):
            owner = f"{name}:{node.attrib['classname']}#"
            method = node.attrib['name']
            key = owner + method
            if key in cases:
                raise ValueError(f'{key}: 사례 ID 중복')
            cases[key] = next((child.tag for child in node if child.tag not in ('system-out', 'system-err')), 'passed')
            observed.add(owner + method.partition('[')[0])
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
    result, builds = runtime.reactor((run / 'maven.log').read_text(encoding='utf-8'), modules, int(status),
                                     require_clean=True)
    if kind != 'original':
        validation = paths[reactor43.VALIDATION]
        if kind == 'derived':
            runtime.rebuilt_classes(source, validation / recovery43.RESOURCES)
        if builds[reactor43.VALIDATION]['reactor'] == 'SUCCESS':
            runtime.rebuilt_classes(source, validation / 'target/classes')

    saved = json.loads((root / 'results.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    methods, missing_methods, missing_xml, cases = set(), [], [], {}
    projects, totals = {}, Counter()
    for name, module in modules.items():
        row, expected, missing, absent, observed = project_cases(name, paths[name], module, builds[name])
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
    summary.update(reactor=Counter(p['reactor'] for p in projects.values()), projects=projects,
                   missing_methods=sorted(missing_methods), missing_xml=sorted(missing_xml))
    return methods, summary, cases


def reconcile(executions):
    methods = executions['original'][0]
    if any(executions[kind][0] != methods for kind in KINDS):
        raise ValueError('세 실행의 기본 시험 메서드 ID 불일치')
    runs = {kind: executions[kind][1] for kind in KINDS}
    cases = [executions[kind][2] for kind in KINDS]
    groups = defaultdict(list)
    for key in sorted(set().union(*cases)):
        groups[tuple(run.get(key, 'absent') for run in cases)].append(key)
    return {'revision': recovery43.COMMIT, 'methods': len(methods), 'runs': runs,
            'case_groups': [{**dict(zip(KINDS, outcomes)), 'count': len(ids), 'ids': ids}
                            for outcomes, ids in sorted(groups.items())],
            'complete': all(run['complete'] for run in runs.values())}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for kind in KINDS:
        parser.add_argument(f'--{kind}', type=Path, required=True, help='해당 실행의 results.json이 있는 폴더')
    parser.add_argument('--output', type=Path, help='입력 밖 저장소 build/ 아래의 JSON')
    args = parser.parse_args(argv)
    try:
        roots = {kind: getattr(args, kind).resolve() for kind in KINDS}
        if args.output:
            target = review_packet.local_file(recovery43.ROOT, args.output, '.json')
            if any(target.is_relative_to(root) for root in roots.values()):
                raise ValueError('입력과 출력 경로를 분리하세요.')
        data = reconcile({kind: replay(root, kind) for kind, root in roots.items()})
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
