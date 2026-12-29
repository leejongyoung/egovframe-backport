"""기준판 신청 → 이행판 승인 → 백업에서 기준판 승인·재신청을 HTTP로 대조한다."""

from datetime import date, datetime
from email.header import decode_header, make_header
import hashlib
import json
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, Request

from tools import provenance
from .. import rollback, run as portal

TITLE = '제설 장비 반출 신청'
KEY = 'handoff-01'
CONTENT = '제설 장비 목록\r\n'.encode() + b'\x00\xff\r\n'
FILENAME = 'evidence.txt'
BOOTS = {stage: portal.PHASES[phase] for stage, phase in rollback.STAGES}


def item(number, title, status='PENDING'):
    return {'id': number, 'title': title, 'owner': 'editor', 'status': status}


# V1 신청을 최신순으로 읽은 값이다. 전환·복귀 중 기존 행을 다시 쓰거나 지우면 실패한다.
SEED = [item(5, '폭설 대비 제설함 위치 안내도 갱신'),
        item(4, '작은도서관 겨울방학 운영 시간 변경', 'APPROVED'),
        item(3, '공공시설 대관 안내에 주차 정보 추가'),
        item(2, '주민센터 프로그램 신청서 양식 교체', 'APPROVED'),
        item(1, '민원실 무인 발급기 점검 일정 게시', 'APPROVED')]


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Session:
    def __init__(self, port, password, user, boot):
        self.base = f'http://{rollback.HOST}:{port}/'
        self.client = build_opener(ProxyHandler({}), HTTPCookieProcessor(), rollback.NoRedirect())
        self.request('api/me', 302, redirect='public/login.html')
        self.token = self.csrf()
        self.request('loginProcess', 302, form={'username': user, 'password': password, '_csrf': self.token},
                     redirect='')
        me = self.request('api/me')
        require(me == {'username': user, 'role': user.upper(), 'boot': boot}, '/api/me 계정·권한·Boot 불일치')
        self.boot = me['boot']
        self.token = self.csrf()

    def csrf(self):
        result = self.request('public/csrf')
        token = result.get('token') if isinstance(result, dict) else None
        require(isinstance(token, str) and token, 'CSRF 토큰 누락')
        return token

    def request(self, path, status=200, *, form=None, upload=None, redirect=None):
        headers = {}
        data = None
        if upload is not None:
            headers['Content-Type'] = 'multipart/form-data; boundary=portal-upload'
            data = (f'--portal-upload\r\nContent-Disposition: form-data; name="file"; filename="{FILENAME}"\r\n'
                    'Content-Type: application/octet-stream\r\n\r\n').encode() + upload + b'\r\n--portal-upload--\r\n'
        elif form is not None:
            data = urlencode(form).encode('ascii')
        if data is not None and redirect is None:
            headers['X-CSRF-TOKEN'] = self.token
        try:
            response = self.client.open(Request(self.base + path, data, headers), timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            require(response.status == status, f'/{path}: HTTP {response.status} (기대 {status})')
            if redirect is not None:
                location = response.headers.get('Location')
                require(location and urljoin(self.base, location) == self.base + redirect, f'/{path}: 로그인 경로 오류')
            elif status >= 400:
                return None
            elif upload is not None:
                require(not response.read(), '첨부 생성 응답 오류')
            elif path.endswith('/attachment'):
                headers = response.headers
                name = str(make_header(decode_header(headers.get_filename(''))))
                require(headers.get_content_type() == 'application/octet-stream'
                        and headers.get_content_disposition() == 'attachment' and name == FILENAME, '첨부 형식·파일명 오류')
                content = response.read()
                require(content == CONTENT, '첨부 바이트 불일치')
                return hashlib.sha256(content).hexdigest()
            else:
                return json.load(response, object_pairs_hook=provenance.unique_object)


def applied(row, previous_id):
    number = row.get('id') if isinstance(row, dict) else None
    require(type(number) is int and number > previous_id and row == item(number, TITLE), '신청 번호·내용 불일치')
    return number


def audit_matches(entries, actions):
    require(isinstance(entries, list) and len(entries) == len(actions), '감사 기록 건수 불일치')
    for entry, action in zip(entries, actions):
        actor = 'approver' if action == 'APPROVE' else 'editor'
        stamp = entry.get('createdAt') if isinstance(entry, dict) else None
        require(entry == {'actor': actor, 'action': action, 'createdAt': stamp}
                and isinstance(stamp, str) and 'T' in stamp, '감사 기록 사용자·순서·시각 오류')
        datetime.fromisoformat(stamp)


def check_stage(stage, state, previous):
    require(set(state) == {'boot', 'id', 'entry', 'rows', 'audit', 'attachment_sha256', 'summary'}
            and state['boot'] == BOOTS[stage], f'{stage}: 업무 실행 필드·Boot 오류')
    number = state['id']
    require(type(number) is int and number > SEED[0]['id'], '신청 번호 오류')
    require(state['attachment_sha256'] == hashlib.sha256(CONTENT).hexdigest(), '첨부 해시 불일치')
    pending = [item(number, TITLE), *SEED]
    expected = pending
    if stage == 'before':
        require(not previous and state['entry'] == SEED, '기준판 초기 신청 불일치')
        audit_matches(state['audit'], ('APPLY', 'ATTACH'))
    else:
        require(number == previous['id'] and state['entry'] == pending, f'{stage}: 전환 직전 대기 신청 불일치')
        audit_matches(state['audit'], ('APPLY', 'ATTACH', 'APPROVE'))
        require(state['audit'][:2] == previous['audit'][:2], f'{stage}: 신청·첨부 감사 기록 변경')
        expected = [item(number, TITLE, 'APPROVED'), *SEED]
        if stage == 'restore':
            require(isinstance(state['rows'], list) and state['rows'], '복귀 후 신청 누락')
            applied(state['rows'][0], number)
            expected.insert(0, state['rows'][0])
    require(state['rows'] == expected, f'{stage}: 신청 목록·상태 불일치')
    summary = state['summary']
    if stage == 'switch':
        day = summary.get('day') if isinstance(summary, dict) else None
        require(isinstance(day, str) and date.fromisoformat(day).isoformat() == day
                and summary == {'day': day, 'pending': 2, 'approved': 4}, '이행판 일별 집계 불일치')
    else:
        require(summary is None, '이행판 밖의 수동 집계')


def check(states):
    previous = {}
    for (stage, _), state in zip(rollback.STAGES, states, strict=True):
        check_stage(stage, state, previous)
        previous = state


def exercise(port: int, password: str, stage: str, state: dict) -> dict:
    editor = Session(port, password, 'editor', BOOTS[stage])
    approver = Session(port, password, 'approver', BOOTS[stage])
    entry = editor.request('api/requests')
    require(entry == approver.request('api/requests'), f'{stage}: 역할별 초기 신청 목록 불일치')
    form = {'title': TITLE, 'requestKey': KEY}
    if stage == 'before':
        require(entry == SEED, '초기 업무 데이터 오류')
        approver.request('api/apply', 403, form=form)
        number = applied(editor.request('api/apply', 201, form=form), SEED[0]['id'])
    else:
        number = state['id']
        require(entry == [item(number, TITLE), *SEED], f'{stage}: 대기 중인 원신청 누락')

    attachment = f'api/requests/{number}/attachment'
    audit = f'api/requests/{number}/audit'
    approval = {'id': number}
    editor.request('api/approve', 403, form=approval)
    summary = None
    if stage == 'before':
        editor.request(attachment, 201, upload=CONTENT)
    else:
        # 복구 DB에서는 이행판의 승인이 사라지고 최초 첨부까지의 기록만 남아야 한다.
        require(approver.request(audit) == state['audit'][:2], f'{stage}: 승인 전 감사 기록 불일치')
        approver.request(attachment)
        approved = approver.request('api/approve', form=approval)
        require(approved == item(number, TITLE, 'APPROVED'), '승인 응답 불일치')
        approver.request('api/approve', 409, form=approval)
        if stage == 'switch':
            summary = approver.request('api/summary', form={})
        else:
            # 고유키 충돌로 번호가 먼저 소비되지 않도록 복귀 직후 새 키로 같은 제목을 신청한다.
            new = editor.request('api/apply', 201, form={'title': TITLE, 'requestKey': 'restored-02'})
            new_id = applied(new, number)
            audit_matches(approver.request(f'api/requests/{new_id}/audit'), ('APPLY',))

    editor.request('api/apply', 409, form={'title': '재전송 시 변경한 제목', 'requestKey': KEY})
    editor.request(attachment, 409, upload=b'replacement')
    rows = editor.request('api/requests')
    require(rows == approver.request('api/requests'), f'{stage}: 역할별 최종 신청 목록 불일치')
    if stage == 'restore':
        require(rows and rows[0] == new, '복귀 후 새 신청 응답·조회 불일치')
    result = {'boot': editor.boot, 'id': number, 'entry': entry, 'rows': rows,
              'attachment_sha256': editor.request(attachment), 'audit': editor.request(audit), 'summary': summary}
    check_stage(stage, result, state)
    return result
