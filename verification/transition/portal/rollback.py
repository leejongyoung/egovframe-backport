"""포털 기준판 → 이행판 → 최초 기준판을 새 JVM에서 차례로 기동한다.

JAVA_HOME은 JDK 17, --run은 검증한 로컬 포털 빌드 폴더다. 매번 임시 포트와
새 시험 비밀번호로 로그인한다. 해시는 WAR와 대조한 클래스, 설정 등 리소스,
실행 순서대로 나열한 시험 의존성을 대상으로 한다. 일회성 키·비밀번호는 기록하지
않는다. H2와 세션은 매번 새로 생성하며 운영 데이터 복원이나 배포 승인이 아니다.
"""

import argparse
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlencode, urljoin
from urllib.request import build_opener, HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler

from tools import provenance
from tools.repeat_build import sha256
from verification.maven.run import session
from . import parity, run as portal

STAGES = (('before', 'baseline'), ('switch', 'migrated'), ('restore', 'baseline'))
HOST = '127.0.0.1'


def inputs(target, repository):
    classes = target / 'classes'
    bytecode, config = {}, {}
    for path in classes.rglob('*'):
        if path.is_symlink():
            raise ValueError('포털 실행 입력에 심볼릭 링크가 있습니다.')
        if path.is_file():
            group = bytecode if path.suffix == '.class' else config
            group[path.relative_to(classes).as_posix()] = sha256(path)
    if not bytecode or 'application.properties' not in config:
        raise ValueError('포털 클래스 또는 설정 누락')
    raw = (target / 'classpath.txt').read_text(encoding='utf-8').strip().split(os.pathsep)
    jars = [Path(name).resolve(strict=True) for name in raw]
    if any(not p.is_relative_to(repository) or p.suffix != '.jar' for p in jars):
        raise ValueError('포털 전용 캐시의 클래스 경로가 아닙니다.')
    dependencies = [(p.relative_to(repository).as_posix(), sha256(p)) for p in jars]
    groups = {'bytecode': bytecode, 'config': config, 'dependencies': dependencies}
    hashes = {key: hashlib.sha256(provenance.encode(value)).hexdigest() for key, value in groups.items()}
    return os.pathsep.join(map(str, [classes, *jars])), hashes


class NoRedirect(HTTPRedirectHandler):
    # 로그인 응답의 세션 쿠키는 저장하되 리디렉션 목적지로 요청하지 않는다.
    def http_error_302(self, req, fp, code, msg, headers):
        return fp

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def login(port, password):
    base = f'http://{HOST}:{port}/'
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(), NoRedirect())

    def request(path, *, form=None, redirect=None):
        data = urlencode(form).encode('ascii') if form else None
        with client.open(base + path, data, timeout=10) as response:
            if redirect:
                location = response.headers.get('Location')
                if response.status != 302 or not location or urljoin(base, location) != base + redirect.lstrip('/'):
                    raise ValueError(f'/{path}: 로그인 경로 불일치')
                return
            if response.status != 200:
                raise ValueError(f'/{path}: HTTP {response.status}')
            return json.load(response, object_pairs_hook=provenance.unique_object)

    request('api/me', redirect='/public/login.html')
    csrf = request('public/csrf')
    if not isinstance(csrf, dict) or not isinstance(csrf.get('token'), str) or not csrf['token']:
        raise ValueError('로그인 CSRF 토큰 누락')
    request('loginProcess', form={'username': 'editor', 'password': password, '_csrf': csrf['token']}, redirect='/')
    return request('api/me')


def ready_port(process, log):
    # Tomcat 바인딩 이후 ApplicationRunner가 계정을 넣을 때까지 기다린다.
    deadline = time.monotonic() + 60
    port = None
    pending = b''
    with log.open('rb') as stream:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise ValueError(f'포털 기동 중 JVM 종료: {process.returncode}')
            chunk = stream.read()
            if not chunk:
                time.sleep(0.05)
                continue
            *lines, pending = (pending + chunk).split(b'\n')
            for line in lines:
                if match := re.search(rb'Tomcat started on port (\d+)', line):
                    port = int(match[1])
                if port and b'ACCEPTING_TRAFFIC' in line:
                    return port
    raise ValueError('포털 기동 제한 시간 초과 (Tomcat 포트·계정 준비)')


def activate(root, jdk, work, stage, phase):
    java = jdk / 'bin' / ('java.exe' if os.name == 'nt' else 'java')
    target = root / phase / 'portal/target'
    classpath, hashes = inputs(target, portal.BASE / phase / 'repository')
    command = [java, '-cp', classpath, 'org.egovframe.backport.portal.PortalApplication',
               '--spring.config.location=classpath:/application.properties', f'--server.address={HOST}',
               '--server.port=0', '--logging.level.org.springframework.boot.availability=DEBUG']
    with session(work, stage, jdk) as (env, _):
        env['PORTAL_DEMOPASSWORD'] = secrets.token_urlsafe(24)
        home = Path(env['HOME'])
        log = home / 'startup.log'
        with log.open('xb') as stream, subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.DEVNULL,
                                                       stdout=stream, stderr=subprocess.STDOUT) as process:
            try:
                port = ready_port(process, log)
                me = login(port, env['PORTAL_DEMOPASSWORD'])
                if process.poll() is not None:
                    raise ValueError('포털 응답 확인 중 JVM 종료')
                return {'stage': stage, 'phase': phase, 'pid': process.pid, 'port': port, 'me': me, 'sha256': hashes}
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    raise ValueError(f'{stage}: JVM 종료 제한 시간 초과') from None


def check(rows):
    for row, (stage, phase) in zip(rows, STAGES, strict=True):
        expected = {'username': 'editor', 'role': 'EDITOR', 'boot': portal.PHASES[phase]}
        if (row['stage'], row['phase']) != (stage, phase) or row['me'] != expected:
            raise ValueError(f'{stage}: 포털 단계 또는 /api/me 사용자·권한·Boot 불일치')
    if len({row['pid'] for row in rows}) != len(STAGES):
        raise ValueError('단계별 JVM 프로세스 식별자가 중복됩니다.')
    before, switched, restored = (row['sha256'] for row in rows)
    if before['dependencies'] == switched['dependencies']:
        raise ValueError('이행판 의존성 미전환')
    if before != restored:
        raise ValueError('최초 기준판과 복귀한 클래스·설정·의존성 불일치')


def replay(root, work):
    root = root.resolve(strict=True)
    evidence = parity.compare(root)
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    rows = [activate(root, jdk, work, *STAGES[0])]
    try:
        rows.append(activate(root, jdk, work, *STAGES[1]))
    finally:
        rows.append(activate(root, jdk, work, *STAGES[2]))
    check(rows)
    return {'revision': evidence['revision'], 'run': root.name, 'runs': rows, 'release': 'HOLD',
            'war_sha256': {r['phase']: r['war_sha256'] for r in evidence['runs']},
            'version_restored': True, 'database_restore': 'NOT_TESTED'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path, help='두 판을 빌드한 포털 실행 폴더')
    parser.add_argument('--output', required=True, type=Path, help='새 JSON 파일 (기존 파일 덮어쓰기 금지)')
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise ValueError('새 출력 파일을 지정하세요.')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output.parent) as folder:
            result = replay(args.run, Path(folder))
        with args.output.open('xb') as stream:
            stream.write(provenance.encode(result))
    except (OSError, HTTPException, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(' → '.join(row['me']['boot'] for row in result['runs']) + ' · 버전 복귀 확인 · DB 복원 미시험 · HOLD')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
