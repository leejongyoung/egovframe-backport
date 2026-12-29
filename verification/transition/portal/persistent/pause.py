"""이행판의 쓰기 중단 중 두 역할의 실제 조회와 업무별 거부 응답을 대조한다."""

from io import BytesIO
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from tools import provenance
from . import flow
from .flow import require

USERS = ('editor', 'approver')
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
SHEET = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def _cells(content):
    # POI가 내보내는 공유 문자열을 읽는다. ZIP 생성 시각이 아닌 실제 셀을 비교한다.
    try:
        with ZipFile(BytesIO(content)) as book:
            strings = ElementTree.fromstring(book.read('xl/sharedStrings.xml'))
            values = [s.findtext(SHEET + 't') for s in strings.findall(SHEET + 'si')]
            sheet = ElementTree.fromstring(book.read('xl/worksheets/sheet1.xml'))
            rows = []
            for number, row in enumerate(sheet.find(SHEET + 'sheetData'), 1):
                require(row.get('r') == str(number) and len(row) == 3, 'Excel 행·열 오류')
                cells = []
                for col, cell in zip('ABC', row):
                    require(cell.get('r') == f'{col}{number}' and cell.get('t') == 's'
                            and cell.find(SHEET + 'f') is None, 'Excel 셀 위치·형식 오류')
                    index = int(cell.findtext(SHEET + 'v'))
                    require(0 <= index < len(values), 'Excel 문자열 번호 오류')
                    cells.append(values[index])
                rows.append(cells)
            return rows
    except (BadZipFile, KeyError, TypeError, ElementTree.ParseError) as exc:
        raise ValueError('Excel 내려받기 오류') from exc


def _read(user, session, number):
    path = f'api/requests/{number}'
    with session.client.open(session.base + 'api/requests.xlsx', timeout=10) as response:
        headers = response.headers
        require(response.status == 200 and headers.get_content_type() == XLSX
                and headers.get_content_disposition() == 'attachment'
                and headers.get_filename() == 'requests.xlsx', 'Excel 응답 형식 오류')
        content = response.read()
    return {'me': session.request('api/me'), 'availability': session.request('api/availability'),
            'users': session.request('api/users', 403 if user == 'editor' else 200),
            'rows': session.request('api/requests'), 'audit': session.request(path + '/audit'),
            'attachment_sha256': session.request(path + '/attachment'), 'xlsx': _cells(content)}, content


def _writes(number):
    # 새 신청·빈 첨부 자리도 시도해 기존 키나 첨부의 중복 거부와 구별한다.
    return {
        'apply': ('editor', 'api/apply', {'title': flow.TITLE, 'requestKey': 'paused-02'}),
        'retry': ('editor', 'api/apply', {'title': flow.TITLE, 'requestKey': flow.KEY}),
        'approve': ('approver', 'api/approve', {'id': number}),
        'attach': ('editor', f"api/requests/{flow.SEED[0]['id']}/attachment", flow.FILENAME),
        'replace': ('editor', f'api/requests/{number}/attachment', flow.FILENAME),
        'import': ('editor', 'api/requests.xlsx', 'requests.xlsx'),
        'summary': ('approver', 'api/summary', {}),
    }


def _post(session, path, payload, workbook):
    # Session.request는 오류 본문을 버린다. 같은 인증 쿠키와 CSRF로 503 본문까지 확인한다.
    headers = {'X-CSRF-TOKEN': session.token}
    if isinstance(payload, dict):
        data = urlencode(payload).encode('ascii')
    else:
        headers['Content-Type'] = 'multipart/form-data; boundary=portal-upload'
        mime, content = (XLSX, workbook) if payload == 'requests.xlsx' else ('application/octet-stream', b'replacement')
        data = (f'--portal-upload\r\nContent-Disposition: form-data; name="file"; filename="{payload}"\r\n'
                f'Content-Type: {mime}\r\n\r\n').encode() + content + b'\r\n--portal-upload--\r\n'
    try:
        response = session.client.open(Request(session.base + path, data, headers), timeout=10)
    except HTTPError as error:
        response = error
    with response:
        require(response.status == 503 and response.headers.get_content_type() == 'application/json',
                f'/{path}: 쓰기 중단 응답 오류 (HTTP {response.status})')
        body = json.load(response, object_pairs_hook=provenance.unique_object)
        require(body == {'paused': True} and body['paused'] is True, f'/{path}: 쓰기 중단 표시 오류')
        return {'status': response.status, 'body': body}


def _check_reads(observed, before):
    cells = [['제목', '신청자', '상태'], *[[r['title'], r['owner'], r['status']] for r in before['rows']]]
    require(isinstance(observed, dict) and set(observed) == set(USERS), '전환 중 조회 역할 누락')
    for user in USERS:
        record = observed[user]
        expected = {'me': {'username': user, 'role': user.upper(), 'boot': flow.BOOTS['switch']},
                    'users': None if user == 'editor' else [
                        {'username': name, 'role': name.upper()} for name in sorted(USERS)],
                    'availability': {'paused': True}, 'rows': before['rows'], 'audit': before['audit'],
                    'attachment_sha256': before['attachment_sha256'], 'xlsx': cells}
        require(record == expected and record['availability']['paused'] is True
                and all(type(row['id']) is int for row in record['rows']), f'{user}: 전환 중 조회 불일치')


def check(result: dict, before: dict):
    require(isinstance(before, dict), '기준판 기록 누락')
    flow.check_stage('before', before, {})
    require(isinstance(result, dict) and set(result) == {'entry', 'denied', 'exit'}, '전환 중 기록 오류')
    _check_reads(result['entry'], before)
    _check_reads(result['exit'], before)
    denied = result['denied']
    require(isinstance(denied, dict) and set(denied) == set(_writes(before['id'])), '쓰기 거부 항목 불일치')
    for operation, response in denied.items():
        require(response == {'status': 503, 'body': {'paused': True}} and type(response['status']) is int
                and response['body']['paused'] is True, f'{operation}: 쓰기 거부 증거 불일치')


def exercise(port: int, password: str, before: dict) -> dict:
    flow.check_stage('before', before, {})
    sessions = {user: flow.Session(port, password, user, flow.BOOTS['switch']) for user in USERS}
    number = before['id']
    entry = {}
    entry['editor'], workbook = _read('editor', sessions['editor'], number)
    entry['approver'] = _read('approver', sessions['approver'], number)[0]
    _check_reads(entry, before)
    denied = {operation: _post(sessions[user], path, payload, workbook)
              for operation, (user, path, payload) in _writes(number).items()}
    result = {'entry': entry, 'denied': denied,
              'exit': {user: _read(user, session, number)[0] for user, session in sessions.items()}}
    check(result, before)
    return result
