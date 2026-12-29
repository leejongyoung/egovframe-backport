"""강제 중단 뒤 새 JVM·새 세션으로 로그인해 기준판 세션 복구를 확인한다."""

from . import flow
from .flow import require


def exercise(blue, green, demo, before):
    flow.check_stage('before', before, {})
    return _login(blue, demo)


def check(result, before):
    require(isinstance(result, dict) and set(result) == {'me', 'rows'}, '재로그인 기록 필드 오류')
    require(result['me'] == {'username': 'editor', 'role': 'EDITOR', 'boot': flow.BOOTS['before']},
            '재로그인 계정·Boot 불일치')
    require(result['rows'] == before['rows'], '재로그인 후 신청 목록 불일치')


def _login(port, demo):
    session = flow.Session(port, demo, 'editor', flow.BOOTS['before'])
    return {'me': {'username': 'editor', 'role': 'EDITOR', 'boot': session.boot},
            'rows': session.request('api/requests')}
