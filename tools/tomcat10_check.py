"""기동한 Tomcat 10.1의 5.1.0 개발본에서 목록·정적 파일·세션별 ID 검색을 검증한다."""

import argparse
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from xml.etree import ElementTree as ET

from . import web_container
from .web_response import check_response, read_body, session_cookie

# 웹 예제 6e2493d4의 src/main/webapp 원문. 응답의 URL을 따라가지 않는다.
ASSETS = {
    '/sample/css/egovframe.css': ('href', ('text/css',),
                                  '9e41342952d242be2f43d8d20bdfe41b416f7dcd0afca790e3b41bb2ae02b4c7'),
    '/sample/js/egovframework/common.js': ('src', ('text/javascript', 'application/javascript'),
                                          'c8961604ea80a98a9c01ee284f3e2f58c0f851887c518a056025f44551b20d30'),
}
SEARCH = 'searchCondition=0&searchKeyword=SAMPLE-00001'
FIRST_PAGE = tuple((str(n), f'SAMPLE-{n:05d}', 'Runtime Environment', 'Integration Layer', 'Yes', 'eGov')
                   for n in range(114, 104, -1))


def check_list(page, *, search=False, korean=False):
    count = 1 if search else 114
    title = '기본 게시판 목록' if korean else 'Default BBS List'
    total = f'검색 결과 <strong>{count}</strong>건' if korean else f'Search results: <strong>{count}</strong>'
    if f'<title>{title}</title>' not in page or total not in page or 'id="listForm"' not in page:
        raise ValueError('목록 언어·검색 결과 수 또는 검색 폼 불일치')
    # 고정 JSP의 PC 표 본문만 XML 형태다. 모바일 카드에 같은 ID가 있어도 표를 대신할 수 없다.
    start = page.find('<tbody>')
    end = page.find('</tbody>')
    if start < 0 or end < start or page.count('<tbody>') != 1:
        raise ValueError('게시판 목록 표 누락 또는 중복')
    try:
        table = ET.fromstring(page[start:end + len('</tbody>')])
    except ET.ParseError as exc:
        raise ValueError('게시판 목록 표 형식 오류') from exc
    expected = FIRST_PAGE
    if search:
        expected = (('1', 'SAMPLE-00001', 'Runtime Environment', 'Foundation Layer', '예' if korean else 'Yes', 'eGov'),)
    rows = table.findall('tr')
    if len(rows) != len(expected):
        raise ValueError('게시판 목록 행 수 불일치')
    for index, (row, values) in enumerate(zip(rows, expected), 1):
        cells = tuple(''.join(cell.itertext()).strip() for cell in row.findall('td'))
        if cells != values:
            raise ValueError(f'게시판 목록 {index}행의 값 또는 순서 불일치')


def check_assets(client, server_id, page):
    for path, (attribute, types, digest) in ASSETS.items():
        if f'{attribute}="{path}"' not in page:
            raise ValueError(f'목록 JSP의 정적 파일 참조 누락: {path}')
        client.request('GET', path)
        with client.getresponse() as response:
            body = read_body(response, server_id)
            if response.headers.get_content_type() not in types or sha256(body).hexdigest() != digest:
                raise ValueError(f'정적 파일 형식 또는 원문 SHA-256 불일치: {path}')


def probe(server_id):
    with closing(HTTPConnection(*web_container.ADDRESS, timeout=10)) as client:
        client.request('GET', '/sample/?language=en', headers={'Accept-Language': 'ko'})
        with client.getresponse() as response:
            page = check_response(response, server_id).decode('utf-8')
            check_list(page)
            cookie = session_cookie(response.headers)
        check_assets(client, server_id, page)
        # 같은 검색과 한국어 요청 헤더에서 세션 쿠키만 바꿔 Spring의 언어 선택을 대조한다.
        for session in (cookie, None):
            headers = {'Accept-Language': 'ko', 'Content-Type': 'application/x-www-form-urlencoded'}
            if session:
                headers['Cookie'] = session
            client.request('POST', '/sample/egovSampleList.do', SEARCH, headers)
            with client.getresponse() as response:
                result = check_response(response, server_id).decode('utf-8')
                check_list(result, search=True, korean=session is None)
    print('Tomcat 10.1: JSP 첫 목록 10행, CSS·JS 원문, ID 검색 1건과 세션 언어 유지(en)·분리(ko) 통과')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        probe(None)
    except (OSError, ValueError, HTTPException) as exc:
        parser.exit(1, f'Tomcat 10.1 게시판 검증 실패: {exc}\n')


if __name__ == '__main__':
    main()
