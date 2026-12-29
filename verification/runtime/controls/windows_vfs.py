"""Windows 4.3.2 진단을 대조하고, Linux 격리 공간에서 VFS 경로와 URI를 비교한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import native_compare, receipt_archive
from verification.runtime.controls.factors import BUILD, COMMIT, CONTROLS, FILE_HASH, FILE_SOURCE, FILES


RUN = '52477356831'
ARTIFACT = 'diagnostic-windows-line43-1'
MODULE = FILES.rsplit('.', 1)[0]
METHOD = 'testUserAuthentication'
ORIGINAL = BUILD / 'phase9/05/original'
ROOTS = [f'Foundation/org.egovframe.rte.fdl.{name}/src/main/java' for name in ('filehandling', 'string', 'logging')]


def diagnostic(path):
    pins = native_compare.sources()
    record = receipt_archive.approved(RUN, '1', pins)
    job = record['jobs'][ARTIFACT]
    _, cases = receipt_archive.read_job(path, record, job, pins['line43'])
    issues = [row for row in cases['issues'] if row['classname'] == FILES and row['name'] == METHOD]
    if (pins['line43']['commit'] != COMMIT or cases['patches'] != native_compare.patches('line43')
            or cases['diagnostic'][METHOD] != ['resolve'] or len(issues) != 1
            or issues[0]['module'] != MODULE or issues[0]['status'] != 'error'
            or issues[0]['type'] != 'org.apache.commons.vfs2.FileSystemException'):
        raise ValueError('Windows 진단 사례 또는 시험 입력 불일치')
    return {'run': RUN, 'attempt': 1, 'zip_sha256': job['zip_sha256'], 'maven_exit': job['maven_exit'],
            'stage': 'resolve', **issues[0]}


def sources(work, line):
    source = work / 'source'
    source.mkdir()
    archive = work / 'inputs.tar'
    subprocess.run(['git', '-C', BUILD / 'phase5/runtime/objects.git', 'archive', f'--output={archive}',
                    COMMIT, '--', FILE_SOURCE, *ROOTS], check=True)
    with tarfile.open(archive) as tar:
        tar.extractall(source, filter='data')
    test = source / FILE_SOURCE
    if hashlib.sha256(test.read_bytes()).hexdigest() != FILE_HASH['original']:
        raise ValueError('원본 파일 시험 해시 불일치')

    def apply(patch):
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error',
                        f'--include={FILE_SOURCE}', CONTROLS / f'{patch}.patch'], cwd=source, check=True,
                       env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(work)})

    # 진단에서 이 시험 파일을 바꾼 두 패치만 동일하게 적용한다.
    apply('file-home')
    apply('offline-io')
    before = test.read_text(encoding='utf-8')
    call = 'FileObject fo = manager.resolveFile(file.getName().getPath(), opts);'
    if before.splitlines()[line - 1].strip() != call:
        raise ValueError('진단 행과 resolveFile 호출 불일치')
    apply('windows-vfs')
    uri = test.read_text(encoding='utf-8')
    replacement = call.replace('getPath()', 'getURI()')
    if uri.count(replacement) != 1:
        raise ValueError('URI 대조군 호출 불일치')
    # 두 사본의 단언과 행 번호는 같게 두고 resolveFile의 첫 인수만 다르게 한다.
    path = uri.replace(replacement, call)
    prefix, suffix = before.split(call)
    if not path.startswith(prefix + call) or not path.endswith(suffix[suffix.index('\n    }'):]):
        raise ValueError('대상 시험 밖의 변경')
    (work / 'path').mkdir()
    (work / 'path' / test.name).write_text(path, encoding='utf-8')
    return {'path': work / 'path' / test.name, 'uri': test}


def classpath():
    reports = ORIGINAL / 'source43/Foundation' / MODULE / 'target/surefire-reports'
    xml = ET.parse(reports / f'TEST-{FILES}.xml')
    entries = xml.find("properties/property[@name='java.class.path']").get('value').split(':')
    jars = [Path(entry).relative_to(ORIGINAL / 'maven43') for entry in entries if entry.endswith('.jar')]
    if (any('..' in jar.parts or not (ORIGINAL / 'maven43' / jar).is_file() for jar in jars)
            or [jar.name for jar in jars if jar.name.startswith('commons-vfs2-')] != ['commons-vfs2-2.10.0.jar']):
        raise ValueError('원본 파일 시험의 의존성 경로 불일치')
    return ':'.join(f'/repo/{jar}' for jar in jars)


SCRIPT = r'''
set -eu
export PATH=/opt/java/openjdk/bin:/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/home
mkdir "$HOME" '/tmp/work dir' /tmp/classes
cd '/tmp/work dir'
javac -proc:none -encoding UTF-8 -d /tmp/classes -classpath "$1" -sourcepath "$2" \
    /test/FilehandlingServiceTest.java /windows-vfs.java || exit 2
java -Duser.home="$HOME" -classpath "/tmp/classes:$1" VfsControl
'''


def compare(work, tests):
    image = (BUILD / 'phase9/12/line43-arm64.iid').read_text().strip()
    if not os.getuid() or not os.getgid() or not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise ValueError('비 root 사용자·그룹 및 로컬 line43 이미지 ID 필요')
    command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
               '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,size=128m,mode=1777']
    for src, dest in [(work / 'source', 'source'), (ORIGINAL / 'maven43', 'repo'),
                      (CONTROLS / 'windows-vfs.java', 'windows-vfs.java')]:
        command.extend(['--mount', f'type=bind,src={src},dst=/{dest},readonly'])
    args = ['--entrypoint', '/usr/bin/env', image, '-i', '/bin/bash', '-c', SCRIPT, 'bash', classpath(),
            ':'.join(f'/source/{root}' for root in ROOTS)]
    outcomes = {0: 'passed', 1: 'failed', 3: 'created-without-authenticator'}
    runs = {}
    for label, test in tests.items():
        mount = f'type=bind,src={test.parent},dst=/test,readonly'
        with (work / f'{label}.log').open('xb') as log:
            status = subprocess.run([*command, '--mount', mount, *args], stdout=log, stderr=subprocess.STDOUT).returncode
        if status not in outcomes:
            raise ValueError(f'{label}: 컨테이너 실행 오류 {status}')
        runs[label] = {'exit': status, 'status': outcomes[status],
                       'test_sha256': hashlib.sha256(test.read_bytes()).hexdigest()}
    return {'platform': 'linux/arm64', 'image': image, 'case': f'{FILES}#{METHOD}', 'runs': runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--diagnostic', type=Path, required=True, help=f'{ARTIFACT}.zip')
    args = parser.parse_args()
    try:
        observed = diagnostic(args.diagnostic)
        parent = BUILD / 'phase12/11'
        parent.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix='vfs-', dir=parent))
        print('실험 폴더:', work.relative_to(BUILD.parent), flush=True)
        local = compare(work, sources(work, observed['line']))
        result = {'decision': 'HOLD', 'commit': COMMIT, 'windows_diagnostic': observed, 'local': local}
        (work / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        for label, row in local['runs'].items():
            print(f'Linux {label}: {row["status"]} (종료 {row["exit"]})')
        return int(any(row['exit'] for row in local['runs'].values()))
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
