"""동일 DB의 두 판에 교대로 승인·신청을 요청해도 커밋이 보존되는지 확인한다."""

from . import flow
from .flow import require


def exercise(blue, green, demo, before):
    flow.check_stage('before', before, {})
    number = before['id']
    approver = flow.Session(green, demo, 'approver', flow.BOOTS['switch'])
    approved = approver.request('api/approve', form={'id': number})
    result = {'rows': approver.request('api/requests'), 'audit': approver.request(f'api/requests/{number}/audit'),
              'attachment_sha256': approver.request(f'api/requests/{number}/attachment')}
    check(result, before)
    return result


def check(result, before):
    flow.check_stage('before', before, {})
    number = before['id']
    require(isinstance(result, dict) and set(result) == {'rows', 'audit', 'attachment_sha256'},
            '전환 대조 기록 필드 오류')
    require(result['rows'] == [flow.item(number, flow.TITLE, 'APPROVED'), *flow.SEED], '전환 대조 목록 불일치')
    flow.audit_matches(result['audit'], ('APPLY', 'ATTACH', 'APPROVE'))
    require(result['audit'][:2] == before['audit'], '전환 대조 중 감사 기록 변경')
    require(result['attachment_sha256'] == before['attachment_sha256'], '전환 대조 첨부 불일치')
