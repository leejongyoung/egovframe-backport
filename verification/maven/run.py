"""개인 설정을 읽지 않고 계열별 기준 JDK로 공통 Maven 회귀 시험을 실행합니다."""

import argparse
import os
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import jdks
from .setup import VERSION

PROJECT = Path(__file__).resolve().parents[1]
SETTINGS = PROJECT / 'web-sample/settings.xml'
BASELINES = {'line43': 8, 'line51': 17}


@contextmanager
def session(work, line, jdk):
    base = work.resolve() / line
    repository = base / 'repository'
    repository.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=base) as folder:
        home = Path(folder)
        tmp = home / 'tmp'
        tmp.mkdir()
        env = {key: os.environ[key] for key in ('SYSTEMROOT', 'COMSPEC', 'PATHEXT', 'WINDIR') if key in os.environ}
        env.update(JAVA_HOME=str(jdk), PATH=str(jdk / 'bin') + os.pathsep + os.environ['PATH'],
                   HOME=folder, USERPROFILE=folder, TEMP=str(tmp), TMP=str(tmp), TMPDIR=str(tmp),
                   MAVEN_SKIP_RC='1', MAVEN_BASEDIR=str(PROJECT), TZ='UTC',
                   MAVEN_OPTS='-Duser.timezone=UTC -Dfile.encoding=UTF-8',
                   JAVA_TOOL_OPTIONS=f'"-Duser.home={folder}" "-Djava.io.tmpdir={tmp}"')
        yield env, repository


def check_versions(banner, line):
    java = re.search(r'^Java version: ([^,]+),', banner, re.MULTILINE)
    if not re.search(rf'^Apache Maven {re.escape(VERSION)} ', banner, re.MULTILINE):
        raise ValueError(f'Maven {VERSION} 배포본을 지정하세요.')
    if not java or jdks.major(java[1]) != BASELINES[line]:
        raise ValueError(f'{line}: JAVA_HOME을 JDK {BASELINES[line]}로 지정하세요.')


def run(args):
    if not os.environ.get('JAVA_HOME'):
        raise ValueError('JAVA_HOME에 기준 JDK를 지정하세요.')
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    if not (jdk / 'bin' / ('javac.exe' if os.name == 'nt' else 'javac')).is_file():
        raise ValueError('JAVA_HOME에 javac가 없습니다.')
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    with session(args.work, args.line, jdk) as (env, repository):
        command = [mvn, '-B', '-ntp', '-Dstyle.color=never', '-s', SETTINGS, '-gs', SETTINGS,
                   f'-Dmaven.repo.local={repository}']
        version = subprocess.run([*command, '--version'], cwd=PROJECT, env=env, check=True,
                                 stdout=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
        print(version.stdout, end='', flush=True)
        check_versions(version.stdout, args.line)
        if args.check:
            return 0
        if args.offline:
            command.append('-o')
        return subprocess.run([*command, '-P' + args.line, 'clean', 'test', 'dependency:build-classpath'],
                              cwd=PROJECT, env=env).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maven', type=Path, required=True, help='setup으로 준비한 Maven 설치 경로')
    parser.add_argument('--work', type=Path, required=True, help='계열별 저장소와 임시 홈을 둘 전용 경로')
    parser.add_argument('--line', choices=BASELINES, required=True)
    parser.add_argument('--check', action='store_true', help='Maven과 실행 JVM 버전만 확인')
    parser.add_argument('--offline', action='store_true', help='계열별 캐시만 사용해 시험')
    args = parser.parse_args()
    try:
        return run(args)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
