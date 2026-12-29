"""4.3.2의 고정 리비전과 읽기 전용 캐시로 오프라인 비교 빌드를 실행한다."""

import hashlib
import json
import os
import re
import subprocess

from tools import phase2

ROOT = phase2.ROOT
BUILD = ROOT / 'build'
COMMIT = '34c80d0f2c1dd6aaa491481e27a9961fa7222fb9'
OBJECTS = BUILD / 'phase5/runtime/objects.git'
MAVEN = BUILD / 'phase7/apache-maven-3.9.12-bin.tar.gz'

SETUP = r'''
set -euo pipefail
export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
export MAVEN_SKIP_RC=true MAVEN_OPTS="-Duser.home=$HOME -Duser.timezone=UTC"
mkdir "$HOME"
tar -xzf /maven.tar.gz -C /tmp
maven=/tmp/apache-maven-3.9.12/bin/mvn
/bin/sh "$maven" -v
'''


def build(work, paths, script, args, mounts=()):
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    if not os.getuid() or not os.getgid() or not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise ValueError('비 root 사용자·그룹 및 로컬 JDK 17 이미지 ID 필요')
    ledger = json.loads((ROOT / 'artifacts/build-inputs.json').read_text())
    tool, = (t for t in ledger['reference_tools'] if t['url'].endswith('/' + MAVEN.name))
    with MAVEN.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha512').hexdigest() != tool['sha512']:
            raise ValueError('Maven SHA-512 불일치')
    source = work / 'source.tar'
    subprocess.run(['git', '-C', OBJECTS, 'archive', f'--output={source}', COMMIT,
                    'pom.xml', *paths], check=True)
    out = work / 'jars'
    out.mkdir()
    command = ['docker', 'run', '--rm', '--pull=never', '--platform=linux/arm64', '--network=none',
               '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,size=256m,mode=1777']
    for path, name in [(source, 'source.tar'), (MAVEN, 'maven.tar.gz'), *mounts,
                       (BUILD / 'phase7/cache-jdk17-43', 'cache'),
                       (ROOT / 'verification/web-sample/settings.xml', 'settings.xml')]:
        command.extend(['--mount', f'type=bind,src={path},dst=/{name},readonly'])
    command.extend(['--mount', f'type=bind,src={out},dst=/out', '--entrypoint=/usr/bin/env',
                    image, '-i', '/bin/bash', '-c', SETUP + script, 'bash', *args])
    with (work / 'maven.log').open('x') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    return image
