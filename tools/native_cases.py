"""보관한 x64 시험의 메서드 식별자와 식별자가 없는 XML 사례 수를 OS별로 대조한다."""

import argparse
from collections import Counter, defaultdict
import csv
from itertools import chain
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from verification.runtime.native import cases
from verification.runtime.services import repeat
from . import beta_coverage as beta, native_compare as native, provenance, receipt_archive


RUNS = {**native.RUNS, 'diagnostic': native.DIAGNOSTIC}


def method_counts(evidence, projects):
    """원문 매개변수가 제거된 같은 메서드에 여러 결과가 있을 수 있다."""
    methods = defaultdict(Counter)
    if evidence is None:
        return methods
    # 미통과 조건부 사례는 issues와 windows43에 모두 있다. 통과만 추가한다.
    passed = [row for row in evidence['windows43'] if row['status'] == 'passed']
    if len(passed) > projects[cases.MODULE.name]['passed']:
        raise ValueError('Windows 조건부 통과 수가 프로젝트 통과 수를 초과함')
    for row in chain(evidence['issues'], passed):
        module, classname, name = row['module'], row['classname'], row['name']
        match = cases.METHOD.fullmatch(name)
        if not cases.CLASS_NAME.fullmatch(classname) or not match or match[1] != name:
            raise ValueError('보관된 시험 클래스·메서드 형식 불일치')
        methods[module, classname, name][row['status']] += 1
    return methods


def availability(totals, methods):
    counts = Counter()
    for outcomes in methods.values():
        counts.update(outcomes)
    reported = dict(tests=counts.total(), passed=counts['passed'])
    reported.update({field: counts[status] for status, field in cases.OUTCOMES.items()})
    unavailable = {key: totals[key] - n for key, n in reported.items()}
    return dict(reported=reported, unavailable=unavailable, distinct_methods=len(methods))


def linux_reference(line, root):
    """전체 XML과 보관 집계를 재판독한 뒤에만 호스팅 수집 형식으로 줄인다."""
    root = root.resolve()
    if line == 'line43':
        result, _, _, ids = repeat.execution(root)
        platform = result['platform']
        if not result['full_inventory'] or platform['os.name'] != 'Linux':
            raise ValueError('4.3.2 Linux 전체 사례 ID 불일치')
        records = ((key.partition(':')[0], key.partition(':')[2], outcome)
                   for key, outcome in ids.items())
        source = dict(platform=platform, finished=result['finished'], log_sha256=result['log_sha256'])
    else:
        result = beta.linux_report(root, 'default', None)
        directory = root / 'default'
        saved = native.read_object(directory / 'results.json')
        modules = beta.reactor51.projects(directory / 'source')
        observed = {name: beta.case_ids(modules[name], 'default', binding=saved.get('execution', ''))
                    for name in beta.DEFAULT_TESTS}
        if not result['baseline_ids_match'] or beta.case_digest(observed) != result['case_ids_sha256']:
            raise ValueError('Beta-2 Linux 전체 사례 ID 불일치')
        records = ((name, key, outcome) for name, ids in observed.items()
                   for key, outcome in beta.outcomes(ids, saved['projects'][name]).items())
        source = dict(platform={'os.name': 'Linux', 'os.arch': 'aarch64'}, run=result['run'],
                      execution=saved.get('execution'), inputs_sha256=result['inputs_sha256'])
    methods = defaultdict(Counter)
    for module, key, outcome in records:
        classname, _, raw = key.partition('#')
        method = cases.METHOD.fullmatch(raw)
        if not method or not cases.CLASS_NAME.fullmatch(classname):
            raise ValueError(f'{line}: Linux 사례 이름을 보관 형식으로 변환할 수 없음')
        methods[module, classname, method[1]][outcome] += 1
    totals = result['totals']
    if any(availability(totals, methods)['unavailable'].values()):
        raise ValueError(f'{line}: Linux 사례별 결과와 집계 불일치')
    return dict(source, directory=root.name, case_ids_sha256=result['case_ids_sha256'],
                totals=totals, distinct_methods=len(methods)), methods


def project_counts(projects, methods):
    by_module = defaultdict(dict)
    for key, outcomes in methods.items():
        by_module[key[0]][key] = outcomes
    return {module: dict(reactor=row['reactor'], classification=row['classification'],
                         totals={k: row[k] for k in native.run.COUNTS},
                         **availability(row, by_module.get(module, {})))
            for module, row in projects.items()}


REFERENCE_FIELDS = ('matched', 'unreported', 'outside_reference', 'same_outcomes', 'reported_cases', 'reported_passed')


def reconcile(rows, jobs, reference):
    # 호스팅은 프로젝트 집계만 보관했다. XML 합계를 클래스별로 나누지 않는다.
    suites = {}
    for row in rows:
        key = row['module'], row['classname'], row['name']
        expected = row['linux'] = reference.get(key)
        suite = key[0] + ':' + key[1].partition('$')[0]
        if suite not in suites:
            suites[suite] = dict(expected_methods=0, linux_cases=0, linux_passed=0,
                                 jobs={name: dict.fromkeys(REFERENCE_FIELDS, 0) for name in row['jobs']})
        group = suites[suite]
        if expected:
            group['expected_methods'] += 1
            group['linux_cases'] += expected.total()
            group['linux_passed'] += expected['passed']
        for name, actual in row['jobs'].items():
            counts = group['jobs'][name]
            if not expected:
                if actual:
                    counts['outside_reference'] += 1
            elif not actual:
                counts['unreported'] += 1
            else:
                counts['matched'] += 1
                if actual == expected:
                    counts['same_outcomes'] += 1
            if actual:
                counts['reported_cases'] += actual.total()
                counts['reported_passed'] += actual['passed']
    for suite, group in suites.items():
        module = suite.partition(':')[0]
        for name, counts in group['jobs'].items():
            summary = jobs[name]['reference']
            for field in summary:
                summary[field] += counts[field]
            counts['module_xml'] = bool(jobs[name]['projects'][module]['totals']['xml'])
    return suites


