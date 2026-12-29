"""기동한 Tomcat 9의 4.3.2 파생 게시판에서 JSP 전달·세션별 언어·마지막 쪽을 검증한다."""

import argparse
import re
from contextlib import closing
from http.client import HTTPConnection, HTTPException

from . import web_container
from .web_response import check_response, session_cookie

LAST_PAGE = '/sample/?pageIndex=12'
MESSAGES = {'ko': ('기본 게시판 목록', '카테고리명'), 'en': ('Default BBS List', 'Category Name')}
# sampledb.sql의 114건을 ID 내림차순으로 한 쪽에 10건씩 조회한다.
LAST_IDS = ['SAMPLE-00004', 'SAMPLE-00003', 'SAMPLE-00002', 'SAMPLE-00001']


def check_list(page, language):
    title, name = MESSAGES[language]
    if f'<title>{title}</title>' not in page or f'>{name}</th>' not in page:
        raise ValueError(f'목록 제목 또는 카테고리명 열의 언어 불일치: {language}')
    ids = re.findall(r'<td [^>]*><a [^>]*>([^<]*)</a></td>', page)
    if '<strong>12</strong>' not in page or page.count('<tr>') != len(LAST_IDS) + 1 or ids != LAST_IDS:
        raise ValueError('목록 마지막 쪽 번호 또는 네 행의 ID·순서 불일치')


def request(path, server_id, language, cookie=None):
    headers = {'Accept-Language': 'ko', 'Connection': 'close'}
    if cookie:
        headers['Cookie'] = cookie
    with closing(HTTPConnection(*web_container.ADDRESS, timeout=10)) as client:
        client.request('GET', path, headers=headers)
        with client.getresponse() as response:
            page = check_response(response, server_id).decode('utf-8')
            check_list(page, language)
            return response.headers


def probe(server_id):
    # 언어 지정은 첫 요청뿐이다. 같은 시작 주소를 세션 쿠키 유무만 바꿔 비교한다.
    headers = request('/sample/egovSampleList.do?language=en&pageIndex=12', server_id, 'en')
    request(LAST_PAGE, server_id, 'en', session_cookie(headers))
    request(LAST_PAGE, server_id, 'ko')
    print('Tomcat 9: JSP 목록 12쪽 4행, 세션 언어 유지(en)·새 세션 분리(ko) 통과')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        # web_container 단독 실행은 Connector의 Server 헤더를 설정하지 않는다.
        probe(None)
    except (OSError, ValueError, HTTPException) as exc:
        parser.exit(1, f'Tomcat 9 게시판 검증 실패: {exc}\n')


if __name__ == '__main__':
    main()
