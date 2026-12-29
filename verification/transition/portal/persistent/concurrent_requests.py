"""동일 DB에 붙은 두 판에 교대로 요청을 보내어도 업무 기록이 보존되는지 확인한다."""

from . import flow
from .flow import require


def _reads(session, number):
    return {'rows': session.request('api/requests'), 'audit': session.request(f'api/requests/{number}/audit'),
            'attachment_sha256': session.request(f'api/requests/{number}/attachment')}


def exercise(blue, green, demo, before):
    flow.check_stage('before', before, {})
    number = before['id']
    editor = flow.Session(blue, demo, 'editor', flow.BOOTS['before'])
    approver = flow.Session(green, demo, 'approver', flow.BOOTS['switch'])
    result = {'entry': editor.request('api/requests'), 'rows': editor.request('api/requests'),
              'audit': approver.request(f'api/requests/{number}/audit'),
              'attachment_sha256': editor.request(f'api/requests/{number}/attachment')}
    check(result, before)
    return result


def check(result, before):
    flow.check_stage('before', before, {})
    number = before['id']
    require(isinstance(result, dict) and set(result) == {'entry', 'rows', 'audit', 'attachment_sha256'},
            '교대 요청 기록 필드 오류')
    require(result['rows'] == before['rows'] == result['entry'], '교대 요청 후 신청 목록 불일치')
    require(result['audit'] == before['audit'], '교대 요청 후 원신청 감사 기록 변경')
    require(result['attachment_sha256'] == before['attachment_sha256'], '교대 요청 후 원첨부 변경')