def matrix(by_job, jobs, reference=None):
    keys = sorted(set().union(*by_job.values(), reference[1] if reference else ()))
    rows = [dict(module=key[0], classname=key[1], name=key[2],
                 jobs={name: methods.get(key) for name, methods in by_job.items()}) for key in keys]
    common = {}
    for variant in RUNS:
        group = [name for name in by_job if jobs[name]['variant'] == variant]
        if len(group) < 2 or any(not jobs[name]['case_file'] for name in group):
            common[variant] = None
            continue
        shared = [row['jobs'] for row in rows if all(row['jobs'][name] for name in group)]
        same = sum(all(outcomes[name] == outcomes[group[0]] for name in group[1:]) for outcomes in shared)
        common[variant] = dict(jobs=group, methods=len(shared), same_outcomes=same)
    result = dict(methods=rows, common=common)
    if reference is not None:
        result['linux'], methods = reference
        for name in by_job:
            jobs[name]['reference'] = dict.fromkeys(REFERENCE_FIELDS, 0)
        result['suites'] = reconcile(rows, jobs, methods)
    return result


def compare(original: Path, control: Path, diagnostic: Path, *, linux43=None, linux51=None) -> dict:
    if (linux43 is None) != (linux51 is None):
        raise ValueError('두 계열의 Linux 기준 실행 폴더가 모두 필요함')
    linux = dict(line43=linux43, line51=linux51)
    roots = dict(original=original, control=control, diagnostic=diagnostic)
    pins = native.sources()
    digests = {line: native.patches(line) for line in pins}
    jobs, ids = {}, set()
    by_line = {line: {} for line in pins}
    for variant, pin in RUNS.items():
        root = roots[variant]
        record = receipt_archive.approved(pin['id'], pin['attempt'], pins)
        if record['variant'] != variant or record['commit'] != pin['sha']:
            raise ValueError(f'{variant}: 원장 실행 구분·커밋 불일치')
        native.check_inventory(root, record, ids)
        for name, job in record['jobs'].items():
            system, line = job['os'], job['line']
            result, evidence = receipt_archive.read_job(root / f'{name}.zip', record, job, pins[line],
                                                        extracted=root / name)
            projects = result['projects']
            if evidence is not None:
                expected = digests[line]
                if variant == 'diagnostic':
                    evidence.pop('diagnostic')  # 분류 태그는 사례 ID가 아니다.
                    expected = native.patches(line, diagnostic=system)
                native.check_cases(evidence, projects, system, line, expected)
            methods = method_counts(evidence, projects)
            by_line[line][name] = methods
            jobs[name] = dict(job, variant=variant, case_file=evidence is not None,
                              without_xml=native.coverage(projects)['without_xml'],
                              projects=project_counts(projects, methods),
                              **availability(job['totals'], methods))
    lines = {line: matrix(group, jobs, linux_reference(line, linux[line]) if linux[line] else None)
             for line, group in by_line.items()}
    return dict(decision='HOLD', origin='retained', runs=RUNS, sources=pins, jobs=jobs, lines=lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in (*RUNS, 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--linux43', type=Path, help='Linux 4.3.2 서비스 대조군 실행 폴더')
    parser.add_argument('--linux51', type=Path, help='Linux Beta-2 기본 사본을 포함하는 실행 폴더')
    parser.add_argument('--strict', action='store_true', help='사례별 식별이 불완전하면 보고 후 종료 1')
    args = parser.parse_args(argv)
    try:
        roots = {variant: getattr(args, variant) for variant in RUNS}
        output = args.output.resolve()
        roots.update(linux43=args.linux43, linux51=args.linux51)
        if output.suffix != '.json' or any(output.is_relative_to(root.resolve()) for root in roots.values() if root):
            raise ValueError('입력 폴더 밖의 새 JSON 파일 필요')
        report = compare(**roots)
        output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as stream:
            stream.write(provenance.encode(report))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, BadZipFile, ParseError, RecursionError) as exc:
        parser.error(str(exc))
    for name, job in report['jobs'].items():
        print(f"{name}: 식별자 기록 {job['reported']['tests']}/{job['totals']['tests']}, "
              f"별개 메서드 {job['distinct_methods']}, 미보관 {job['unavailable']['tests']}")
        if 'reference' in job:
            ref = job['reference']
            print(f"  Linux 기준 메서드 일치 {ref['matched']}, 미기록 {ref['unreported']}, "
                  f"기준 밖 {ref['outside_reference']}, 호스팅 통과 ID 기록 {ref['reported_passed']}건")
    print('HOLD · 메서드명 대조는 전체 사례의 동일성이나 통과를 보증하지 않습니다.')
    return int(args.strict and any(
        job['distinct_methods'] != job['totals']['tests'] or
        ('reference' in job and (job['reference']['unreported'] or job['reference']['outside_reference']))
        for job in report['jobs'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
