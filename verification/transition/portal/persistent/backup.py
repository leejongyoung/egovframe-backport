"""중지한 포털의 논리 백업을 메모리로만 전달하고 별도 DB의 업무 지문을 비교한다."""

from hashlib import sha256
import re
from typing import NamedTuple

from . import postgres
from .mysql import mysql


class _Fingerprints(NamedTuple):
    state: str
    requests: bytes


def _business_sql(adapter):
    # 필드 경계와 NULL을 보존한다. 첨부 원문은 JSON에 넣지 않고 바이너리 그대로 해시한다.
    if adapter is postgres:
        content = "encode(sha256(content), 'hex')"

        def row(fields):
            return f"encode(sha256(convert_to(json_build_array({fields})::text, 'UTF8')), 'hex')"
    else:
        content = 'sha2(content, 256)'

        def row(fields):
            return f'sha2(json_array({fields}), 256)'

    return f"""
        SELECT 'schema', version FROM portal_schema;
        SELECT 'request', {row('id, applicant, title, status, approved_by, request_key')}
            FROM work_request ORDER BY id;
        SELECT 'attachment', {row('request_id, filename, ' + content)}
            FROM work_attachment ORDER BY request_id;
        SELECT 'audit', {row('id, request_id, actor, action, created_at')}
            FROM work_audit ORDER BY id;
        SELECT 'summary', {row('report_day, pending_count, approved_count')}
            FROM work_summary ORDER BY report_day;
    """


def _identity_sql(adapter, table):
    # 중복 신청이 소모한 번호는 MAX(id)만으로 알 수 없다. 조회로 번호를 소비하지 않는다.
    if adapter is postgres:
        counter = f'SELECT last_value + CASE WHEN is_called THEN 1 ELSE 0 END FROM {table}_id_seq'
    else:
        counter = ("SELECT auto_increment FROM information_schema.tables "
                   f"WHERE table_schema = database() AND table_name = '{table}'")
    return f"SELECT '{table}', ({counter}), MAX(id) FROM {table};\n"


def _readback(adapter, container, password, database):
    # MySQL 8의 메타데이터 캐시로 이전 AUTO_INCREMENT를 읽지 않는다.
    sql = 'SET SESSION information_schema_stats_expiry = 0;\n' if adapter is mysql else ''
    sql += _business_sql(adapter) + _identity_sql(adapter, 'work_request') + _identity_sql(adapter, 'work_audit')
    return _digests(adapter.query(container, password, database, sql))


def _digests(rows):
    requests = sha256()
    required = {'schema', 'request', 'attachment', 'audit', 'work_request', 'work_audit'}
    for line in rows.splitlines():
        kind, _, value = line.partition('\t')
        if kind in ('work_request', 'work_audit'):
            following, _, maximum = value.partition('\t')
            if not following.isdecimal() or not maximum.isdecimal() or int(following) <= int(maximum):
                raise ValueError('포털 DB의 다음 발급 번호가 유효하지 않습니다.')
        elif kind == 'schema':
            if value != '2' or kind not in required:
                raise ValueError('포털 DB의 스키마 버전이 일치하지 않습니다.')
        elif kind in ('request', 'attachment', 'audit', 'summary') and re.fullmatch('[0-9a-f]{64}', value):
            if kind == 'request':
                requests.update(value.encode())
        else:
            raise ValueError('포털 DB의 업무 지문 형식이 올바르지 않습니다.')
        required.discard(kind)
    if required:
        raise ValueError('포털 DB의 신청·첨부·이력 또는 발급 번호가 누락됐습니다.')
    return _Fingerprints(sha256(rows.encode()).hexdigest(), requests.digest())


def fingerprint(adapter, container, password, database) -> str:
    return _readback(adapter, container, password, database).state


def capture(adapter, container, password) -> bytes:
    data = adapter.snapshot(container, password, 'portal')
    if not data:
        raise ValueError('포털 DB 백업이 비어 있습니다.')
    return data


def _check_restore(switched, restored, original_after):
    if original_after != switched.state:
        raise ValueError('복원 중 이행판 원본 DB가 변경됐습니다.')
    if restored.requests == switched.requests:
        raise ValueError('복원한 신청 내역이 승인 이후의 이행판과 같습니다.')


def recover(adapter, container, password, data: bytes) -> dict:
    switched = _readback(adapter, container, password, 'portal')
    adapter.restore(container, password, 'restored', data)
    restored = _readback(adapter, container, password, 'restored')
    _check_restore(switched, restored, fingerprint(adapter, container, password, 'portal'))
    # 실행기가 복원 지문을 전환 전 기준판에서 별도로 측정한 지문과 비교한다.
    return {'dump_sha256': sha256(data).hexdigest(), 'dump_bytes': len(data),
            'switched_sha256': switched.state, 'restored_sha256': restored.state}
