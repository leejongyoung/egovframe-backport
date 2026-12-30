"""기준판·이행판의 업무 HTTP 응답을 한 형태로 정리해 커밋 보존량을 비교한다."""

from collections import Counter

from . import flow
from .flow import require

FIELDS = ('id', 'title', 'owner', 'status')


def _rows(body):
    require(isinstance(body, list), '신청 목록 응답 형식 오류')
    rows = []
    for row in body:
        require(isinstance(row, dict), '신청 응답 항목 형식 오류')
        values = {}
        for field in FIELDS:
            value = row.get(field)
            require((type(value) is int if field == 'id' else isinstance(value, str)) and value is not None,
                    f'신청 응답 {field} 오류')
            values[field] = value
        rows.append(values)
    return rows


def _ledger(result):
    require(isinstance(result, dict) and set(result) >= {'rows'}, '승인 원장 응답 형식 오류')
    return Counter(tuple(row[field] for field in FIELDS) for row in _rows(result['rows']))


def compare(committed, recovered, before):
    """원장(승인 직후)과 복귀본의 신청 차이를 손실·중복·변경으로 돌려준다."""
    require(isinstance(committed, dict) and isinstance(recovered, dict) and isinstance(before, dict),
            '원장·복귀본 근거 누락')
    flow.check_stage('before', before, {})
    approved = _ledger(committed)
    original = Counter((row['id'], row['title'], row['owner'], row['status']) for row in before['rows'])
    restored = _ledger(recovered)
    return {'lost': sum(max(0, count) for count in (approved - restored).values()),
            'duplicates': sum(max(0, count) for count in (restored - approved).values()),
            'changed': sum(max(0, count) for count in (original - restored).values())}
