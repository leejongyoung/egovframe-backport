"""4.3.2 fdl.logging 원본·재포장·재컴파일을 센터 JAR과 대조한다."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from tools import cache, jar_delta, phase2

ROOT = phase2.ROOT
BUILD = ROOT / 'build'
COMMIT = '34c80d0f2c1dd6aaa491481e27a9961fa7222fb9'
MODULE = 'Foundation/org.egovframe.rte.fdl.logging'
JAR = 'org.egovframe.rte.fdl.logging-4.3.2.jar'
ORIGINAL = BUILD / 'phase8/04/source43' / MODULE / 'target'
MAVEN = BUILD / 'phase7/apache-maven-3.9.12-bin.tar.gz'
ARMS = ('repack', 'default', 'private', 'fixed-a', 'fixed-b')

RUN = r'''
set -euo pipefail
export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
export MAVEN_SKIP_RC=true MAVEN_OPTS="-Duser.home=$HOME -Duser.timezone=UTC"
mkdir "$HOME"
tar -xzf /maven.tar.gz -C /tmp
maven=/tmp/apache-maven-3.9.12/bin/mvn
/bin/sh "$maven" -v
module=$1
shift
for arm in "$@"; do
  umask 077
  mkdir "/tmp/$arm"
  tar -xf /source.tar --no-same-permissions -C "/tmp/$arm"
  cd "/tmp/$arm/$module"
  goals=(compile)
  flags=(-Dproject.build.outputTimestamp=2026-11-16T17:42:28Z)
  if [[ $arm == repack ]]; then
    mkdir target
    cp -Rp /classes target/classes
    goals=()
  fi
  if [[ $arm != private ]]; then umask 022; fi
  if [[ $arm == default ]]; then flags=(); fi
  /bin/sh "$maven" -B -o -ntp -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/cache \
    "${flags[@]}" "${goals[@]}" org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
  cp target/*.jar "/out/$arm.jar"
done
'''


def build(work):
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    if not os.getuid() or not os.getgid() or not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise ValueError('비 root 사용자·그룹 및 로컬 JDK 17 이미지 ID 필요')
    ledger = json.loads((ROOT / 'artifacts/build-inputs.json').read_text())
    tool, = (t for t in ledger['reference_tools'] if t['url'].endswith('/' + MAVEN.name))
    with MAVEN.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha512').hexdigest() != tool['sha512']:
            raise ValueError('Maven SHA-512 불일치')
    source = work / 'source.tar'
    subprocess.run(['git', '-C', BUILD / 'phase5/runtime/objects.git', 'archive',
                    f'--output={source}', COMMIT, 'pom.xml', MODULE], check=True)
    out = work / 'jars'
    out.mkdir()
    command = ['docker', 'run', '--rm', '--pull=never', '--platform=linux/arm64', '--network=none',
               '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,size=256m,mode=1777']
    for path, name in [(source, 'source.tar'), (MAVEN, 'maven.tar.gz'), (ORIGINAL / 'classes', 'classes'),
                       (BUILD / 'phase7/cache-jdk17-43', 'cache'), (ROOT / 'verification/web-sample/settings.xml', 'settings.xml')]:
        command.extend(['--mount', f'type=bind,src={path},dst=/{name},readonly'])
    command.extend(['--mount', f'type=bind,src={out},dst=/out', '--entrypoint=/usr/bin/env',
                    image, '-i', '/bin/bash', '-c', RUN, 'bash', MODULE, *ARMS])
    with (work / 'maven.log').open('x') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    return image


def main():
    pin, = (p for p in cache.runtime_pins(ROOT) if p.relative.name == JAR)
    center = BUILD / 'phase7/center' / pin.relative
    baseline = jar_delta.compare(center, ORIGINAL / JAR)
    if (baseline['official']['bytes'], baseline['official']['sha256']) != (pin.size, pin.sha256):
        raise ValueError('센터 원장 불일치')
    if baseline['rebuilt']['sha256'] != 'b22046bddedf080bcc366cbe30167b1874152bee8575e71b62605a18d0310ed2':
        raise ValueError('후보 판정에 사용한 원본 빌드와 다름')
    root = BUILD / 'phase11/33'
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root))
    print(work, flush=True)
    image = build(work)
    jars = work / 'jars'
    pairs = {'original': baseline}
    for label in ARMS:
        pair = jar_delta.compare(center, jars / f'{label}.jar')
        if pair['official'] != baseline['official']:
            raise ValueError('센터 입력 변경')
        pairs[label] = pair
    repack = jar_delta.compare(ORIGINAL / JAR, jars / 'repack.jar')
    if not repack['bytecode_match']:
        raise ValueError('원본과 재포장 클래스 불일치')
    repeat = jar_delta.compare(jars / 'fixed-a.jar', jars / 'fixed-b.jar')
    with (work / 'results.json').open('x') as stream:
        json.dump({'commit': COMMIT, 'image': image, 'center': pairs, 'repack_vs_original': repack,
                   'repeat': repeat}, stream, indent=2, sort_keys=True)
    for label, pair in pairs.items():
        print(label, pair['classification'], pair['rebuilt']['sha256'], pair['zip']['changed_counts'])
    print('fixed-a vs fixed-b:', repeat['classification'])


if __name__ == '__main__':
    main()
