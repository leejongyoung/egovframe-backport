"""Beta-2 writer의 재시도와 예외 종료 후 핸들을 Linux에서 독립 대조한다."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from verification.runtime.controls.windows_batch import BATCH, inventory

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[3] / 'build'
BASE = BUILD / 'phase8/05'
SOURCE = BASE / 'source51'
PACKAGE = 'org.egovframe.rte.bat.core.item.file'
WRITER = 'EgovSafeFlatFileItemWriter'
TEST = WRITER + 'ChunkRetryTest'
RELATIVE = BATCH / 'src/test/java' / PACKAGE.replace('.', '/') / (TEST + '.java')


def classpath():
    report = ET.parse(SOURCE / BATCH / f'target/surefire-reports/TEST-{PACKAGE}.{TEST}.xml')
    prop, = report.findall("properties/property[@name='java.class.path']")
    repo = BASE / 'repo'
    jars = [Path(p).resolve().relative_to(repo) for p in prop.attrib['value'].split(':')
            if p.endswith('.jar') and Path(p).is_relative_to(repo)]
    jars.append(Path('org/junit/platform/junit-platform-launcher/1.12.2/junit-platform-launcher-1.12.2.jar'))
    if not all((repo / jar).is_file() for jar in jars):
        raise ValueError('Batch 의존성 누락')
    return ':'.join(f'/repo/{jar}' for jar in jars)


def prepare(work):
    inventory(SOURCE / BATCH)
    production = SOURCE / BATCH / 'src/main/java' / PACKAGE.replace('.', '/') / (WRITER + '.java')
    shutil.copyfile(production, work / production.name)
    shutil.copyfile(HERE / 'Lifecycle.java', work / 'Lifecycle.java')
    trial = work / RELATIVE
    trial.parent.mkdir(parents=True)
    shutil.copyfile(SOURCE / RELATIVE, trial)
    for arm in ('original', 'finally'):
        if arm == 'finally':
            subprocess.run(['patch', '-s', '-p1', '-F', '0', '-i', HERE.parent / 'windows-retry.patch'],
                           cwd=work, check=True)
        clean = work / arm / 'junit'
        clean.mkdir(parents=True)
        shutil.copyfile(trial, clean / trial.name)
        probe = clean.parent / 'probe'
        probe.mkdir()
        text = trial.read_text(encoding='utf-8')
        anchor = '        // 재시도:'
        if text.count(anchor) != 1:
            raise ValueError('재시도 관측 지점 불일치')
        (probe / trial.name).write_text(text.replace(anchor, '        Lifecycle.afterRollback(writer);\n' + anchor),
                                      encoding='utf-8')


SCRIPT = '''
export PATH=/opt/java/openjdk/bin:/usr/bin:/bin HOME=/tmp/home LC_ALL=C.UTF-8
mkdir "$HOME"
cd /trial
for arm in original finally; do
    for mode in junit probe; do
        classes=/tmp/$arm-$mode
        javac -proc:none -encoding UTF-8 -cp "$1" -d "$classes" *.java "$arm/$mode/"*.java || exit 2
        java -Duser.home="$HOME" -cp "$classes:$1" "$2" "$mode" "$arm" || exit 1
    done
done
'''


def run(work):
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    endpoint = os.getenv('DOCKER_HOST') or subprocess.check_output(
        ['docker', 'context', 'inspect', '-f', '{{.Endpoints.docker.Host}}'], text=True).strip()
    if (not endpoint.startswith('unix://') or not os.getuid() or not os.getgid()
            or not re.fullmatch('sha256:[a-f0-9]{64}', image)):
        raise ValueError('일반 계정·로컬 Docker 소켓·line51 이미지 필요')
    env = dict(os.environ, DOCKER_HOST=endpoint)
    env.pop('DOCKER_CONTEXT', None)
    command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
               '--hostname', 'localhost', '--user', f'{os.getuid()}:{os.getgid()}', '--read-only', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nodev,nosuid,size=128m,mode=1777']
    for src, dest in [(BASE / 'repo', 'repo'), (work, 'trial')]:
        command.extend(['--mount', f'type=bind,src={src},dst=/{dest},readonly,bind-recursive=disabled'])
    print(f'linux/arm64 {image}', flush=True)
    return subprocess.run([*command, '--entrypoint', '/usr/bin/env', image, '-i', '/bin/bash', '-euc', SCRIPT,
                           'bash', classpath(), PACKAGE + '.Lifecycle'], env=env).returncode


def main():
    try:
        out = BUILD / 'phase12/16'
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            prepare(Path(tmp))
            status = run(Path(tmp))
            return status if status in (0, 1) else 2
    except (OSError, ValueError, KeyError, ET.ParseError, subprocess.CalledProcessError) as error:
        print(f'입력·실행 환경 확인 필요: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
