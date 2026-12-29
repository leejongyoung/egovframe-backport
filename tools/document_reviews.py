"""제출 후보 문서의 현재 검토 상태를 대조하거나 사람의 결정을 이력 끝에 추가한다."""

import argparse
import csv
import hashlib
import re
from datetime import UTC, datetime

from . import catalog, submission
from .phase2 import rows

LEDGER = 'contribution/document-reviews.csv'
PR = 'contribution/readme-pr.md'
LETTER = 'contribution/center-letter.md'
SEPARATE = (PR, LETTER)
FIELDS = ('recorded_at', 'document', 'sha256', 'state', 'reviewer', 'reason', 'checksum')
STATES = ('reviewing', 'changes-requested', 'deferred', 'approved')
TIME = '%Y-%m-%dT%H:%M:%S.%fZ'


def regular_file(root, name):
    path = root / name
    if (root / 'contribution').is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError(f'{name}: 일반 파일이 필요합니다.')
    return path


def digest(root, document):
    if document not in submission.DRAFTS and document not in SEPARATE:
        raise ValueError(f'검토 대상이 아닙니다: {document}')
    path = regular_file(root, document)
    with path.open('rb') as stream:
        data = stream.read(submission.MAX_DRAFT + 1)
    if not 0 < len(data) <= submission.MAX_DRAFT:
        raise ValueError(f'{document}: 초안 크기 오류')
    actual = hashlib.sha256(data).hexdigest()
    if document in submission.DRAFTS and submission.DRAFTS[document] != actual:
        raise ValueError(f'{document}: pending · 제출 목록의 SHA-256과 다릅니다. 다시 검토하세요.')
    return actual


def checksum(row, previous):
    # 필드 내 제어 문자를 금지하므로 NUL로 각 값의 경계를 구분할 수 있다.
    values = [row[key] for key in FIELDS[:-1]]
    if any(not value or not value.isprintable() or value.strip() != value for value in values):
        raise ValueError('검토 기록에 빈 값, 앞뒤 공백 또는 제어 문자가 있습니다.')
    if len(row['reviewer']) > 64 or len(row['reason']) > 1024:
        raise ValueError('검토자는 64자, 판단 이유는 1024자 이내로 기록하세요.')
    if row['document'] not in submission.DRAFTS and row['document'] not in SEPARATE:
        raise ValueError('검토 대상이 아닌 문서입니다.')
    if row['state'] not in STATES or not re.fullmatch('[a-f0-9]{64}', row['sha256']):
        raise ValueError('검토 상태 또는 문서 SHA-256 오류')
    try:
        stamp = datetime.strptime(row['recorded_at'], TIME)
    except ValueError as exc:
        raise ValueError('검토 시각 형식 오류') from exc
    if stamp.strftime(TIME) != row['recorded_at'] or (previous and row['recorded_at'] < previous['recorded_at']):
        raise ValueError('검토 시각 형식 또는 순서 오류')
    prior = previous['checksum'] if previous else ''
    return hashlib.sha256('\0'.join([prior, *values]).encode()).hexdigest()


def history(root):
    path = regular_file(root, LEDGER)
    with path.open('rb') as stream:
        if not stream.seek(0, 2):
            raise ValueError(f'{LEDGER}: 헤더 누락')
        stream.seek(-1, 2)
        if stream.read(1) != b'\n':
            raise ValueError(f'{LEDGER}: 마지막 줄이 닫히지 않았습니다.')
    previous = None
    for number, row in enumerate(rows(path, FIELDS), start=2):
        if row['checksum'] != checksum(row, previous):
            raise ValueError(f'{LEDGER}:{number}: 검토 이력 연결 해시 불일치')
        yield row
        previous = row


def record(root, document, state, sha256, reviewer, reason):
    path = regular_file(root, LEDGER)
    if path.stat().st_nlink != 1:
        raise ValueError(f'{LEDGER}: 다른 파일과 연결된 이력에는 기록할 수 없습니다.')
    lock = path.with_suffix('.lock')
    lock.touch(exist_ok=False)
    try:
        previous = None
        for row in history(root):
            previous = row
        if digest(root, document) != sha256:
            raise ValueError(f'{document}: 검토한 SHA-256과 현재 파일이 다릅니다.')
        row = dict(recorded_at=datetime.now(UTC).strftime(TIME), document=document, sha256=sha256,
                   state=state, reviewer=reviewer, reason=reason)
        row['checksum'] = checksum(row, previous)
        with path.open('a', encoding='utf-8', newline='') as stream:
            csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n').writerow(row)
    finally:
        lock.unlink()


def check(root, document=None):
    latest = {row['document']: row for row in history(root)}
    for name in (document,) if document else (*submission.DRAFTS, *SEPARATE):
        current = digest(root, name)
        decision = latest.get(name)
        stale = decision is not None and decision['sha256'] != current
        state = decision['state'] if decision and not stale else 'pending'
        yield name, current, state, stale


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    documents = (*submission.DRAFTS, *SEPARATE)
    status = commands.add_parser('check', help='현재 상태 대조', allow_abbrev=False)
    status.add_argument('document', nargs='?', choices=documents)
    status.add_argument('--require-approved', action='store_true', help='미승인 문서가 있으면 실패')
    log = commands.add_parser('history', help='과거 결정을 기록 순서로 표시')
    log.add_argument('document', nargs='?', choices=documents)
    add = commands.add_parser('record', help='직접 검토한 한 문서에 결정 추가', allow_abbrev=False)
    add.add_argument('document', choices=documents)
    add.add_argument('state', choices=STATES)
    add.add_argument('--sha256', required=True, help='검토한 원문의 SHA-256')
    add.add_argument('--reviewer', required=True, help='검토자 식별자')
    add.add_argument('--reason', required=True, help='판단 이유 한 줄')
    args = parser.parse_args()
    root = catalog.ROOT
    try:
        if args.command == 'record':
            record(root, args.document, args.state, args.sha256, args.reviewer, args.reason)
            print(f'검토 기록 추가 · {args.document} · {args.state}')
        elif args.command == 'history':
            count = 0
            for row in history(root):
                if args.document is None or row['document'] == args.document:
                    print('{recorded_at} {document} {sha256} {state} · {reviewer} · {reason}'.format(**row))
                    count += 1
            print(f'과거 결정 {count}건 · 현재 상태는 check로 확인하세요.')
        else:
            unapproved = 0
            for name, current, state, stale in check(root, args.document):
                print(f'{name} {current} {state}' + (' · 원문 변경' if stale else ''))
                unapproved += state != 'approved'
            print(f'미승인 문서 {unapproved}건 · 외부 제출은 별도 승인 필요')
            if unapproved and args.require_approved:
                parser.exit(1)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'문서 검토 이력 오류: {exc}\n')


if __name__ == '__main__':
    main()
