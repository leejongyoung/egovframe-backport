"""포털 앱의 클래스 경로를 상속하지 않고 외부 Tomcat에 실제 WAR를 배포한다."""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import signal
import subprocess
import time

from tools.repeat_build import sha256
from verification.maven.run import session
from .. import run as portal

SOURCE = Path(__file__).with_name('WarServer.java')
TOMCAT = {'baseline': '10.1.55', 'migrated': '11.0.30'}


def container_path(target, repository):
    jars = {}
    for entry in (target / 'classpath.txt').read_text().strip().split(os.pathsep):
        path = Path(entry).resolve(strict=True)
        if not path.is_relative_to(repository):
            raise ValueError('외부 컨테이너 의존성 경로 불일치')
        for name in ('tomcat-embed-core', 'tomcat-embed-el', 'tomcat-embed-websocket', 'jakarta.annotation-api'):
            if re.fullmatch(re.escape(name) + r'-[0-9][^/]*\.jar', path.name):
                if name in jars:
                    raise ValueError(f'{name} 중복')
                jars[name] = path
    if len(jars) != 4:
        raise ValueError('Tomcat 또는 Jakarta Annotation 누락')
    return list(jars.values())


def prepare(root, work, jdk, hashes):
    release = (jdk / 'release').read_text(encoding='utf-8')
    version = re.search(r'^JAVA_VERSION="(17|21|25)(?:[.+-][^"]*)?"$', release, re.M)
    if not version:
        raise ValueError('외부 Tomcat은 JDK 17·21·25만 지원합니다.')
    major = int(version[1])
    prepared = {}
    for phase in portal.PHASES:
        target = root / phase / 'portal/target'
        war = target / 'portal-1.war'
        jars = container_path(target, portal.BASE / phase / 'repository')
        classes = work / phase / 'launcher'
        classes.mkdir(parents=True)
        classpath = os.pathsep.join(map(str, jars))
        with session(work, phase, jdk) as (env, _):
            subprocess.run([jdk / 'bin/javac', '-proc:none', '-encoding', 'UTF-8', '-cp', classpath,
                            '-d', classes, SOURCE], check=True, env=env, cwd=classes, timeout=30)
        prepared[phase] = (war, hashes[phase], os.pathsep.join((str(classes), classpath)), phase, major)
    return prepared


class Control:
    """배포된 JVM에 실행 중 강제 중단을 지시한다. 종료 코드는 시작 전까지 None이다."""

    def __init__(self):
        self.process = None

    @property
    def pid(self) -> int:
        """실행 중인 JVM의 프로세스 식별자를 돌려준다."""
        process = self.process
        if process is None:
            raise ValueError('실행 중인 포털 JVM이 없습니다.')
        return process.pid

    def crash(self) -> int:
        """강제 중단한 JVM의 종료 코드를 돌려준다."""
        process = self.process
        if process is None or process.poll() is not None:
            raise ValueError('중단할 포털 JVM이 실행 중이 아닙니다.')
        process.kill()
        return process.wait()

    def stop(self) -> int | None:
        """실행 중이면 종료 코드를 돌려주고 참조를 비운다."""
        process, self.process = self.process, None
        if process is None:
            return None
        return process.poll() if process.poll() is not None else process.wait()


def check_log(log: Path, major: int, phase: str, paused: bool):
    if major not in (17, 21, 25) or phase not in TOMCAT or type(paused) is not bool:
        raise ValueError('외부 Tomcat 기동 조건 오류')
    expected = (f'PORTAL_RUNTIME=jdk:{major} boot:{portal.PHASES[phase]} '
                f'tomcat:{TOMCAT[phase]} source:external paused:{str(paused).lower()}').encode()
    markers = (expected + b'\n', expected + b'\r\n')
    runtime = False
    port = None
    with log.open('rb') as stream:
        for line in stream:
            if line.startswith(b'PORTAL_RUNTIME'):
                if runtime or line not in markers:
                    raise ValueError(f'외부 JVM·WAR·Tomcat·쓰기 중지 상태 불일치: {log}')
                runtime = True
            elif line.startswith(b'PORTAL_READY'):
                match = re.fullmatch(rb'PORTAL_READY=([1-9][0-9]{0,4})\r?\n', line)
                if not runtime or port is not None or not match or int(match[1]) > 65535:
                    raise ValueError(f'외부 Tomcat 준비 기록 오류: {log}')
                port = int(match[1])
    if port is None:
        raise ValueError(f'외부 Tomcat 준비 기록 누락: {log}')
    return port


def await_port(process, log):
    deadline = time.monotonic() + 75
    with log.open('rb') as stream:
        pending = b''
        while process.poll() is None and time.monotonic() < deadline:
            chunk = stream.read()
            if not chunk:
                time.sleep(.08)
                continue
            *lines, pending = (pending + chunk).split(b'\n')
            for line in lines:
                if line.startswith(b'PORTAL_READY'):
                    return
    raise ValueError(f'WAR 기동 실패 또는 시간 초과: {log}')


@contextmanager
def deploy(launch, work, jdk, url, password, demo, *, paused=False, control=None):
    war, expected, cp, phase, major = launch
    if sha256(war) != expected:
        raise ValueError('배포 직전 WAR가 변경됐습니다.')
    with session(work, 'tomcat', jdk) as (env, _):
        home = Path(env['HOME'])
        # 전환 중에도 대기 기록을 남기므로 쓰기 계정을 유지한다. 읽기 전용 계정은 기록을 막는다.
        env.update(PORTAL_JDBCURL=url, PORTAL_USER='portal',
                  PORTAL_PASSWORD=password, PORTAL_DEMOPASSWORD=demo, PORTAL_PAUSED=str(paused).lower())
        command = [jdk / 'bin/java', '-cp', cp, 'WarServer', war, home / 'server', str(major)]
        log = work / 'server.log'
        with log.open('xb') as out, subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.PIPE,
                                                    stdout=out, stderr=subprocess.STDOUT) as server:
            if control is not None:
                control.process = server
            try:
                await_port(server, log)
                yield check_log(log, major, phase, paused)
                if control is not None:
                    # 강제 중단 시험은 이 시점에 이미 중단된 서버를 수습한다.
                    server.poll()
                elif server.poll() is not None:
                    raise ValueError('업무 대조 중 WAR 서버가 종료됐습니다.')
            finally:
                server.stdin.close()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()
                    raise ValueError('Tomcat 정상 종료 시간 초과') from None
            if server.returncode not in (0, -15, -9):
                raise ValueError(f'Tomcat 종료 실패: {log}')
            check_log(log, major, phase, paused)
