"""임시 Tomcat의 HTTP 응답과 본문 크기를 확인한다."""

from http.cookies import CookieError, SimpleCookie

LIMIT = 256 * 1024


def read_body(response, server_id):
    if response.status != 200 or (server_id is not None and response.getheader('Server') != server_id):
        raise ValueError(f'이번 Tomcat의 정상 응답이 아닙니다 (HTTP {response.status}).')
    body = response.read(LIMIT + 1)
    if len(body) > LIMIT or response.length:
        raise ValueError('응답 본문 256 KiB 초과 또는 전송 중단')
    return body


def check_response(response, server_id):
    if response.headers.get_content_type() != 'text/html' or response.headers.get_content_charset() != 'utf-8':
        raise ValueError('UTF-8 HTML 응답이 아닙니다.')
    return read_body(response, server_id)


def session_cookie(headers):
    cookies = SimpleCookie()
    try:
        for value in headers.get_all('Set-Cookie', ()):
            cookies.load(value)
    except CookieError:
        raise ValueError('Tomcat 세션 쿠키 형식 오류') from None
    session = cookies.get('JSESSIONID')
    if not session or not session.value or session['path'] != '/sample':
        raise ValueError('/sample의 JSESSIONID 쿠키 누락 또는 경로 불일치')
    return session.OutputString(attrs=[])
