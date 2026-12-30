"""조회 전용으로 겹쳐 기동한 이행판에서 전환 직전 신청을 읽어 처리 시간을 기록한다."""

from time import monotonic_ns

from . import flow, pause
from .flow import require


def _read(session, number):
    started = monotonic_ns()
    me = session.request('api/me')
    rows = session.request('api/requests')
    attachment = session.request(f'api/requests/{number}/attachment')
    elapsed = monotonic_ns() - started
    require(me['username'] and me['role'] == me['username'].upper() and me['boot'] == flow.BOOTS['switch'],
            '조회 계정·Boot 불일치')
    require(rows == [flow.item(number, flow.TITLE)] + flow.SEED, '전환 직전 신청 목록 불일치')
    require(attachment and type(attachment) is str and len(attachment) == 64, '전환 중 첨부 바이트 불일치')
    return {'me': me, 'rows': rows, 'attachment': attachment, 'read_ns': elapsed}


def exercise(blue, reader, demo, before):
    flow.check_stage('before', before, {})
    result = {'read_ns': 0, 'reads': {}}
    for user in pause.USERS:
        session = flow.Session(reader, demo, user, flow.BOOTS['switch'])
        result['reads'][user] = _read(session, before['id'])
    result['read_ns'] = max(read['read_ns'] for read in result['reads'].values())
    require(type(result['read_ns']) is int and result['read_ns'] >= 0, '조회 시간 기록 오류')
    check(result, before)
    return result


def check(result, before):
    require(isinstance(result, dict) and set(result) == {'read_ns', 'reads'}, '조회 기록 필드 오류')
    require(type(result['read_ns']) is int and result['read_ns'] >= 0, '조회 시간 기록 오류')
    require(isinstance(result['reads'], dict) and set(result['reads']) == set(pause.USERS), '조회 기록 역할 불일치')
    for user, record in result['reads'].items():
        require(record['me'] == {'username': user, 'role': user.upper(), 'boot': flow.BOOTS['switch']}
                and record['rows'] == [flow.item(before['id'], flow.TITLE), *flow.SEED]
                and record['attachment'] == before['attachment_sha256']
                and type(result['read_ns']) is int and record['read_ns'] >= 0, f'{user}: 전환 중 조회 기록 불일치')
