"""GitHub 호스팅 macOS Intel 러너에서 원본 Maven 시험과 그 자식 프로세스를 격리한다."""

import os
import platform
import shlex
import subprocess
import sys
from pathlib import Path


_PROFILE = '''
(version 1)
(allow default)
(deny network-outbound network-inbound network-bind)
(deny file-write*)
(allow file-write*
    (literal "/dev/null")
    (subpath (param "SOURCE"))
    (subpath (param "HOME"))
    (subpath (param "TMPDIR"))
    (subpath (param "REPO")))
'''
_READY = 'macOS: sandbox-exec, deny outbound/inbound/bind, disposable writes only'
_ENV = ('JAVA_HOME', 'PATH', 'HOME', 'TMPDIR', 'JAVA_TOOL_OPTIONS', 'RUNNER_TEMP',
        'GITHUB_ACTIONS', 'RUNNER_OS', 'TMP', 'TEMP', 'LANG', 'LC_ALL', 'TZ',
        'MAVEN_OPTS', 'MAVEN_CONFIG', 'MAVEN_BASEDIR')


def run(command: list[str], cwd: Path, env: dict[str, str], log: Path) -> int:
    if (sys.platform != 'darwin' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or env.get('GITHUB_ACTIONS') != 'true' or env.get('RUNNER_OS') != 'macOS'
            or platform.machine() != 'x86_64' or not platform.mac_ver()[0].startswith('15.')):
        raise ValueError('GitHub 호스팅 macos-15-intel 러너 전용입니다.')
    if env.get('RUNNER_TEMP') != os.environ['RUNNER_TEMP']:
        raise ValueError('러너 임시 경로가 일치하지 않습니다.')
    temp = Path(env['RUNNER_TEMP']).resolve(strict=True)

    def private(path: Path) -> Path:
        resolved = path.resolve(strict=True)
        if not path.is_absolute() or temp not in resolved.parents:
            raise ValueError('시험 파일과 폴더는 러너 임시 경로 아래에 두세요.')
        return resolved

    if private(Path(command[0])).name != 'mvn' or '-o' not in command:
        raise ValueError('오프라인 Maven 명령이 필요합니다.')
    private(log.parent)
    repo = [arg.split('=', 1)[1] for arg in command if arg.startswith('-Dmaven.repo.local=')]
    if len(repo) != 1:
        raise ValueError('전용 Maven 저장소 하나를 지정하세요.')
    paths = {'SOURCE': private(cwd), 'HOME': private(Path(env['HOME'])),
             'TMPDIR': private(Path(env['TMPDIR'])), 'REPO': private(Path(repo[0]))}
    isolated = {key: env[key] for key in _ENV if key in env}
    isolated['MAVEN_SKIP_RC'] = '1'
    # macOS에서 HOME만 바꾸면 JVM이 계정의 실제 홈을 선택할 수 있다.
    options = shlex.split(env['JAVA_TOOL_OPTIONS'])
    for prop, key in (('user.home', 'HOME'), ('java.io.tmpdir', 'TMPDIR')):
        option = f'-D{prop}={env[key]}'
        if option not in options:
            isolated['JAVA_TOOL_OPTIONS'] += f' "{option}"'
    # 경로를 프로필 문자열에 삽입하지 않는다. 표시행도 정책 적용 뒤에만 쓴다.
    launcher = ['/usr/bin/sandbox-exec']
    for key, path in paths.items():
        launcher.extend(['-D', f'{key}={path}'])
    launcher.extend(['-p', _PROFILE, '/bin/sh', '-c', 'echo "$1"; shift; exec "$@"',
                     'sandbox', _READY, *command])
    with log.open('x+b') as stream:
        result = subprocess.run(launcher, cwd=cwd, env=isolated, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT)
        stream.seek(0)
        if _READY.encode() not in stream.read(4096).splitlines():
            raise ValueError(f'macOS 시험 격리 확인 실패 (종료 {result.returncode})')
    print(_READY, flush=True)
    return result.returncode
