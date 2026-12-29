"""복원한 기준판에서 원신청 보존과 승인·재신청의 단일 반영을 확인한다."""

from datetime import date

from . import flow
from .flow import require


def _entry(result, before):
    require(isinstance(before, dict), '기준판 업무 기록 누락')
    flow.check_stage('before', before, {})
    require(result['boot'] == flow.BOOTS['restore'] and result['entry'] == before['rows'],
            '복원 직후 기준판·신청 목록 불일치')
    require(result['entry_audit'] == before['audit'], '복원 직후 원신청 감사 기록 변경')
    require(result['entry_attachment_sha256'] == before['attachment_sha256'], '복원 직후 원첨부 변경')


def check(result, before):
    require(isinstance(result, dict) and set(result) == {
        'boot', 'entry', 'entry_audit', 'entry_attachment_sha256', 'conflicts', 'approved', 'reapplied',
        'rows', 'audit', 'attachment_sha256', 'new_audit', 'new_attachment_sha256', 'summary',
    }, '재개 업무 기록 필드 오류')
    _entry(result, before)
    require(result['conflicts'] == ['requestKey', 'attachment', 'approval'], '중복 거부 기록 불일치')
    approved = result['approved']
    number = before['id']
    require(approved == flow.item(number, flow.TITLE, 'APPROVED') and type(approved['id']) is int,
            '원신청 승인 응답 불일치')
    # 충돌한 INSERT도 번호를 소비할 수 있다. 연속 번호가 아니라 실제 HTTP 응답을 대조한다.
    new = result['reapplied']
    flow.applied(new, number)
    rows = result['rows']
    require(rows == [new, approved, *flow.SEED] and all(type(row['id']) is int for row in rows),
            '승인·재신청 응답과 최종 신청 목록 불일치')
    flow.audit_matches(result['audit'], ('APPLY', 'ATTACH', 'APPROVE'))
    require(result['audit'][:2] == before['audit'], '승인 후 원신청 감사 기록 변경')
    flow.audit_matches(result['new_audit'], ('APPLY', 'ATTACH'))
    require(result['attachment_sha256'] == result['new_attachment_sha256'] == before['attachment_sha256'],
            '재개 후 원신청·재신청 첨부 불일치')
    summary = result['summary']
    day = summary.get('day') if isinstance(summary, dict) else None
    require(isinstance(day, str) and date.fromisoformat(day).isoformat() == day
            and summary == {'day': day, 'pending': 3, 'approved': 4}
            and type(summary['pending']) is int and type(summary['approved']) is int, '재개 후 일별 집계 불일치')


def exercise(port: int, password: str, before: dict) -> dict:
    editor = flow.Session(port, password, 'editor', flow.BOOTS['restore'])
    approver = flow.Session(port, password, 'approver', flow.BOOTS['restore'])

    def requests():
        rows = editor.request('api/requests')
        require(rows == approver.request('api/requests'), '재개 후 역할별 신청 목록 불일치')
        return rows

    number = before['id']
    original = f'api/requests/{number}'
    result = {'boot': editor.boot, 'entry': requests(), 'entry_audit': approver.request(original + '/audit'),
              'entry_attachment_sha256': approver.request(original + '/attachment'), 'conflicts': []}
    _entry(result, before)
    editor.request('api/apply', 409, form={'title': '재전송 시 변경한 제목', 'requestKey': flow.KEY})
    result['conflicts'].append('requestKey')
    editor.request(original + '/attachment', 409, upload=b'replacement')
    result['conflicts'].append('attachment')
    require(requests() == before['rows'] and editor.request(original + '/audit') == before['audit'],
            '중복 거부 후 원신청·감사 기록 변경')

    approval = {'id': number}
    result['approved'] = approver.request('api/approve', form=approval)
    approver.request('api/approve', 409, form=approval)
    result['conflicts'].append('approval')
    new = editor.request('api/apply', 201, form={'title': flow.TITLE, 'requestKey': 'restored-02'})
    reapplied = f'api/requests/{flow.applied(new, number)}'
    editor.request(reapplied + '/attachment', 201, upload=flow.CONTENT)
    result.update(reapplied=new, summary=approver.request('api/summary', form={}), rows=requests(),
                  audit=editor.request(original + '/audit'), attachment_sha256=editor.request(original + '/attachment'),
                  new_audit=approver.request(reapplied + '/audit'),
                  new_attachment_sha256=approver.request(reapplied + '/attachment'))
    check(result, before)
    return result
