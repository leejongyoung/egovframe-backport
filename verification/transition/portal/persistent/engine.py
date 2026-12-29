"""이번 실행에서 만든 로컬 컨테이너만 사용하고 데이터 볼륨까지 정리한다."""

from contextlib import contextmanager
import os
import re
import secrets
import subprocess
import time


def docker(*args, env=None, data=None, timeout=60):
    return subprocess.run(['docker', *args], input=data, check=True, capture_output=True,
                          env={**os.environ, **(env or {})}, timeout=timeout).stdout


def execute(container, argv, env, data=None):
    # 환경 변수 이름만 CLI에 전달한다. SQL과 덤프는 표준 입력으로만 보낸다.
    flags = [item for key in env for item in ('-e', key)]
    return docker('exec', '-i', *flags, container, *argv, env=env, data=data)


@contextmanager
def isolated(adapter):
    endpoint = os.environ.get('DOCKER_HOST')
    if os.environ.get('DOCKER_CONTEXT') or not endpoint:
        endpoint = docker('context', 'inspect', '-f', '{{.Endpoints.docker.Host}}').decode().strip()
    if not endpoint.startswith('unix://'):
        raise ValueError('로컬 Docker 소켓이 필요합니다.')
    image = docker('image', 'inspect', '--format', '{{.Id}}', adapter.IMAGE).decode().strip()
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image):
        raise ValueError('로컬 DB 이미지 식별자가 필요합니다.')
    password = secrets.token_hex(24)
    env = adapter.environment(password)
    flags = [item for key in env for item in ('-e', key)]
    name = 'portal-' + secrets.token_hex(12)
    # --internal 브리지는 호스트의 JDBC 포트를 공개하지 않는다. DB 전용 브리지에서
    # 컨테이너 간 연결은 끄고 호스트의 루프백 주소 하나에만 연결한다.
    network = docker('network', 'create', '--opt', 'com.docker.network.bridge.enable_icc=false', name).decode().strip()
    try:
        container = docker('run', '--pull=never', '-d', '--name', name, '--network', network,
                           '--publish', f'127.0.0.1::{adapter.PORT}', '--memory', '1g', '--cpus', '2',
                           *flags, image, env=env).decode().strip()
        try:
            binding = docker('port', container, f'{adapter.PORT}/tcp').decode().strip()
            match = re.fullmatch(r'127\.0\.0\.1:(\d+)', binding)
            if not match:
                raise ValueError('시험 DB가 루프백 전용이 아닙니다.')
            deadline = time.monotonic() + 90
            while not adapter.ready(container, password):
                if time.monotonic() >= deadline or docker('inspect', '-f', '{{.State.Running}}', container).strip() != b'true':
                    raise ValueError(f'{adapter.IMAGE}: DB 초기화 실패')
                time.sleep(.4)
            yield container, int(match[1]), password, image
        finally:
            docker('rm', '-fv', container)
    finally:
        docker('network', 'rm', network)
