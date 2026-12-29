"""강제 중단 뒤 기준판이 새 JVM·새 세션으로 원본 DB를 다시 열어 신청을 대조한다."""

from . import flow
from .flow import require


def exercise(blue, green, demo, before):
    flow.check_stage('before', before, {})
    approver = flow.Session(green, demo, 'approver', flow.BOOTS['switch'])
    approved = approver.request('api/approve', form={'id': before['id']})
    rows = approver.request('api/requests')
    result = {'rows': rows, 'audit': approver.request(f"api/requests/{before['id']}/audit"),
              'attachment_sha256': approver.request(f"api/requests/{before['id']}/attachment")}
    check(result, before)
    return result


def check(result, before):
    flow.check_stage('before', before, {})
    number = before['id']
    require(isinstance(result, dict) and set(result) == {'rows', 'audit', 'attachment_sha256'},
            '복귀 대조 기록 필드 오류')
    require(result['rows'] == [flow.item(number, flow.TITLE, 'APPROVED'), *flow.SEED],
            '복귀 대조 중 승인 신청 목록 불일치')
    require(result['audit'] == [*before['audit'][:2],
                               {'actor': 'approver', 'action': 'APPROVE',
                                'createdAt': result['audit'][2]['createdAt']}], '복귀 대조 감사 기록 오류')
    require(result['attachment_sha256'] == before['attachment_sha256'], '복귀 대조 첨부 불일치')
