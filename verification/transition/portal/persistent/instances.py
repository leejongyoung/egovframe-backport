"""동일 DB에서 기동한 두 포털의 포트가 다르고 업무 응답이 같은지 확인한다."""

from . import flow
from .flow import require


def exercise(blue, green, demo, before):
    flow.check_stage('before', before, {})
    return {'blue': flow.Session(blue, demo, 'editor', flow.BOOTS['before']).request('api/requests'),
            'green': flow.Session(green, demo, 'editor', flow.BOOTS['switch']).request('api/requests')}


def check(result, before):
    flow.check_stage('before', before, {})
    require(isinstance(result, dict) and set(result) == {'blue', 'green'} and result['blue'] == result['green']
            and result['blue'] == before['rows'], '동시 기동 포털의 신청 조회 불일치')
