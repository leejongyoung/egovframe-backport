"""백업에서 복원한 기준판 DB를 다시 열어 원신청을 읽고 재개 전 상태를 확인한다."""

from . import flow
from .flow import require


def exercise(adapter, container, password, blue, demo, before):
    flow.check_stage('before', before, {})
    session = flow.Session(blue, demo, 'editor', flow.BOOTS['before'])
    result = {'rows': session.request('api/requests'),
              'audit': session.request(f"api/requests/{before['id']}/audit"),
              'attachment_sha256': session.request(f"api/requests/{before['id']}/attachment")}
    check(result, before)
    return result


def check(result, recovered):
    require(isinstance(result, dict) and set(result) == {'rows', 'audit', 'attachment_sha256'},
            '복원 조회 기록 필드 오류')
    require(result['rows'] == recovered['rows'] and isinstance(result['rows'], list) and result['rows'],
            '복원 직후 신청 목록 불일치')
    require(result['attachment_sha256'] == recovered['attachment_sha256'], '복원 직후 첨부 불일치')
