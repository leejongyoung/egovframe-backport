"""핵심 권고의 계열별 검토 대기열과 권고별 담당 범위를 오프라인 CSV로 내보낸다."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from . import catalog, reviews

FIELDS = ('cve', 'line', 'project', 'severity', 'state', 'version', 'modules', 'range', 'fixes',
          'version_source', 'condition', 'check', 'advisory', 'reason', 'source')
ROLES = {
    'Spring Framework': '애플리케이션 구성 담당자',
    'Spring Security': '인증·인가 설정 담당자',
    'Spring Integration': '메시지 연계 담당자',
}
SCOPE_LINE_FIELDS = ('state', 'version', 'modules', 'version_source', 'check')
SCOPE_FIELDS = ('cve', 'project', 'severity', 'published', 'title', 'role', 'units', 'lines',
                'advisory', 'evidence', *(f'{field}_{suffix}' for suffix in catalog.LINES.values()
                                          for field in SCOPE_LINE_FIELDS))


def review_rows(candidates, notes, decisions):
    for line, suffix in catalog.LINES.items():
        for row in catalog.select(candidates, 'core', line):
            key = row['cve'], line
            note = notes[key]
            decision = decisions.get(key, {})
            yield (row['cve'], line, row['project'], row['severity'], decision.get('state', 'pending'),
                   row[f'version_{suffix}'], row[f'modules_{suffix}'], row[f'range_{suffix}'],
                   row[f'fixes_{suffix}'], row[f'source_{suffix}'], note['condition'], note['check'],
                   note['advisory'], decision.get('reason', ''), decision.get('source', ''))


def scope_rows(candidates, notes, decisions):
    for row in candidates:
        cve, project = row['cve'], row['project']
        lines = []
        detail = []
        for line, suffix in catalog.LINES.items():
            key = cve, line
            if key not in notes:
                detail.extend(('',) * len(SCOPE_LINE_FIELDS))
                continue
            lines.append(line)
            detail.extend((decisions.get(key, {}).get('state', 'pending'), row[f'version_{suffix}'],
                           row[f'modules_{suffix}'], row[f'source_{suffix}'], notes[key]['check']))
        yield (cve, project, row['severity'], row['published'], row['title'], ROLES[project],
               len(lines), ', '.join(lines), row['advisory'], f'reviews/{reviews.PRODUCTS[project]}.csv',
               *detail)


def output_path(output, root):
    target = output.resolve()
    if (not target.is_relative_to(root.resolve() / 'build') or target.suffix != '.csv'
            or output.is_symlink() or target.is_dir()):
        raise ValueError('출력은 저장소 build/ 아래의 .csv 파일이어야 합니다.')
    return target


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(fields)
        writer.writerows(rows)


def export(output, root=catalog.ROOT, *, scope_output=None):
    target = output_path(output, root)
    if scope_output is not None:
        scope = output_path(scope_output, root)
        if scope.is_relative_to(target) or target.is_relative_to(scope):
            raise ValueError('대기열과 담당 범위는 서로 다른 파일을 지정하세요.')
    _, current, _ = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    candidates = sorted(catalog.select(current, 'core'),
                        key=lambda r: (r['project'], catalog.SEVERITIES.index(r['severity']), r['cve']))
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        queue_csv = Path(directory) / 'queue.csv'
        write_csv(queue_csv, FIELDS, review_rows(candidates, notes, decisions))
        if scope_output is not None:
            scope.parent.mkdir(parents=True, exist_ok=True)
            scope_csv = Path(directory) / 'scope.csv'
            write_csv(scope_csv, SCOPE_FIELDS, scope_rows(candidates, notes, decisions))
            scope_csv.replace(scope)
        queue_csv.replace(target)
    return len(notes), len(notes) - len(decisions)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--output', required=True, type=Path, help='저장소 build/ 아래의 계열별 대기열 CSV 경로')
    parser.add_argument('--scope-output', type=Path, help='저장소 build/ 아래의 권고별 담당 범위 CSV 경로')
    args = parser.parse_args()
    try:
        total, waiting = export(args.output, scope_output=args.scope_output)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'담당자 검토 대기열 생성 실패: {exc}\n')
    print(f'계열별 검토 단위 {total}건 · 대기 {waiting}건')


if __name__ == '__main__':
    main()
