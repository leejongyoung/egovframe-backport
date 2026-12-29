"""GitHub 호스팅 Ubuntu 러너에서 원본 시험에 전용 루프백만 제공한다."""

import os
import platform
import subprocess
import sys
from pathlib import Path


# sudo에는 고정된 시스템 경로만 준다. 시험 환경과 명령은 권한을 버린 뒤에만 쓴다.
_SETUP = r'''
PATH=/usr/sbin:/usr/bin:/sbin:/bin
uid=$1 gid=$2 parent_net=$3 parent_mount=$4 check=$5
shift 5
net=$(readlink /proc/self/ns/net)
mount_ns=$(readlink /proc/self/ns/mnt)
test "$net" != "$parent_net"
test "$mount_ns" != "$parent_mount"
echo linux:net
ip link set dev lo up
echo linux:lo
# 호스트 DB·리졸버·컨테이너 데몬의 통상적인 파일 소켓도 가린다.
for dir in /tmp /var/tmp /run; do
    mode=1777
    if [ "$dir" = /run ]; then mode=755; fi
    mount -in -t tmpfs -o "nosuid,nodev,mode=$mode" tmpfs "$dir"
done
echo linux:tmpfs
exec setpriv --reuid="$uid" --regid="$gid" --clear-groups --no-new-privs \
    --bounding-set=-all --inh-caps=-all --ambient-caps=-all -- \
    /bin/sh -eu -c "$check" check "$uid" "$gid" "$@"
'''

_CHECK = r'''
test "$(id -u)" = "$1"
test "$(id -g)" = "$2"
shift 2
awk '
    /^Cap(Inh|Prm|Eff|Bnd|Amb):/ && $2 ~ /^0+$/ { zero++ }
    /^NoNewPrivs:/ && $2 == 1 { locked = 1 }
    /^Groups:/ && NF == 1 { cleared = 1 }
    FILENAME == "/proc/net/dev" && FNR > 2 { links++; if ($1 == "lo:") local_only = 1 }
    END { exit !(zero == 5 && locked && cleared && links == 1 && local_only) }
' /proc/self/status /proc/net/dev
printf '%s\n' "$1"
shift
exec /usr/bin/env -i "$@"
'''

_READY = 'Linux: private net/mount, loopback only, runner uid/gid, no capabilities, no_new_privs'
_ENV = ('JAVA_HOME', 'PATH', 'HOME', 'TMPDIR', 'JAVA_TOOL_OPTIONS', 'RUNNER_TEMP',
        'GITHUB_ACTIONS', 'RUNNER_OS', 'TMP', 'TEMP', 'LANG', 'LC_ALL', 'TZ',
        'MAVEN_OPTS', 'MAVEN_CONFIG', 'MAVEN_BASEDIR')


def run(command: list[str], cwd: Path, env: dict[str, str], log: Path) -> int:
    if (sys.platform != 'linux' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or env.get('GITHUB_ACTIONS') != 'true' or env.get('RUNNER_OS') != 'Linux'):
        raise ValueError('GitHub 호스팅 Linux 러너 전용입니다.')
    release = platform.freedesktop_os_release()
    if release.get('ID') != 'ubuntu' or release.get('VERSION_ID') != '24.04':
        raise ValueError('ubuntu-24.04 러너가 필요합니다.')
    uid, gid = os.getuid(), os.getgid()
    if not uid or not gid or uid != os.geteuid() or gid != os.getegid():
        raise ValueError('일반 러너 계정으로 실행하세요.')
    temp = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    if env.get('RUNNER_TEMP') != os.environ['RUNNER_TEMP']:
        raise ValueError('러너 임시 경로가 일치하지 않습니다.')
    for path in (cwd, Path(command[0]), Path(env['HOME']), Path(env['TMPDIR']), log.parent):
        if not path.is_absolute() or temp not in path.resolve(strict=True).parents:
            raise ValueError('원본·Maven·홈·임시 폴더·로그는 러너 임시 경로 아래에 두세요.')
    if Path(command[0]).name != 'mvn' or '-o' not in command:
        raise ValueError('오프라인 Maven 명령이 필요합니다.')

    isolated = [
        '/usr/bin/sudo', '-n', '--', '/usr/bin/unshare', '--net', '--ipc', '--mount',
        '--propagation', 'private', '--pid', '--fork', '--mount-proc', '--kill-child',
        '--', '/bin/sh', '-eu', '-c', _SETUP, 'setup', str(uid), str(gid),
        os.readlink('/proc/self/ns/net'), os.readlink('/proc/self/ns/mnt'), _CHECK, _READY,
        'MAVEN_SKIP_RC=1', *(f'{key}={env[key]}' for key in _ENV if key in env), *command,
    ]
    with log.open('x+b') as stream:
        result = subprocess.run(isolated, cwd=cwd, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C'},
                                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
        stream.seek(0)
        header = stream.read(4096).splitlines()
        for marker, stage in ((b'linux:net', 'sudo/unshare'), (b'linux:lo', 'ip link'),
                              (b'linux:tmpfs', 'tmpfs'), (_READY.encode(), 'setpriv/격리 검사')):
            if marker not in header:
                raise ValueError(f'Linux 시험 격리 실패: {stage} (종료 {result.returncode})')
    print(_READY, flush=True)
    return result.returncode
