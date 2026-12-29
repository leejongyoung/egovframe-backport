"""보관한 Windows 4.3.2 진단과 별개로 VFS 경로·절대 경로·파일 URI를 격리 비교한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import native_compare, receipt_archive
from verification.runtime.controls.factors import BUILD, COMMIT, CONTROLS, FILE_HASH, FILE_SOURCE, FILES
from verification.runtime.native import run as native, windows


RUN = native_compare.DIAGNOSTIC['id']
ARTIFACT = 'diagnostic-windows-line43-1'
MODULE = FILES.rsplit('.', 1)[0]
METHOD = 'testUserAuthentication'
CASE = f'{FILES}#{METHOD}'
ARMS = ('path', 'absolute', 'uri')
STAGES = ('resolve', 'name', 'create', 'identity', 'authenticator')
ORIGINAL = BUILD / 'phase9/05/original'
ROOTS = [f'Foundation/org.egovframe.rte.fdl.{name}/src/main/java' for name in ('filehandling', 'string', 'logging')]


def diagnostic(path):
    pins = native_compare.sources()
    record = receipt_archive.approved(RUN, '1', pins)
    job = record['jobs'][ARTIFACT]
    _, cases = receipt_archive.read_job(path, record, job, pins['line43'])
    issues = [row for row in cases['issues'] if row['classname'] == FILES and row['name'] == METHOD]
    if (record['commit'] != native_compare.DIAGNOSTIC['sha'] or job['maven_exit'] != 1
            or pins['line43']['commit'] != COMMIT or cases['patches'] != native_compare.patches('line43')
            or cases['diagnostic'][METHOD] != ['resolve'] or len(issues) != 1
            or issues[0]['module'] != MODULE or issues[0]['status'] != 'error' or issues[0]['line'] != 477
            or issues[0]['type'] != 'org.apache.commons.vfs2.FileSystemException'):
        raise ValueError('Windows 진단 사례 또는 시험 입력 불일치')
    return {'run': RUN, 'attempt': 1, 'zip_sha256': job['zip_sha256'], 'maven_exit': job['maven_exit'],
            'stage': 'resolve', **issues[0]}


def sources(archive, source, line):
    source.mkdir()
    with tarfile.open(archive) as tar:
        tar.extractall(source, filter='data')
    test = source / FILE_SOURCE
    if hashlib.sha256(test.read_bytes()).hexdigest() != FILE_HASH['original']:
        raise ValueError('원본 파일 시험 해시 불일치')

    def apply(patch):
        data = (CONTROLS / f'{patch}.patch').read_bytes().replace(b'\r\n', b'\n')
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error',
                        f'--include={FILE_SOURCE}', '-'], cwd=source, input=data, check=True,
                       env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(source.parent)})

    # 진단에서 이 시험 파일을 바꾼 두 패치만 동일하게 적용한다.
    apply('file-home')
    apply('offline-io')
    before = test.read_text(encoding='utf-8')
    call = 'FileObject fo = manager.resolveFile(file.getName().getPath(), opts);'
    if before.splitlines()[line - 1].strip() != call:
        raise ValueError('진단 행과 resolveFile 호출 불일치')
    apply('windows-vfs')
    adjusted = test.read_text(encoding='utf-8')
    prefix, suffix = before.split(call)
    if not adjusted.startswith(prefix) or not adjusted.endswith(suffix[suffix.index('\n    }'):]):
        raise ValueError('대상 시험 밖의 변경')
    helper = test.with_name('VfsControl.java')
    shutil.copyfile(CONTROLS / 'windows-vfs.java', helper)
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (test, helper)}


def terminal(arm, log, code):
    """실패한 동작까지의 연속된 표식만 받는다. 파일 생성과 동일 파일 확인은 다르다."""
    markers = [line.split() for line in log.splitlines() if line.startswith('EGOV_VFS')]
    if not markers or any(len(m) != 3 or m[:2] != ['EGOV_VFS', arm] for m in markers):
        raise ValueError(f'{arm}: VFS 시험 표식 누락·혼합')
    steps = tuple(m[2] for m in markers)
    if steps == STAGES[:len(steps)]:
        stage, status = steps[-1], 'failed'
    elif steps[:-1] == STAGES and steps[-1] in ('passed', 'missing', 'different'):
        stage = 'authenticator'
        status = {'passed': 'passed', 'missing': 'created-without-authenticator',
                  'different': 'different-authenticator'}[steps[-1]]
    else:
        raise ValueError(f'{arm}: VFS 시험 순서 불일치')
    if code != int(status != 'passed'):
        raise ValueError(f'{arm}: VFS 시험과 종료 코드 불일치')
    return {'exit': code, 'stage': stage, 'status': status, 'same_file_verified': stage == 'authenticator'}


def windows_case(report, arm, code):
    xml = ET.parse(report).getroot()
    props = {p.get('name'): p.get('value') for p in xml.findall('properties/property')}
    if (xml.tag != 'testsuite' or xml.get('name') != FILES or xml.get('tests') != '1'
            or xml.get('skipped') != '0' or len(xml.findall('testcase')) != 1
            or not props.get('os.name', '').startswith('Windows ') or props.get('os.arch') != 'amd64'
            or not props.get('java.version', '').startswith('1.8.') or props.get('test') != CASE
            or props.get('vfs.arm') != arm):
        raise ValueError(f'{arm}: Windows 선별 실행 조건 불일치')
    case = xml.find('testcase')
    failures = [node.tag for node in case if node.tag not in ('system-out', 'system-err')]
    if (case.get('classname') != FILES or case.get('name') != METHOD or failures not in ([], ['failure'], ['error'])
            or xml.get('failures') != str(failures.count('failure')) or xml.get('errors') != str(failures.count('error'))
            or code != len(failures) or len(case.findall('system-err')) != 1):
        raise ValueError(f'{arm}: Windows 시험 결과 불일치')
    return terminal(arm, case.findtext('system-err'), code)


def compare_windows(work, archive, line, maven, repo):
    # 호스팅 전용 격리 실행기에 넘긴다. 로컬 Windows에서 직접 JVM을 실행하지 않는다.
    runs = {}
    for arm in ARMS:
        folder = work / arm
        folder.mkdir()
        source = folder / 'work dir'
        hashes = sources(archive, source, line)
        if runs and hashes != inputs:
            raise ValueError('대조군 시험 입력 불일치')
        inputs = hashes
        command = [str(maven), '-o', '-B', '-ntp', '-s', native.SETTINGS, '-gs', native.SETTINGS,
                   f'-Dmaven.repo.local={repo}', '-pl', f'Foundation/{MODULE}', '-am',
                   '-Dsurefire.failIfNoSpecifiedTests=false', f'-Dtest={CASE}', f'-Dvfs.arm={arm}', 'clean', 'test']
        code = windows.run(command, source, native.environment(folder, source), folder / 'maven.log')
        reports = list(source.glob('**/target/surefire-reports/TEST-*.xml'))
        expected = source / 'Foundation' / MODULE / 'target/surefire-reports' / f'TEST-{FILES}.xml'
        if reports != [expected]:
            raise ValueError(f'{arm}: 선별 XML 누락 또는 초과')
        runs[arm] = windows_case(expected, arm, code)
    return {'platform': 'windows/amd64', 'case': CASE, 'inputs': inputs, 'runs': runs}


def classpath():
    reports = ORIGINAL / 'source43/Foundation' / MODULE / 'target/surefire-reports'
    xml = ET.parse(reports / f'TEST-{FILES}.xml')
    entry = xml.find("properties/property[@name='java.class.path']")
    if xml.getroot().get('name') != FILES or entry is None or not entry.get('value'):
        raise ValueError('원본 파일 시험의 클래스 경로 누락')
    entries = entry.get('value').split(':')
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
    "$3" "$4" || exit 2
java -Duser.home="$HOME" -Dvfs.arm="$5" -classpath "/tmp/classes:$1" "$6"
'''


def compare(work, archive, line):
    inputs = sources(archive, work / 'source', line)
    image = (BUILD / 'phase9/12/line43-arm64.iid').read_text().strip()
    if not os.getuid() or not os.getgid() or not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise ValueError('비 root 사용자·그룹 및 로컬 line43 이미지 ID 필요')
    command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
               '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,size=128m,mode=1777']
    for src, dest in [(work / 'source', 'source'), (ORIGINAL / 'maven43', 'repo')]:
        command.extend(['--mount', f'type=bind,src={src},dst=/{dest},readonly'])
    test = Path('/source') / FILE_SOURCE
    command.extend(['--entrypoint', '/usr/bin/env', image, '-i', '/bin/bash', '-c', SCRIPT, 'bash', classpath(),
                    ':'.join(f'/source/{root}' for root in ROOTS), test, test.with_name('VfsControl.java')])
    runs = {}
    for arm in ARMS:
        path = work / f'{arm}.log'
        with path.open('xb') as log:
            status = subprocess.run([*command, arm, f'{MODULE}.VfsControl'], stdout=log,
                                    stderr=subprocess.STDOUT).returncode
        runs[arm] = terminal(arm, path.read_text(encoding='utf-8'), status)
    return {'platform': 'linux/arm64', 'image': image, 'case': CASE, 'inputs': inputs, 'runs': runs}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--diagnostic', type=Path, required=True, help=f'{ARTIFACT}.zip')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--receipt-only', action='store_true', help='과거 Windows ZIP만 대조')
    action.add_argument('--windows', type=Path, nargs=2, metavar=('MVN_CMD', 'REPO'),
                        help='격리 Windows 전용: Maven과 준비된 전용 오프라인 저장소')
    args = parser.parse_args(argv)
    try:
        observed = diagnostic(args.diagnostic)
        result = {'decision': 'HOLD', 'commit': COMMIT, 'windows_diagnostic': observed}
        if args.receipt_only:
            print(json.dumps(result, indent=2))
            return 0
        if args.windows and (os.name != 'nt' or not all(p.is_absolute() for p in args.windows)):
            raise ValueError('격리 Windows의 절대 경로 두 개 필요')
        if not args.windows and os.name == 'nt':
            raise ValueError('Windows에서는 --windows로 격리 실행기 사용')
        parent = BUILD / 'phase13/12'
        parent.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix='vfs-', dir=parent))
        print('실험 폴더:', work.relative_to(BUILD.parent), flush=True)
        archive = work / 'inputs.tar'
        paths = [] if args.windows else ['--', FILE_SOURCE, *ROOTS]
        subprocess.run(['git', '-C', BUILD / 'phase5/runtime/objects.git', 'archive', f'--output={archive}',
                        COMMIT, *paths], check=True)
        if args.windows:
            replay = compare_windows(work, archive, observed['line'], *args.windows)
            result['windows_replay'] = replay
        else:
            replay = compare(work, archive, observed['line'])
            result['local'] = replay
        (work / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        for arm, row in replay['runs'].items():
            print(f'{replay["platform"]} {arm}: {row["stage"]} / {row["status"]} (종료 {row["exit"]})')
        return int(any(row['exit'] for row in replay['runs'].values()))
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, tarfile.TarError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
