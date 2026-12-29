"""공식 Tomcat 10.1과 JAVA_HOME의 JDK로 웹 예제를 실행한다. Ctrl+C로 종료한다."""

import argparse
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .phase2 import ROOT

WORK = ROOT / 'build/phase5/tomcat'
SERVER = '''<Server port="-1">
  <Service name="Catalina">
    <Connector address="127.0.0.1" port="18085" protocol="HTTP/1.1" />
    <Engine name="Catalina" defaultHost="localhost">
      <!-- 원본 WAR의 META-INF/context.xml(CookieProcessor)을 기동 시 읽는다. -->
      <Host name="localhost" appBase="webapps" autoDeploy="false" />
    </Engine>
  </Service>
</Server>
'''


def prepare(home, war, base):
    with ZipFile(home / 'lib/catalina.jar') as jar:
        info = jar.read('org/apache/catalina/util/ServerInfo.properties')
    if not any(line.startswith(b'server.info=Apache Tomcat/10.1.') for line in info.splitlines()):
        raise ValueError('Tomcat 10.1 배포판이 필요합니다.')
    with ZipFile(war) as archive:
        archive.getinfo('WEB-INF/web.xml')
    for directory in ('bin', 'conf', 'logs', 'temp', 'webapps', 'work'):
        (base / directory).mkdir()
    # 배포판의 사용자 설정이나 기본 웹 앱을 불러오지 않는다.
    (base / 'bin/setenv.sh').touch()
    for name in ('catalina.properties', 'context.xml', 'logging.properties', 'web.xml'):
        shutil.copyfile(home / 'conf' / name, base / 'conf' / name)
    (base / 'conf/server.xml').write_text(SERVER, encoding='utf-8')
    shutil.copyfile(war, base / 'webapps/sample.war')


def serve(home, base):
    env = {key: os.environ[key] for key in ('JAVA_HOME', 'PATH', 'LANG') if key in os.environ}
    env.update(CATALINA_HOME=str(home), CATALINA_BASE=str(base),
               CATALINA_OPTS='-Dorg.apache.catalina.startup.EXIT_ON_INIT_FAILURE=true')
    print(f'CATALINA_BASE={base}\n접속 주소: http://127.0.0.1:18085/sample/', flush=True)
    with subprocess.Popen([home / 'bin/catalina.sh', 'run'], cwd=base, env=env,
                          start_new_session=True) as child:
        def stop(signum, frame):
            raise KeyboardInterrupt

        try:
            for sig in (signal.SIGTERM, signal.SIGHUP):
                signal.signal(sig, stop)
            return child.wait()
        except KeyboardInterrupt:
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(sig, signal.SIG_IGN)
            child.terminate()
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                return 1
            return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, required=True, help='압축을 푼 공식 Tomcat 10.1 경로')
    parser.add_argument('--war', type=Path, required=True, help='빌드한 웹 예제 WAR 경로')
    args = parser.parse_args()
    if not os.environ.get('JAVA_HOME'):
        parser.error('JAVA_HOME을 JDK 17 경로로 지정하세요.')
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='run-', dir=WORK) as directory:
            base = Path(directory)
            home = args.home.resolve()
            prepare(home, args.war, base)
            return serve(home, base)
    except (OSError, BadZipFile, KeyError, ValueError) as exc:
        parser.error(f'웹 예제 실행 실패: {exc}')


if __name__ == '__main__':
    raise SystemExit(main())
