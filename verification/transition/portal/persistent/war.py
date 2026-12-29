"""포털 앱의 클래스 경로를 상속하지 않고 외부 Tomcat에 실제 WAR를 배포한다."""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import subprocess
import time

from tools.repeat_build import sha256
from verification.maven.run import session
from .. import run as portal

SOURCE = Path(__file__).with_name('WarServer.java')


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
        prepared[phase] = (war, hashes[phase], os.pathsep.join((str(classes), classpath)))
    return prepared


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
                if match := re.fullmatch(rb'PORTAL_READY=(\d+)', line.strip()):
                    return int(match[1])
    raise ValueError(f'WAR 기동 실패 또는 시간 초과: {log}')


@contextmanager
def deploy(launch, work, jdk, url, password, demo):
    war, expected, cp = launch
    if sha256(war) != expected:
        raise ValueError('배포 직전 WAR가 변경됐습니다.')
    with session(work, 'tomcat', jdk) as (env, _):
        home = Path(env['HOME'])
        env.update(PORTAL_JDBCURL=url, PORTAL_USER='portal', PORTAL_PASSWORD=password, PORTAL_DEMOPASSWORD=demo)
        command = [jdk / 'bin/java', '-cp', cp, 'WarServer', war, home / 'server']
        log = work / 'server.log'
        with log.open('xb') as out, subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.PIPE,
                                                    stdout=out, stderr=subprocess.STDOUT) as server:
            try:
                yield await_port(server, log)
                if server.poll() is not None:
                    raise ValueError('업무 대조 중 WAR 서버가 종료됐습니다.')
            finally:
                server.stdin.close()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()
                    raise ValueError('Tomcat 정상 종료 시간 초과') from None
            if server.returncode != 0:
                raise ValueError(f'Tomcat 종료 실패: {log}')
