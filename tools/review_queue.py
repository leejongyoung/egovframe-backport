"""핵심 권고의 계열별 근거와 담당자 검토 상태를 오프라인 CSV로 내보낸다."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from . import catalog, reviews

FIELDS = ('cve', 'line', 'project', 'severity', 'state', 'version', 'modules', 'range', 'fixes',
          'version_source', 'condition', 'check', 'advisory', 'reason', 'source')


def review_rows(current, notes, decisions):
    def order(row):
        return row['project'], catalog.SEVERITIES.index(row['severity']), row['cve']

    for line, suffix in catalog.LINES.items():
        for row in sorted(catalog.select(current, 'core', line), key=order):
            key = row['cve'], line
            note = notes[key]
            decision = decisions.get(key, {})
            yield (row['cve'], line, row['project'], row['severity'], decision.get('state', 'pending'),
                   row[f'version_{suffix}'], row[f'modules_{suffix}'], row[f'range_{suffix}'],
                   row[f'fixes_{suffix}'], row[f'source_{suffix}'], note['condition'], note['check'],
                   note['advisory'], decision.get('reason', ''), decision.get('source', ''))


def export(output, root=catalog.ROOT):
    target = output.resolve()
    if not target.is_relative_to(root.resolve() / 'build') or target.suffix != '.csv' or output.is_symlink():
        raise ValueError('출력은 저장소 build/ 아래의 .csv 파일이어야 합니다.')
    _, current, _ = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(FIELDS)
            writer.writerows(review_rows(current, notes, decisions))
        pending.replace(target)
    return len(notes), len(notes) - len(decisions)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--output', required=True, type=Path, help='저장소 build/ 아래의 CSV 경로')
    args = parser.parse_args()
    try:
        total, waiting = export(args.output)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'담당자 검토 대기열 생성 실패: {exc}\n')
    print(f'계열별 검토 단위 {total}건 · 대기 {waiting}건')


if __name__ == '__main__':
    main()
