"""한 번의 로컬 쓰기 중지·복원에서 관측한 구간과 커밋 보존량만 계산한다."""

from collections import Counter
from itertools import pairwise

from . import resume
from .flow import require

MARKS = ('stopped', 'captured', 'restoring', 'ready', 'verified')


def _committed(rows, audit, attachment):
    # 첨부와 이력은 원신청 한 건에 대한 조회다. 같은 동작의 재실행은 시각이 달라도 중복이다.
    require(isinstance(rows, list) and isinstance(audit, list) and isinstance(attachment, str),
            '신청·감사 기록·첨부 근거 형식 오류')
    counts = Counter()
    for row in rows:
        require(isinstance(row, dict) and type(row.get('id')) is int, '신청 번호 오류')
        counts['request', row['id']] += 1
    for event in audit:
        require(isinstance(event, dict) and isinstance(event.get('action'), str), '감사 동작 오류')
        counts['audit', event['action']] += 1
    counts['attachment', attachment] += 1
    return counts


def measure(marks, before, resumed):
    """나노초 단위. 복원 시작부터 업무 확인까지는 recovery_ns + verification_ns다."""
    require(isinstance(marks, dict) and marks.keys() == set(MARKS), '복귀 시각 필드 누락 또는 초과')
    require(all(type(t) is int and t > 0 for t in marks.values())
            and all(marks[a] < marks[b] for a, b in pairwise(MARKS)), '복귀 시각 값 또는 순서 오류')
    require(isinstance(before, dict) and isinstance(resumed, dict), '복귀 전후 업무 근거 누락')

    # 승인·재신청은 재개 후의 새 커밋이므로 복원 직후 조회에만 원본을 대조한다.
    original = _committed(before.get('rows'), before.get('audit'), before.get('attachment_sha256'))
    entry = _committed(resumed.get('entry'), resumed.get('entry_audit'), resumed.get('entry_attachment_sha256'))
    lost = (original - entry).total()
    duplicates = sum(max(0, count - 1) for count in entry.values())
    require(not lost and not duplicates, f'복원 직후 손실 {lost}건·중복 {duplicates}건')
    # 건수가 같아도 내용·시각·순서가 바뀌거나 재개 후 중복 반영되면 실패한다.
    resume.check(resumed, before)
    return {'backup_ns': marks['captured'] - marks['stopped'],
            'window_ns': marks['ready'] - marks['stopped'],
            'recovery_ns': marks['ready'] - marks['restoring'],
            'verification_ns': marks['verified'] - marks['ready'],
            'lost': lost, 'duplicates': duplicates}
