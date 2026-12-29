"""공식 Tomcat과 JAVA_HOME의 JDK로 웹 예제를 실행한다. Ctrl+C로 종료한다."""

import argparse
import os
import shutil
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .phase2 import ROOT

WORK = ROOT / 'build/phase5/tomcat'
ADDRESS = ('127.0.0.1', 18085)
TOMCAT = {'line43': '9.0', 'line51': '10.1'}
SERVER = '''<Server port="-1">
  <Service name="Catalina">
    <Connector address="{host}" port="{port}" protocol="HTTP/1.1"{identity} />
    <Engine name="Catalina" defaultHost="localhost">
      <!-- 원본 WAR의 META-INF/context.xml(CookieProcessor)을 기동 시 읽는다. -->
      <Host name="localhost" appBase="webapps" autoDeploy="false" />
    </Engine>
  </Service>
</Server>
'''


def prepare(home, war, base, *, server_id=None, line='line51'):
    with ZipFile(home / 'lib/catalina.jar') as jar:
        info = jar.read('org/apache/catalina/util/ServerInfo.properties')
    version = TOMCAT[line]
    prefix = f'server.info=Apache Tomcat/{version}.'.encode('ascii')
    if not any(item.startswith(prefix) for item in info.splitlines()):
        raise ValueError(f'{line}에는 Tomcat {version} 배포판이 필요합니다.')
    with ZipFile(war) as archive:
        archive.getinfo('WEB-INF/web.xml')
    for directory in ('bin', 'conf', 'logs', 'temp', 'webapps', 'work'):
        (base / directory).mkdir()
    # 배포판의 사용자 설정이나 기본 웹 앱을 불러오지 않는다.
    (base / 'bin/setenv.sh').touch()
    for name in ('catalina.properties', 'context.xml', 'logging.properties', 'web.xml'):
        shutil.copyfile(home / 'conf' / name, base / 'conf' / name)
    identity = f' server="{server_id}"' if server_id else ''
    server = SERVER.format(host=ADDRESS[0], port=ADDRESS[1], identity=identity)
    (base / 'conf/server.xml').write_text(server, encoding='utf-8')
    shutil.copyfile(war, base / 'webapps/sample.war')


def launch(home, base, *, database_env=None):
    env = {key: os.environ[key] for key in ('JAVA_HOME', 'PATH', 'LANG') if key in os.environ}
    if database_env:
        env.update(database_env)
    env.update(CATALINA_HOME=str(home), CATALINA_BASE=str(base),
               CATALINA_OPTS='-Dorg.apache.catalina.startup.EXIT_ON_INIT_FAILURE=true')
    print(f'CATALINA_BASE={base}\n접속 주소: http://{ADDRESS[0]}:{ADDRESS[1]}/sample/', flush=True)
    return subprocess.Popen([home / 'bin/catalina.sh', 'run'], cwd=base, env=env, start_new_session=True)


@contextmanager
def cancellation():
    # 프로세스 생성이나 정리를 중간에 끊지 않고 대기 루프에서 종료 신호를 처리한다.
    cancelled = False

    def stop(signum, frame):
        nonlocal cancelled
        cancelled = True

    def check():
        if cancelled:
            raise KeyboardInterrupt

    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        yield check
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


@contextmanager
def managed(child, stop=signal.SIGTERM):
    """별도 세션에서 시작한 자식만 종료하고 작업 폴더 삭제 전에 회수한다."""
    with child:
        try:
            yield child
        finally:
            if child.poll() is None:
                child.send_signal(stop)
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    raise TimeoutError('자식 프로세스 종료 시간 초과') from None


def serve(home, base):
    try:
        with cancellation() as check, managed(launch(home, base)) as child:
            while child.poll() is None:
                check()
                time.sleep(0.25)
            return child.returncode
    except KeyboardInterrupt:
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--line', choices=TOMCAT, default='line51', help='line43: 9.0, line51: 10.1(기본)')
    parser.add_argument('--home', type=Path, required=True, help='압축을 푼 공식 Tomcat 경로')
    parser.add_argument('--war', type=Path, required=True, help='빌드한 웹 예제 WAR 경로')
    args = parser.parse_args()
    if not os.environ.get('JAVA_HOME'):
        parser.error('JAVA_HOME을 해당 계열의 JDK 경로로 지정하세요.')
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='run-', dir=WORK) as directory:
            base = Path(directory)
            home = args.home.resolve()
            prepare(home, args.war, base, line=args.line)
            return serve(home, base)
    except (OSError, BadZipFile, KeyError, ValueError) as exc:
        parser.error(f'웹 예제 실행 실패: {exc}')


if __name__ == '__main__':
    raise SystemExit(main())
