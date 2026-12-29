"""Windows 진단을 확인하고 Linux에서 안내 예시 한 곳만 바꿔 원래 JUnit 시험을 대조한다."""

import csv
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from verification.runtime.controls.windows_batch import BATCH, MODULE, inventory

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[3] / 'build'
BASE = BUILD / 'phase8/05'
SOURCE = BASE / 'source51' / BATCH
CLASS = 'org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest'
METHOD = 'writerDelimitedFileGuidance'
RUN = '52477356831'
ARTIFACT = 'diagnostic-windows-line51-1'
URI = 'file:./inputs/csvData.csv'
PLAIN = URI.removeprefix('file:')


def diagnostic():
    with (HERE.parents[1] / 'native/runs.csv').open(encoding='utf-8') as stream:
        row, = [r for r in csv.DictReader(stream) if r['run'] == RUN and r['attempt'] == '1'
                and r['artifact'] == ARTIFACT]
    archive = BUILD / 'phase11/hosted-NO5kPZz7' / RUN / f'{ARTIFACT}.zip'
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != row['zip_sha256']:
            raise ValueError('Windows 진단 ZIP 해시 불일치')
        with zipfile.ZipFile(stream) as bundle:
            cases = json.loads(bundle.read('work/cases.json'))
    issue, = [i for i in cases['issues'] if i['module'] == MODULE]
    if ((issue['classname'], issue['name'], issue['status'], issue['type'], issue['line']) !=
            (CLASS, METHOD, 'error', 'java.nio.file.InvalidPathException', 41)
            or set(cases['diagnostic'][METHOD]) != {'invalid-path', 'filesystem-resource', 'drive-colon'}):
        raise ValueError('Windows 안내문 진단 불일치')
    return {'run': RUN, 'attempt': 1, 'case': METHOD, 'exception': issue['type'], 'line': issue['line']}


def classpath():
    report = ET.parse(SOURCE / f'target/surefire-reports/TEST-{CLASS}.xml')
    entries = report.find("properties/property[@name='java.class.path']").attrib['value'].split(':')
    jars = [Path(p).resolve().relative_to(BASE) for p in entries if p.endswith('.jar')]
    # 시험 실행기만 추가한다. 이전 Batch classes/test-classes는 재사용하지 않는다.
    jars.append(Path('repo/org/junit/platform/junit-platform-launcher/1.12.2/junit-platform-launcher-1.12.2.jar'))
    if any(not (BASE / jar).is_file() or jar.parts[0] not in {'repo', 'source51'} for jar in jars):
        raise ValueError('보존한 Batch 의존성 경로 불일치')
    return ':'.join(f'/base/{jar}' for jar in jars)


SCRIPT = '''
export PATH=/opt/java/openjdk/bin:/usr/bin:/bin HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul
mkdir "$HOME" /tmp/classes
cd /tmp
javac -encoding UTF-8 -proc:none -d classes -cp "$1" -sourcepath "$2/main/java" \
    /trial/DefaultItemWriter.java "$2/test/java/org/egovframe/rte/bat/item/DefaultItemGuidanceKeyTest.java" \
    /probe/Guidance.java || exit 2
java -Duser.home="$HOME" -Dfile.encoding=UTF-8 -cp "classes:$1" Guidance "$3"
'''


def compare(work):
    methods = sorted(name for owner, name in inventory(SOURCE) if owner == CLASS)
    writer = SOURCE / 'src/main/java/org/egovframe/rte/bat/item/DefaultItemWriter.java'
    original = writer.read_bytes()
    if original.count(URI.encode()) != 1 or METHOD not in methods:
        raise ValueError('안내 예시 또는 시험 불일치')
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    endpoint = os.getenv('DOCKER_HOST') or subprocess.check_output(
        ['docker', 'context', 'inspect', '-f', '{{.Endpoints.docker.Host}}'], text=True).strip()
    if (not endpoint.startswith('unix://') or not os.getuid() or not os.getgid()
            or not re.fullmatch('sha256:[a-f0-9]{64}', image)):
        raise ValueError('일반 계정·로컬 Docker 소켓·line51 이미지 필요')
    env = dict(os.environ, DOCKER_HOST=endpoint)
    env.pop('DOCKER_CONTEXT', None)
    command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
               '--hostname=localhost', '--user', f'{os.getuid()}:{os.getgid()}', '--read-only', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nodev,nosuid,size=128m,mode=1777']
    for src, dest in [(BASE / 'source51', 'base/source51'), (BASE / 'repo', 'base/repo'), (HERE, 'probe'),
                      (work, 'trial')]:
        command.extend(['--mount', f'type=bind,src={src},dst=/{dest},readonly,bind-recursive=disabled'])
    command.extend(['--entrypoint', '/usr/bin/env', image, '-i', '/bin/bash', '-euc', SCRIPT, 'bash',
                    classpath(), f'/base/source51/{BATCH}/src'])
    results = []
    for example in (URI, PLAIN):
        (work / writer.name).write_bytes(original.replace(URI.encode(), example.encode()))
        trial = subprocess.run([*command, example], env=env, text=True, stdout=subprocess.PIPE)
        if trial.returncode == 1:
            raise AssertionError(f'{example}: 안내문 시험 실패')
        trial.check_returncode()
        passed = sorted(re.findall(r'^PASS (\w+)$', trial.stdout, re.M))
        target, = re.findall(r'^TARGET (true|false)$', trial.stdout, re.M)
        # Windows 드라이브 접두사 밖의 콜론만 판정한다. 전체 경로 유효성 검사가 아니다.
        colon = example.find(':', len(PureWindowsPath(example).drive))
        if passed != methods or (target, colon) != (('false', 4) if example == URI else ('true', -1)):
            raise AssertionError('동일 시험·파일 대상·콜론 위치 대조 실패')
        results.append({'example': example, 'linux_passed': passed, 'linux_expected_target': target == 'true',
                        'windows_non_drive_colon_index': None if colon < 0 else colon})
    return {'platform': 'linux/arm64', 'image': image, 'runs': results}


def main():
    try:
        evidence = diagnostic()
        out = BUILD / 'phase12/15'
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            print(json.dumps({'previous_windows': evidence, 'local': compare(Path(tmp))}, indent=2))
    except subprocess.CalledProcessError as error:
        print(f'Docker 또는 컴파일 오류: {error.returncode}', file=sys.stderr)
        return 2
    except AssertionError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
        print(f'입력 확인 필요: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
