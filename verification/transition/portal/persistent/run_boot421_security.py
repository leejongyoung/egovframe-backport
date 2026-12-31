"""포털 전환 후 세션·쿠키·인증 보안 검증 — 파생 BUILD 입력으로 관찰한다.

하네스는 전환의 업무 데이터 보존만 대조한다. 이 파생 스크립트는 전환 전후로
인증 경계(HTTP 상태)와 세션 쿠키의 속성을 관찰해 다음을 남긴다. 임시 컨테이너 DB와
외부 Tomcat을 사용하며, 관찰한 값만 근거 JSON에 남긴다(통과·실패를 단정하지 않는다).

관찰 항목:
- 로그인 전 세션 ID와 로그인 후 세션 ID가 같은지(세션 고정).
- 세션 쿠키의 속성(HttpOnly·Secure·SameSite·경로).
- 미인증 접근의 상태 코드, CSRF 없는 로그인의 상태 코드, 잘못된 비밀번호의 상태 코드.
- 역할 거부: editor가 승인 API를 호출했을 때의 상태 코드.
- 전환 전(기준판)과 전환 후(이행판)의 같은 관찰을 대조한다.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'verification'))

import importlib

starters_run = importlib.import_module('verification.transition.starters.run')
portal_run = importlib.import_module('verification.transition.portal.run')
from tools import upgrade_compatibility as upgrade

# 파생 스타터 하네스와 동일한 4.2.1 체인 SHA-256 주입
EXTENDED_SHA = {
    ('spring-boot-dependencies', '4.2.1'): '51074f504e637e0d27d455581f6c92b17f6cd72f8539e8a1b79c0ff7baad6b2a',
    ('spring-boot-autoconfigure', '4.2.1'): '7d4ee86a4419b322bf9a54fc68543f02302c5c7a247c8b2cbd7778e084e5ffcb',
    ('spring-boot-jdbc', '4.2.1'): '0976b7dbe40b8173caa6700a79b7bb6d9886a5a4ef166179c50b590d0fd7dfc3',
    ('spring-framework-bom', '7.1.1'): '51b693ab58a2bf90775c9829c8842edf7ac34dc76b465ae5fb16e133ab8cf42e',
    ('spring-core', '7.1.1'): 'a3509bf54dddca757288445a9866f60eead836685884344bc3be8419a3764b62',
    ('spring-security-bom', '7.2.1'): '8b1e76f7ed817014078cf0e84b735c223cbb78ceb7366a37b5408695988f7181',
    ('spring-security-core', '7.2.1'): '720f15562b95ca381cb338a2101ac0a068f4dce5af9b0e32d1e7345ab2b0557a',
    ('spring-security-web', '7.2.1'): 'fc5e327a70b0dbe7226342f4796b29865191b5fdc8322129a34f55ab82d173ee',
    ('spring-security-access', '7.2.1'): '968e69621b0e58600f8e5397b9007b33ecea326b07f7061af81e7d0e206b11b1',
    ('spring-integration-bom', '7.2.1'): 'dc7a9c1420759a2822cdc9db0c900e9fbb64571e84fb1c9546e5a92e649d5223',
    ('spring-integration-core', '7.2.1'): 'd68565d3f9780bfcbba1b8c270176692a80067d2c2bdeacc5f9aca2b6d855a94',
}
upgrade.SHA256.update(EXTENDED_SHA)
upgrade.TARGETS = ('4.1.3', '4.1.4', '4.2.1')
starters_run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.1.4', 'migrated': '4.2.1'}
portal_run.PHASES = {'baseline': '3.5.16', 'migrated': '4.2.1'}

# 파생 스타터 하네스와 동일한 리더 감싸기: 파생 저장소를 캐시 검색 경로에 추가
orig_reader = upgrade.reader
def reader_with_extra(repositories, online):
    extra = REPO / 'build' / 'phase12' / 'starters' / 'boot421-repo'
    return orig_reader(list(repositories) + [extra], online)
upgrade.reader = reader_with_extra

from verification.transition.portal.persistent import engine, flow as persistent_flow
from verification.transition.portal.persistent import war as persistent_war
from verification.transition.portal.persistent.run import ENGINES
from verification.transition.portal import rollback
from tools import provenance
from tools.repeat_build import sha256

import argparse
import json
import secrets
from http.cookiejar import CookieJar
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

# 파생 기동 도구: 4.2.1 매핑을 추가한 WarServer421을 기동 도구로 사용한다
persistent_war.SOURCE = persistent_war.SOURCE.parent / 'WarServer421' / 'WarServer.java'

# flow.BOOTS는 모듈 스코프에서 portal.PHASES를 복사한다 — 파생 PHASES로 재바인딩한다.
persistent_flow.BOOTS = {stage: portal_run.PHASES[phase] for stage, phase in rollback.STAGES}


def client():
    """쿠키 저장소를 직접 보관한다. OpenerDirector에는 저장소가 없다."""
    jar = CookieJar()
    return jar, build_opener(ProxyHandler({}), HTTPCookieProcessor(jar), rollback.NoRedirect())


def observe(port, password, boot):
    """전환 전후 같은 관찰을 한다. 상태 코드와 쿠키 속성만 기록한다."""
    base = f'http://{rollback.HOST}:{port}/'
    observed = {}

    # 미인증 접근: 로그인하지 않은 클라이언트가 업무 API를 부른다.
    _, anonymous = client()
    try:
        response = anonymous.open(Request(base + 'api/requests'), timeout=10)
        observed['미인증_업무API'] = {'상태': response.status}
    except HTTPError as exc:
        observed['미인증_업무API'] = {'상태': exc.code, '위치': exc.headers.get('Location')}

    # 미인증 CSRF 조회: 토큰을 주는지, 거부하는지 본다.
    observed['미인증_CSRF_조회'] = _csrf(anonymous, base)

    # 로그인: 세션 ID가 바뀌는지, 쿠키 속성은 어떤지 본다.
    jar, login = client()
    token = _token(login, base)
    pre = _session_cookie(jar)
    data = urlencode({'username': 'editor', 'password': password, '_csrf': token}).encode('ascii')
    try:
        response = login.open(Request(base + 'loginProcess', data, {'X-CSRF-TOKEN': token}), timeout=10)
        observed['로그인'] = {'상태': response.status}
    except HTTPError as exc:
        observed['로그인'] = {'상태': exc.code, '위치': exc.headers.get('Location')}
    observed['로그인_전_세션ID'] = pre
    observed['로그인_후_세션ID'] = _session_cookie(jar)
    observed['세션_고정'] = (observed['로그인_전_세션ID'] is not None
                             and observed['로그인_전_세션ID'] == observed['로그인_후_세션ID'])
    observed['쿠키'] = _cookie_attributes(jar)
    observed['인증_업무API'] = {'상태': login.open(Request(base + 'api/requests'), timeout=10).status}
    observed['인증_업무API']['본문'] = _body(login, base + 'api/me')
    # 잘못된 비밀번호: 기존 세션이 유지되는지(세션 고정·세션 만료 여부) 본다.
    _, wrong = client()
    wrong_token = _token(wrong, base)
    wrong_data = urlencode({'username': 'editor', 'password': '아니는-비밀번호',
                            '_csrf': wrong_token}).encode('ascii')
    try:
        response = wrong.open(Request(base + 'loginProcess', wrong_data,
                                      {'X-CSRF-TOKEN': wrong_token}), timeout=10)
        observed['잘못된_비밀번호'] = {'상태': response.status}
    except HTTPError as exc:
        observed['잘못된_비밀번호'] = {'상태': exc.code, '위치': exc.headers.get('Location')}

    # CSRF 없는 로그인: 거부되는지 본다.
    _, without_csrf = client()
    wrong_data = urlencode({'username': 'editor', 'password': password}).encode('ascii')
    try:
        response = without_csrf.open(Request(base + 'loginProcess', wrong_data), timeout=10)
        observed['CSRF_없는_로그인'] = {'상태': response.status}
    except HTTPError as exc:
        observed['CSRF_없는_로그인'] = {'상태': exc.code, '위치': exc.headers.get('Location')}

    # 역할 거부: editor가 승인 API를 부른다.
    observed['역할_거부'] = _status(login, base + 'api/approve', {'id': 1})
    return observed


def _csrf(client, base):
    """CSRF 토큰 응답을 관찰한다. 거부되면 상태 코드만 남긴다."""
    try:
        with client.open(Request(base + 'public/csrf'), timeout=10) as response:
            return {'상태': response.status, '본문': json.load(response)}
    except HTTPError as exc:
        return {'상태': exc.code, '위치': exc.headers.get('Location')}


def _token(client, base):
    """로그인에 쓸 CSRF 토큰을 돌려받는다."""
    return json.load(client.open(Request(base + 'public/csrf'), timeout=10))['token']


def _status(client, url, form):
    token = _token(client, url.rsplit('/api/', 1)[0] + '/')
    data = urlencode({**form, '_csrf': token}).encode('ascii')
    try:
        response = client.open(Request(url, data, {'X-CSRF-TOKEN': token}), timeout=10)
        return {'상태': response.status}
    except HTTPError as exc:
        return {'상태': exc.code, '위치': exc.headers.get('Location')}


def _body(client, url):
    """인증된 계정 정보를 돌려준다. 거부되면 상태 코드를 남긴다."""
    try:
        with client.open(Request(url), timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        return {'상태': exc.code}


def _session_cookie(jar):
    for cookie in jar:
        if cookie.name == 'JSESSIONID':
            return cookie.value
    return None


def _cookie_attributes(jar):
    return [{'이름': cookie.name, 'HttpOnly': bool(cookie.has_nonstandard_attr('HttpOnly')),
             'Secure': cookie.secure, 'SameSite': cookie.get_nonstandard_attr('SameSite'),
             '경로': cookie.path, '만료': cookie.expires}
            for cookie in jar]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--jdk', type=int, default=21, choices=(21, 25))
    parser.add_argument('--engine', default='postgres', choices=ENGINES)
    args = parser.parse_args()
    run_path = args.run.resolve(strict=True)
    # 파생 BUILD는 포털 시험 저장소를 파생 BASE에 둔다.
    if run_path.parent.name.startswith('phase13-portal-421-'):
        portal_run.BASE = run_path.parent
    jdk = Path('/Users/leejongyoung/.local/share/mise/installs/java') / {
        21: 'temurin-21.0.13.1+2.0.LTS', 25: 'temurin-25.0.5.1+2.0.LTS'}[args.jdk]
    adapter = ENGINES[args.engine]
    results = {'jdk': args.jdk, 'engine': args.engine}
    with TemporaryDirectory(dir=args.output.parent) as work_dir:
        work = Path(work_dir)
        hashes = {'baseline': sha256(run_path / 'baseline/portal/target/portal-1.war'),
                  'migrated': sha256(run_path / 'migrated/portal/target/portal-1.war')}
        prepared = persistent_war.prepare(run_path, work, jdk, hashes)
        with engine.isolated(adapter) as (container, port, password, image):
            url = adapter.jdbc(port, 'portal')
            demo = secrets.token_hex(24)
            # 두 판 모두 데모 계정을 만든다(PORTAL_DEMOPASSWORD). 로그인 비밀번호는 데모 비밀번호다.
            with persistent_war.deploy(prepared['baseline'], work / 'baseline', jdk, url, password, demo) as blue:
                results['전환_전'] = observe(blue, demo, persistent_flow.BOOTS['before'])
                with persistent_war.deploy(prepared['migrated'], work / 'switch', jdk, url, password, demo) as green:
                    results['전환_후'] = observe(green, demo, persistent_flow.BOOTS['switch'])
    output = args.output.absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('wb') as stream:
        stream.write(provenance.encode(results))
    before = results['전환_전']
    after = results['전환_후']
    print(f"전환 전 세션 고정 {before['세션_고정']} · 쿠키 {len(before['쿠키'])}개 · "
          f"전환 후 세션 고정 {after['세션_고정']} · 쿠키 {len(after['쿠키'])}개")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
