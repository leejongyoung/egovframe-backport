"""공유 DB 전환 시험의 승인을 커밋 관점으로 기록한다.

응답과 신청 목록, 감사·첨부 상태를 한 근거로 모은다. 복귀 대조는 복원본에서 한다.
"""

from . import flow
from .flow import require

STATES = ('PENDING', 'APPROVED')


def _snapshot(session, number):
    entries = session.request(f'api/requests/{number}/audit')
    flow.audit_matches(entries, ('APPLY', 'ATTACH', 'APPROVE'))
    return {'rows': session.request('api/requests'), 'audit': entries,
            'attachment_sha256': session.request(f'api/requests/{number}/attachment')}


def capture(green, demo, boot, before):
    """이행판 승인 직후의 커밋을 기록한다."""
    flow.check_stage('before', before, {})
    number = before['id']
    approver = flow.Session(green, demo, 'approver', boot)
    require(approver.request('api/approve', form={'id': number})
            == flow.item(number, flow.TITLE, 'APPROVED'), '이행판 승인 응답 불일치')
    return _snapshot(approver, number)


def check(result, before):
    flow.check_stage('before', before, {})
    number = before['id']
    require(isinstance(result, dict) and set(result) == {'rows', 'audit', 'attachment_sha256'}, '커밋 기록 필드 오류')
    require(result['rows'] == [flow.item(number, flow.TITLE, 'APPROVED'), *flow.SEED], '커밋 신청 목록 불일치')
    flow.audit_matches(result['audit'], ('APPLY', 'ATTACH', 'APPROVE'))
    require(result['audit'][:2] == before['audit'], '커밋 중 원신청 감사 기록 변경')
    require(result['attachment_sha256'] == before['attachment_sha256'], '커밋 첨부 불일치')
