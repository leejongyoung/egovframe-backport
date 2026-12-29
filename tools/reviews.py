"""공개 권고의 계열별 사용 조건, 담당자 결정과 독립 검토 이력을 대조한다."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime
from urllib.parse import urlsplit

from . import catalog
from .phase2 import rows

ROOT = catalog.ROOT
PRODUCTS = {
    'Spring Framework': 'framework',
    'Spring Security': 'security',
    'Spring Integration': 'integration',
}
STATES = {'reviewing', 'needs-confirmation', 'reviewed', 'deferred'}
NOTE_FIELDS = ('cve', 'line', 'condition', 'check', 'advisory')
DECISION_FIELDS = ('cve', 'line', 'state', 'reason', 'source')
HISTORY = 'reviews/history.csv'
EVENT_FIELDS = ('recorded_at', 'cve', 'line', 'sha256', 'state', 'reviewer', 'pr', 'reason', 'checksum')
EVENTS = STATES | {'approved', 'retracted'}
TIME = '%Y-%m-%dT%H:%M:%S.%fZ'
BOOT_FIELDS = ('catalog', 'cve', 'published', 'severity', 'version_43', 'decision_43',
               'range_43', 'fixes_43', 'version_51', 'decision_51', 'range_51', 'fixes_51',
               'oss_fixes', 'check', 'advisory')


def check_values(path, key, row):
    for name, value in row.items():
        if not value or value != value.strip() or not value.isprintable():
            raise ValueError(f'{path.name}: {key} 빈 값 또는 잘못된 공백: {name}')


def read_records(path, fields):
    for row in rows(path, fields):
        key = row['cve'], row['line']
        check_values(path, key, row)
        yield key, row


def load_reviews(current, root=ROOT):
    expected = {(row['cve'], line): row for line in catalog.LINES
                for row in catalog.select(current, 'core', line)}
    notes = {}
    for product, name in PRODUCTS.items():
        path = root / 'reviews' / f'{name}.csv'
        for key, note in read_records(path, NOTE_FIELDS):
            if key in notes:
                raise ValueError(f'{path.name}: 중복 검토 근거 {key}')
            entry = expected.get(key)
            if not entry or entry['project'] != product:
                raise ValueError(f'{path.name}: 제품 또는 대상 계열 불일치 {key}')
            if note['advisory'] != entry['advisory']:
                raise ValueError(f'{path.name}: 권고 URL 불일치 {key}')
            notes[key] = note
    missing = expected.keys() - notes.keys()
    if missing:
        raise ValueError(f'핵심 후보 근거 {len(missing)}건 누락: {sorted(missing)[:3]}')
    return notes


def load_decisions(notes, root=ROOT):
    decisions = {}
    path = root / 'reviews/decisions.csv'
    for key, decision in read_records(path, DECISION_FIELDS):
        if key not in notes or key in decisions:
            raise ValueError(f'{path.name}: 미등록 또는 중복 검토 상태 {key}')
        if decision['state'] not in STATES:
            raise ValueError(f'{path.name}: 알 수 없는 상태 {key}')
        url = urlsplit(decision['source'])
        if (url.scheme != 'https' or url.netloc not in {
                'spring.io', 'egovframe.go.kr', 'www.egovframe.go.kr',
                'maven.egovframe.go.kr', 'github.com', 'repo.maven.apache.org'}
                or not url.path.strip('/') or ' ' in decision['source']):
            raise ValueError(f'{path.name}: 공개 근거 URL 오류 {key}')
        decisions[key] = decision
    return decisions


def revisions(current, notes, decisions, root):
    """Hash only the rows and line-specific columns a reviewer actually compared."""
    if not decisions:
        return {}
    entries = {row['cve']: row for row in current}
    runtime = {(r['line'], r['project']): r for _, r in catalog.table(
        root, 'compatibility/runtime.csv', 'line tag java namespace project version source'.split())}
    boms = {(r['line'], r['artifact']): r for _, r in catalog.table(
        root, 'compatibility/bom.csv', 'line project artifact version bom'.split())}
    result = {}
    for key, decision in decisions.items():
        cve, line = key
        entry = entries[cve]
        suffix = catalog.LINES[line]
        other = tuple(f'_{s}' for s in catalog.LINES.values() if s != suffix)
        advisory = {k: v for k, v in entry.items() if not k.endswith(other)}
        modules = [boms[line, m] for m in entry[f'modules_{suffix}'].split(', ')]
        evidence = [advisory, runtime[line, entry['project']], modules, notes[key], decision]
        snapshot = json.dumps(evidence, sort_keys=True, separators=(',', ':')).encode()
        result[key] = hashlib.sha256(snapshot).hexdigest()
    return result


def history_path(root):
    path = root / HISTORY
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError(f'{HISTORY}: 일반 파일이 필요합니다.')
    return path


def event_checksum(key, row, previous, latest):
    """Chain file order globally, but validate approvals against the last event of this unit."""
    state = row['state']
    if (not re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,}', key[0]) or key[1] not in catalog.LINES
            or state not in EVENTS or not re.fullmatch('[0-9a-f]{64}', row['sha256'])):
        raise ValueError(f'{key}: 검토 대상·상태 또는 SHA-256 오류')
    if (len(row['reviewer']) > 39 or not re.fullmatch('[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*', row['reviewer'])
            or not re.fullmatch('[1-9][0-9]*', row['pr']) or len(row['reason']) > 1024):
        raise ValueError(f'{key}: 검토자·PR 번호 또는 사유 오류')
    try:
        stamp = datetime.strptime(row['recorded_at'], TIME)
    except ValueError as exc:
        raise ValueError(f'{key}: 검토 시각 오류') from exc
    if stamp.strftime(TIME) != row['recorded_at'] or (previous and row['recorded_at'] < previous['recorded_at']):
        raise ValueError(f'{key}: 검토 시각 형식 또는 순서 오류')
    if state in {'approved', 'retracted'}:
        if not latest or latest['state'] == 'retracted' or latest['sha256'] != row['sha256']:
            raise ValueError(f'{key}: 같은 근거의 직전 검토가 없거나 철회됨')
        if state == 'approved':
            if latest['state'] != 'reviewed' or latest['pr'] != row['pr']:
                raise ValueError(f'{key}: 같은 PR의 담당자 검토 완료 기록 필요')
            if latest['reviewer'].casefold() == row['reviewer'].casefold():
                raise ValueError(f'{key}: 담당자와 독립 승인자가 같음')
    prior = previous['checksum'] if previous else ''
    return hashlib.sha256('\0'.join([prior, *(row[k] for k in EVENT_FIELDS[:-1])]).encode()).hexdigest()


def history(root):
    path = history_path(root)
    with path.open('rb') as stream:
        if not stream.seek(0, 2):
            raise ValueError(f'{HISTORY}: 헤더 누락')
        stream.seek(-1, 2)
        if stream.read(1) != b'\n':
            raise ValueError(f'{HISTORY}: 마지막 줄이 닫히지 않았습니다.')
    previous = None
    latest = {}
    for key, row in read_records(path, EVENT_FIELDS):
        if row['checksum'] != event_checksum(key, row, previous, latest.get(key)):
            raise ValueError(f'{key}: 검토 이력 연결 해시 불일치')
        previous = latest[key] = row
        yield key, row


def history_problem(decision, revision, latest):
    if not decision:
        if latest and latest['state'] != 'retracted':
            return '상태 행 삭제 · 기존 검토 철회 필요'
    elif not latest:
        return '담당자 검토 이력 누락'
    elif latest['state'] == 'retracted':
        return '철회됨 · 새 검토 필요'
    elif latest['sha256'] != revision:
        return '근거 변경 · 재검토 필요'
    elif decision['state'] == 'reviewed':
        if latest['state'] != 'approved':
            return '독립 승인 필요'
    elif latest['state'] != decision['state']:
        return '담당자 결정과 검토 이력 불일치'


def check_history(current, notes, decisions, root=ROOT):
    latest = dict(history(root))
    digests = revisions(current, notes, decisions, root)
    for key in sorted(decisions.keys() | latest.keys()):
        problem = history_problem(decisions.get(key), digests.get(key), latest.get(key))
        if problem:
            raise ValueError(f'{key}: {problem}')
    return sum(row['state'] == 'approved' for row in latest.values())


def record(root, key, state, sha256, reviewer, pr, reason):
    path = history_path(root)
    if path.stat().st_nlink != 1:
        raise ValueError(f'{HISTORY}: 다른 파일과 연결된 이력에는 기록할 수 없습니다.')
    lock = path.with_suffix('.lock')
    lock.touch(exist_ok=False)
    try:
        previous = latest = None
        for unit, previous in history(root):
            if unit == key:
                latest = previous
        # A withdrawal cites the old revision, even if the unit has since left the catalog.
        if state != 'retracted':
            _, current, _ = catalog.load(root)
            notes = load_reviews(current, root)
            decision = load_decisions(notes, root).get(key)
            expected = 'reviewed' if state == 'approved' else state
            if not decision or decision['state'] != expected:
                raise ValueError(f'{key}: decisions.csv의 해당 상태 행 필요')
            if revisions(current, notes, {key: decision}, root)[key] != sha256:
                raise ValueError(f'{key}: 검토한 SHA-256과 현재 근거 불일치')
        row = dict(recorded_at=datetime.now(UTC).strftime(TIME), cve=key[0], line=key[1],
                   sha256=sha256, state=state, reviewer=reviewer, pr=pr, reason=reason)
        check_values(path, key, row)
        row['checksum'] = event_checksum(key, row, previous, latest)
        with path.open('a', encoding='utf-8', newline='') as stream:
            csv.DictWriter(stream, EVENT_FIELDS, lineterminator='\n').writerow(row)
    finally:
        lock.unlink()


def show_history(root, current, notes, decisions, key):
    latest = None
    for unit, row in history(root):
        if unit == key:
            print('{recorded_at} {state} {reviewer} PR #{pr} {sha256} · {reason}'.format(**row))
            latest = row
    if not latest and key not in notes:
        raise ValueError(f'{key}: 등록되지 않은 검토 단위')
    decision = decisions.get(key)
    digest = revisions(current, notes, {key: decision}, root)[key] if decision else None
    state = decision['state'] if decision else 'pending' if key in notes else '대상 제외'
    print(*key, state, digest or '–', '·', history_problem(decision, digest, latest) or '이력 대조 일치')


def check_boot(current, previous, root=ROOT):
    expected = {(name, row['cve']): row for name, records in [('egov.3', current), ('prior', previous)]
                for row in records if row['project'] == 'Spring Boot'}
    count = len(expected)
    for row in rows(root / 'reviews/boot.csv', BOOT_FIELDS):
        key = row['catalog'], row['cve']
        source = expected.pop(key, None)
        if source is None or not row['check'].strip():
            raise ValueError(f'boot.csv: 미등록·중복 또는 사용 조건 누락 {key}')
        for field in BOOT_FIELDS:
            if field not in ('catalog', 'check') and source[field] != row[field]:
                raise ValueError(f'boot.csv: {key} 원장과 다른 {field}')
    if expected:
        raise ValueError(f'boot.csv: 누락된 권고 {sorted(expected)[:3]}')
    return count


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check', help='조건·상태·독립 승인 이력 대조')
    log = commands.add_parser('history', help='한 계열의 이력과 현재 근거 SHA-256 조회')
    add = commands.add_parser('record', help='직접 검토한 한 건의 이력 추가', allow_abbrev=False)
    for command in (log, add):
        command.add_argument('cve')
        command.add_argument('line', choices=catalog.LINES)
    add.add_argument('state', choices=sorted(EVENTS))
    add.add_argument('--sha256', required=True, help='검토한 근거 SHA-256')
    add.add_argument('--reviewer', required=True, help='본인의 GitHub 계정명')
    add.add_argument('--pr', required=True, help='비공개 검토 PR 번호')
    add.add_argument('--reason', required=True, help='판단 이유 한 줄')
    args = parser.parse_args(argv)
    try:
        if args.command == 'record':
            record(root, (args.cve, args.line), args.state, args.sha256, args.reviewer, args.pr, args.reason)
            print('검토 이력 추가 ·', args.cve, args.line, args.state)
            return
        _, current, previous = catalog.load(root)
        notes = load_reviews(current, root)
        decisions = load_decisions(notes, root)
        if args.command == 'history':
            show_history(root, current, notes, decisions, (args.cve, args.line))
            return
        boot = check_boot(current, previous, root)
        approvals = check_history(current, notes, decisions, root)
    except (ValueError, csv.Error, OSError) as exc:
        parser.exit(1, f'공개 권고 검토 근거 오류: {exc}\n')
    print(f'핵심 권고 {len({cve for cve, _ in notes})}건 · 계열별 근거 {len(notes)}건 · Boot 별도 {boot}건')
    print(f'독립 승인 이력 일치 {approvals}/{len(notes)}건')
    for line in catalog.LINES:
        states = Counter(decisions.get(key, {}).get('state', 'pending') for key in notes if key[1] == line)
        print(line, ' '.join(f'{key}={n}' for key, n in sorted(states.items())))


if __name__ == '__main__':
    main()
