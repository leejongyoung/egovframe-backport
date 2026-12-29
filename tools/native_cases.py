"""보관한 x64 시험의 메서드 식별자와 식별자가 없는 XML 사례 수를 OS별로 대조한다."""

import argparse
from collections import Counter, defaultdict
import csv
from itertools import chain
from pathlib import Path
from zipfile import BadZipFile

from verification.runtime.native import cases
from . import native_compare as native, provenance, receipt_archive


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


def matrix(by_job, jobs):
    keys = sorted(set().union(*by_job.values()))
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
    return dict(methods=rows, common=common)


def compare(original: Path, control: Path, diagnostic: Path) -> dict:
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
                              **availability(job['totals'], methods))
    lines = {line: matrix(group, jobs) for line, group in by_line.items()}
    return dict(decision='HOLD', origin='retained', runs=RUNS, sources=pins, jobs=jobs, lines=lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in (*RUNS, 'output'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--strict', action='store_true', help='사례별 식별이 불완전하면 보고 후 종료 1')
    args = parser.parse_args(argv)
    try:
        roots = {variant: getattr(args, variant) for variant in RUNS}
        output = args.output.resolve()
        if output.suffix != '.json' or any(output.is_relative_to(root.resolve()) for root in roots.values()):
            raise ValueError('입력 폴더 밖의 새 JSON 파일 필요')
        report = compare(**roots)
        output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as stream:
            stream.write(provenance.encode(report))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, BadZipFile, RecursionError) as exc:
        parser.error(str(exc))
    for name, job in report['jobs'].items():
        print(f"{name}: 식별자 기록 {job['reported']['tests']}/{job['totals']['tests']}, "
              f"별개 메서드 {job['distinct_methods']}, 미보관 {job['unavailable']['tests']}")
    print('HOLD · 보관한 메서드명만 대조했으며 전체 사례의 동일성이나 통과를 보증하지 않습니다.')
    return int(args.strict and any(job['distinct_methods'] != job['totals']['tests']
                                   for job in report['jobs'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
