"""배치 신청이 커밋된 뒤 전환 직전 목록과 대조해 누락·중복을 확인한다."""

from . import flow
from .flow import require


def exercise(blue, green, demo, before):
    flow.check_stage('before', before, {})
    return {'rows': flow.Session(blue, demo, 'approver', flow.BOOTS['before']).request('api/requests')}


def check(result, before):
    require(isinstance(result, dict) and set(result) == {'rows'} and isinstance(result['rows'], list)
            and result['rows'] == before['rows'], '전환 직전 신청 목록 불일치')
