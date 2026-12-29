"""이미 대조한 통합 실행의 포털을 로컬 합성 계정으로 연다."""

import argparse
from getpass import getpass
import os
from pathlib import Path
import subprocess
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from verification.maven.run import session
from . import run


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--phase', choices=run.PHASES, default='migrated')
    parser.add_argument('--port', default=8080, type=int)
    parser.add_argument('--paused', action='store_true', help='신청·승인·첨부·집계 중지 화면을 H2에서 확인')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('1024~65535 범위의 포트가 필요합니다.')
    try:
        work = args.run.resolve(strict=True)
        evidence = run.verify(work)
        if not all(row['passed'] for row in evidence['runs']):
            raise ValueError('포털 시험을 통과한 두 사본이 필요합니다.')
        jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
        target = work / args.phase / 'portal/target'
        raw = (target / 'classpath.txt').read_text(encoding='utf-8').strip().split(os.pathsep)
        repository = run.BASE / args.phase / 'repository'
        jars = [Path(entry).resolve(strict=True) for entry in raw]
        if any(p.suffix != '.jar' or not p.is_relative_to(repository) for p in jars):
            raise ValueError('포털 전용 캐시의 클래스 경로가 아닙니다.')
        password = os.environ.get('PORTAL_DEMOPASSWORD')
        if not password and sys.stdin.isatty():
            password = getpass('이 실행에만 쓸 합성 계정 비밀번호: ')
        if not password or not password.strip():
            raise ValueError('시험 비밀번호를 입력하거나 PORTAL_DEMOPASSWORD로 지정하세요.')
        java = jdk / 'bin' / ('java.exe' if os.name == 'nt' else 'java')
        classpath = os.pathsep.join([str(target / 'classes'), *map(str, jars)])
        cmd = [str(java), '-cp', classpath, 'org.egovframe.backport.portal.PortalApplication',
               '--spring.config.location=classpath:/application.properties', '--server.address=127.0.0.1',
               # 쿠키의 범위는 포트를 구분하지 않는다. 두 판을 한 브라우저에서 열어도 세션을 분리한다.
               f'--server.servlet.session.cookie.name=MOA{args.port}', f'--server.port={args.port}']
        print(f'http://127.0.0.1:{args.port}/ · {args.phase} · editor / approver · 종료 Ctrl+C', flush=True)
        with session(run.BASE, args.phase, jdk) as (env, _):
            env['PORTAL_DEMOPASSWORD'] = password
            env['PORTAL_PAUSED'] = 'true' if args.paused else 'false'
            return subprocess.run(cmd, cwd=target, env=env, stdin=subprocess.DEVNULL).returncode
    except KeyboardInterrupt:
        return 130
    except (OSError, KeyError, ValueError, ParseError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
