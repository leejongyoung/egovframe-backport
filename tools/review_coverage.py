"""계열별 검토 근거와 아직 필요한 독립 검토·출처를 오프라인으로 분류한다."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urldefrag

from . import advisory_evidence, catalog, provenance, review_queue, reviews

FIELDS = ('cve', 'line', 'project', 'state', 'remaining', 'check', 'reason', 'decision_source',
          'source_relation', 'advisory', 'runtime_source', 'bom_source', 'coordinates',
          'severity', 'role', 'condition', 'range', 'fixes', 'oss_fixes', 'fix_evidence',
          'independent_review', 'history_problem')
REFRESH_FIELDS = ('comparison', 'differences', 'limited', 'revisions', 'recheck',
                  'input_sha256', 'previous_sha256')
SUMMARIES = {
    'Spring Framework': {'43': 'framework-53', '51': 'framework-62'},
    'Spring Security': {'43': 'security-5', '51': 'security-6'},
    'Spring Integration': {'43': 'integration-5', '51': 'integration-6'},
}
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


def summary_rows(path):
    """Only candidate tables have a Spring advisory link in the first cell."""
    with path.open(encoding='utf-8') as stream:
        for number, text in enumerate(stream, 1):
            if text.startswith('| [CVE-'):
                cells = [cell.strip() for cell in text.strip().removesuffix('|').split('|')[1:]]
                yield number, cells


def fix_evidence(root, scope, notes):
    evidence = {}
    for project, names in SUMMARIES.items():
        for line, suffix in catalog.LINES.items():
            path = f'reviews/{names[suffix]}.md'
            for number, cells in summary_rows(root / path):
                cve = cells[0][1:].partition(']')[0]
                key = cve, line
                at = f'{path}:{number} {cve} {line}'
                catalog.require(key in notes and scope[cve]['project'] == project,
                                at, '수정판 근거의 제품·대상 계열 불일치')
                catalog.require(key not in evidence, at, '수정판 근거 중복')
                entry = scope[cve]
                catalog.require(cells[0] == f"[{cve}]({entry['advisory']})", at, '공식 권고 URL 불일치')
                catalog.require(len(cells) >= 4 and cells[-1], at, '호환성 확인 자료 누락')
                interval, arrow, managed = cells[-3].rpartition(' → ')
                if arrow:
                    catalog.require(interval.replace('–', ' ~ ') == entry[f'range_{suffix}'],
                                    at, '수정판 대상 범위 불일치')
                catalog.require(entry[f'fixes_{suffix}'] == f'{managed} (enterprise)',
                                at, '계열별 Enterprise 수정판 불일치')
                catalog.require(cells[-2] and cells[-2] == entry['oss_fixes'], at, 'OSS 수정판 불일치')
                evidence[key] = f'{path}#L{number}'
    missing = notes.keys() - evidence.keys()
    if missing:
        raise ValueError(f'수정판 근거 {len(missing)}건 누락: {sorted(missing)[:3]}')
    return evidence


def references(path, scope):
    digest, rows = advisory_evidence.snapshot(path, scope)
    return digest, {cve: advisory_evidence.reconcile(ledger, rows.get(cve))
                    for cve, ledger in scope.items()}


def reference_status(current, previous, line, problem):
    # Common fields belong to both units. A correction to a single managed line does not.
    suffix = catalog.LINES[line]
    fields = (*advisory_evidence.META, 'artifacts', 'oss_fixes', 'versions', f'version_{suffix}',
              f'range_{suffix}', f'modules_{suffix}', f'fixes_{suffix}')
    changes = {k: v for k, v in current.get('differences', {}).items() if k in fields}
    limited = [k for k in current.get('limited', ()) if k in fields]
    revisions = []
    if previous is not None:
        if ('spring' in previous) != ('spring' in current):
            revisions.append('present')
        elif 'spring' in current:
            revisions = [k for k in fields
                         if previous['spring'].get(k) != current['spring'].get(k)
                         or (k in previous['limited']) != (k in limited)]

    actions = []
    if 'spring' not in current:
        status = 'missing'
        actions.append('입력 범위와 Spring 원문에서 식별자 재확인')
    else:
        status = 'changed' if changes else 'limited' if limited else 'same'
        if changes:
            actions.append('원장과 Spring 값 대조: ' + ', '.join(changes))
        if limited:
            actions.append('원문에서 보완: ' + ', '.join(limited))
    if revisions:
        actions.append('이전 입력과 재대조: ' + ', '.join(revisions))
    if problem:
        actions.append(problem)
    return (status, json.dumps(changes, ensure_ascii=False) if changes else '', ', '.join(limited),
            ', '.join(revisions), ' · '.join(actions))


def coverage_rows(root, counts, *, source=None, previous=None, detailed=False):
    _, current, _ = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    runtime = {(r['line'], r['project']): r['source'] for _, r in catalog.table(
        root, 'compatibility/runtime.csv', 'line tag java namespace project version source'.split())}
    boms = {(r['line'], r['artifact']): r['bom'] for _, r in catalog.table(
        root, 'compatibility/bom.csv', 'line project artifact version bom'.split())}
    candidates = sorted(catalog.select(current, 'core'),
                        key=lambda r: (r['project'], catalog.SEVERITIES.index(r['severity']), r['cve']))
    if source is None and previous is not None:
        raise ValueError('--previous를 지정하려면 --input이 필요합니다.')
    # The phase 7 status report needs only the ledger and per-line state counts.
    if detailed or source is not None:
        scope = {row['cve']: row for row in candidates}
        evidence = fix_evidence(root, scope, notes)
        events = dict(reviews.history(root))
        revisions = reviews.revisions(current, notes, decisions, root)
    if source is not None:
        digest, latest = references(source, scope)
        prior_digest, prior = references(previous, scope) if previous is not None else ('', {})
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
        base = (cve, line, project, state, REMAINING[state], row['check'], row['reason'], row['source'],
                relation, row['advisory'], pom, bom, coordinates)
        if not detailed and source is None:
            yield base
            continue
        key = cve, line
        problem = reviews.history_problem(decisions.get(key), revisions.get(key), events.get(key))
        independent = 'recorded' if state == 'reviewed' and not problem else 'pending'
        detail = (row['severity'], review_queue.ROLES[project], row['condition'], row['range'],
                  row['fixes'], scope[cve]['oss_fixes'], evidence[key], independent, problem or '')
        if source is None:
            yield (*base, *detail)
        else:
            refresh = reference_status(latest[cve], prior.get(cve), line, problem)
            yield (*base, *detail, *refresh, digest, prior_digest)


def export(output, root=catalog.ROOT, *, source=None, previous=None):
    target = review_queue.output_path(output, root)
    if any(path is not None and path.resolve() == target for path in (source, previous)):
        raise ValueError('입력과 출력 경로는 달라야 합니다.')
    counts = {line: Counter() for line in catalog.LINES}
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / 'coverage.csv'
        rows = coverage_rows(root, counts, source=source, previous=previous, detailed=True)
        review_queue.write_csv(pending, FIELDS if source is None else FIELDS + REFRESH_FIELDS, rows)
        provenance.check(root)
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
    parser.add_argument('--input', type=Path, help='원장·이력 재대조에 쓸 tools.sync 정규화 JSON')
    parser.add_argument('--previous', type=Path, help='변경 항목을 찾을 이전 tools.sync 정규화 JSON')
    parser.add_argument('--output', required=True, type=Path, help='저장소 build/ 아래의 검토 근거 CSV 경로')
    args = parser.parse_args()
    try:
        counts = export(args.output, source=args.input, previous=args.previous)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'계열별 검토 근거 분류 실패: {exc}\n')
    for line in summary(counts):
        print(line)


if __name__ == '__main__':
    main()
