"""계열별 검토 근거와 아직 필요한 독립 검토·출처를 오프라인으로 분류한다."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urldefrag

from . import catalog, review_queue, reviews

FIELDS = ('cve', 'line', 'project', 'state', 'remaining', 'check', 'reason', 'decision_source',
          'source_relation', 'advisory', 'runtime_source', 'bom_source', 'coordinates')
REMAINING = {
    'pending': '계열별 사용 조건 대조 결과와 공개 출처 미기록 · 별도 검토자 대조 필요',
    'reviewing': '담당자 대조 마무리 · 별도 검토자가 근거와 결론을 원문에서 재확인',
    'needs-confirmation': '남은 질문에 대한 공급자 답변과 공개 출처 확보 후 독립 대조',
    'deferred': '보류 사유의 재검토 조건 충족 시 근거 갱신 후 독립 대조',
    'reviewed': '원장상 문서 검토 완료 · 승인 여부는 해당 변경의 PR에서 별도 확인',
}


def source_relation(source, advisory, runtime, bom):
    if not source:
        return 'absent'
    document = urldefrag(source).url
    for label, url in (('advisory', advisory), ('runtime', runtime), ('bom', bom)):
        if document == urldefrag(url).url:
            return label
    return 'other'


def coverage_rows(root, counts):
    _, current, _ = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    runtime = {(r['line'], r['project']): r['source'] for _, r in catalog.table(
        root, 'compatibility/runtime.csv', 'line tag java namespace project version source'.split())}
    boms = {(r['line'], r['artifact']): r['bom'] for _, r in catalog.table(
        root, 'compatibility/bom.csv', 'line project artifact version bom'.split())}
    candidates = sorted(catalog.select(current, 'core'), key=lambda r: (r['project'], r['cve']))
    for values in review_queue.review_rows(candidates, notes, decisions):
        row = dict(zip(review_queue.FIELDS, values, strict=True))
        cve, line, project, state = row['cve'], row['line'], row['project'], row['state']
        pom = runtime[line, project]
        bom = row['version_source']
        modules = row['modules'].split(', ')
        for module in modules:
            if boms[line, module] != bom:
                raise ValueError(f'{cve} {line} {module}: 권고 원장과 BOM 출처 불일치')
        coordinates = ', '.join(f"{module}:{row['version']}" for module in modules)
        relation = source_relation(row['source'], row['advisory'], pom, bom)
        counts[line][state] += 1
        yield (cve, line, project, state, REMAINING[state], row['check'], row['reason'], row['source'],
               relation, row['advisory'], pom, bom, coordinates)


def export(output, root=catalog.ROOT):
    target = review_queue.output_path(output, root)
    counts = {line: Counter() for line in catalog.LINES}
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / 'coverage.csv'
        review_queue.write_csv(pending, FIELDS, coverage_rows(root, counts))
        pending.replace(target)
    counts[None] = sum(counts.values(), Counter())
    return counts


def summary(counts):
    for line, states in counts.items():
        unresolved = states.total() - states['reviewed']
        yield (f'{line or "합계"} · 검토 단위 {states.total()}건 · 미완료 {unresolved}건(보류 포함) · '
               + ' '.join(f'{state}={states[state]}' for state in REMAINING))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--output', required=True, type=Path, help='저장소 build/ 아래의 검토 근거 CSV 경로')
    args = parser.parse_args()
    try:
        counts = export(args.output)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'계열별 검토 근거 분류 실패: {exc}\n')
    for line in summary(counts):
        print(line)


if __name__ == '__main__':
    main()
