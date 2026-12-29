"""보관한 Windows 4.3.2 진단과 별개로 VFS 경로·절대 경로·파일 URI를 격리 비교한다."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import subprocess
import tarfile
import tempfile
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import native_compare, receipt_archive, repeat_build
from verification.maven.setup import VERSION as MAVEN
from verification.runtime.controls.factors import BUILD, COMMIT, CONTROLS, FILE_HASH, FILE_SOURCE, FILES
from verification.runtime.native import run as native, windows


RUN = native_compare.DIAGNOSTIC['id']
ARTIFACT = 'diagnostic-windows-line43-1'
MODULE = FILES.rsplit('.', 1)[0]
METHOD = 'testUserAuthentication'
CASE = f'{FILES}#{METHOD}'
ARMS = ('path', 'absolute', 'uri')
FORMS = ('native-file', 'absolute-name', 'vfs-uri', 'escaped-uri')
ROUNDTRIP = 'roundtrip/한글 자료/원본 #50%.txt'
PAYLOAD = ('한글 원본\n' + '\n'.join(FORMS) + '\n').encode('utf-8')
CREATED = 'testfolder/file1.txt'
LOCAL_MODULE = PurePosixPath('/tmp/work dir')
VFS_JAR = Path('org/apache/commons/commons-vfs2/2.10.0/commons-vfs2-2.10.0.jar')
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
    return {'run': RUN, 'attempt': 1, 'case': CASE, 'zip_sha256': job['zip_sha256'], 'maven_exit': job['maven_exit'],
            'stage': 'resolve', **issues[0]}


def prepare_test(source, line):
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


def file_marker(module, relative, data):
    # java.io.File.toURI()는 드라이브 앞에 / 하나를 쓰고 authority를 두지 않는다.
    path = (module / relative).as_posix()
    uri = 'file:/' + quote(path.lstrip('/'), safe='/:')
    return f'file={uri},{base64.b64encode(data).decode("ascii")}'


def identity(relative, data):
    return {'path': relative, 'uri_path': quote(relative), 'bytes': len(data),
            'sha256': hashlib.sha256(data).hexdigest()}


def terminal(arm, log, code, *, module=LOCAL_MODULE):
    """실패한 동작까지의 연속된 표식만 받는다. 파일 생성과 동일 파일 확인은 다르다."""
    markers = [line.split() for line in log.splitlines() if 'EGOV_VFS' in line]
    if arm not in ARMS or not markers or any(len(m) != 3 or m[:2] != ['EGOV_VFS', arm] for m in markers):
        raise ValueError(f'{arm}: VFS 시험 표식 누락·혼합')
    steps = tuple(m[2] for m in markers)
    prefix = 'windows' if isinstance(module, PureWindowsPath) else f'case={CASE}'
    if steps[0] != prefix or len(steps) == 1:
        raise ValueError(f'{arm}: Windows 드라이브·URI 또는 JUnit 사례 대조 누락')
    steps = steps[1:]
    roundtrip = file_marker(module, ROUNDTRIP, PAYLOAD)
    created = file_marker(module, CREATED, b'')
    stages = ('seed', *FORMS, roundtrip, 'resolve', 'name', 'create', 'identity', created, 'authenticator')
    if steps == stages[:len(steps)] and steps[-1] not in (roundtrip, created):
        stage, status = steps[-1], 'failed'
    elif steps[:-1] == stages and steps[-1] in ('passed', 'missing', 'different'):
        stage = 'authenticator'
        status = {'passed': 'passed', 'missing': 'created-without-authenticator',
                  'different': 'different-authenticator'}[steps[-1]]
    else:
        raise ValueError(f'{arm}: VFS 시험 순서 불일치')
    if code != int(status != 'passed'):
        raise ValueError(f'{arm}: VFS 시험과 종료 코드 불일치')
    files = {}
    if roundtrip in steps:
        files['roundtrip'] = dict(identity(ROUNDTRIP, PAYLOAD), forms=list(FORMS))
    if created in steps:
        files['created'] = identity(CREATED, b'')
    return {'case': CASE, 'exit': code, 'stage': stage, 'status': status,
            'same_file_verified': 'created' in files, 'files': files}


def windows_case(report, arm, code, module, repo):
    xml = ET.parse(report).getroot()
    entries = xml.findall('properties/property')
    props = {p.get('name'): p.get('value', '') for p in entries}
    jars = [PureWindowsPath(p) for p in props.get('java.class.path', '').split(';')
            if PureWindowsPath(p).name.lower().startswith('commons-vfs2-')]
    if (xml.tag != 'testsuite' or xml.get('name') != FILES or xml.get('tests') != '1'
            or xml.get('skipped') != '0' or len(xml.findall('testcase')) != 1
            or len(xml.findall('properties')) != 1 or len(entries) != len(props)
            or not props.get('os.name', '').startswith('Windows ') or props.get('os.arch') != 'amd64'
            or not re.fullmatch(r'1\.8\.0_[0-9]+', props.get('java.version', ''))
            or props.get('java.vendor') not in ('Temurin', 'Eclipse Adoptium')
            or props.get('test') != CASE or props.get('vfs.arm') != arm
            or PureWindowsPath(props.get('user.dir', '')) != module
            or PureWindowsPath(props.get('maven.repo.local', '')) != repo or jars != [repo / VFS_JAR]):
        raise ValueError(f'{arm}: Windows 선별 실행 조건 불일치')
    case = xml.find('testcase')
    failures = [node.tag for node in case if node.tag not in ('system-out', 'system-err')]
    if (case.get('classname') != FILES or case.get('name') != METHOD or failures not in ([], ['failure'], ['error'])
            or xml.get('failures') != str(failures.count('failure')) or xml.get('errors') != str(failures.count('error'))
            or code != len(failures) or len(case.findall('system-err')) != 1):
        raise ValueError(f'{arm}: Windows 시험 결과 불일치')
    row = terminal(arm, case.findtext('system-err'), code, module=module)
    if failures:
        issue = case.find(failures[0])
        kind = issue.get('type', '')
        if (not re.fullmatch(r'[\w.$]+', kind, re.ASCII)
                or f'{FILES}.{METHOD}(FilehandlingServiceTest.java:' not in (issue.text or '')):
            raise ValueError(f'{arm}: 대상 메서드 예외 근거 누락')
        if row['status'] in ('created-without-authenticator', 'different-authenticator') and (
                issue.tag != 'failure' or kind != 'java.lang.AssertionError'
                or issue.get('message') != 'authenticator not retained'):
            raise ValueError(f'{arm}: 인증 객체 단언과 실패 유형 불일치')
        row.update(issue=issue.tag, type=kind)
    return dict(row, java=props['java.version'], drive_uri_verified=True)


def windows_revision(base):
    pin = native_compare.sources()['line43']
    revision = json.loads((base / 'revision.json').read_bytes())
    run, attempt, sha = (os.environ[key] for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_SHA'))
    expected = dict(pin, LINE='line43', RUNNER_OS='Windows', RUNNER_ARCH='X64',
                    GITHUB_REPOSITORY=native_compare.REPOSITORY, GITHUB_RUN_ID=run,
                    GITHUB_RUN_ATTEMPT=attempt, GITHUB_SHA=sha)
    if (revision != expected or any(os.environ.get(k) != expected[k] for k in (
            'LINE', 'RUNNER_OS', 'RUNNER_ARCH', 'GITHUB_REPOSITORY'))
            or not re.fullmatch('[1-9][0-9]*', run) or not re.fullmatch('[1-9][0-9]*', attempt)
            or not re.fullmatch('[0-9a-f]{40}', sha) or (run, attempt) == (RUN, '1')):
        raise ValueError('현재 Windows line43 실행·시도와 리비전 불일치')
    return revision


def windows_log(text, code):
    versions = re.findall(r'^Apache Maven (\S+)', text, re.M)
    builds = re.findall(r'^\[INFO\] BUILD (SUCCESS|FAILURE)\s*$', text, re.M)
    if versions != [MAVEN] or code not in (0, 1) or builds != ['SUCCESS' if code == 0 else 'FAILURE']:
        raise ValueError('Windows Maven 버전·빌드 결과 불일치')


def compare_windows(line, maven, cache):
    if (os.name != 'nt' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or os.environ.get('GITHUB_ACTIONS') != 'true'):
        raise ValueError('격리된 호스팅 Windows 전용')
    base = Path(os.environ['BASE']).resolve(strict=True)
    if (base.parent != Path(Path(os.environ['RUNNER_TEMP']).anchor) or not base.name.startswith('rt-')
            or maven != base / 'maven/bin/mvn.cmd' or cache != base / 'work/repo'
            or maven.resolve(strict=True) != maven or cache.resolve(strict=True) != cache):
        raise ValueError('전용 BASE의 Maven과 오프라인 저장소 필요')
    revision = windows_revision(base)
    archive = base / 'runtime.tar'
    if repeat_build.sha256(archive) != revision['archive_sha256']:
        raise ValueError('Windows 원본 아카이브 불일치')
    pin, files = repeat_build.git_source('line43', base / 'objects.git')
    if any(revision[k] != v for k, v in pin.items()):
        raise ValueError('Windows Git 원본 불일치')
    native.check_providers('line43', cache)
    jar_hash = repeat_build.sha256(cache / VFS_JAR)
    runs = {}
    for arm in ARMS:
        folder = Path(tempfile.mkdtemp(prefix='vfs-', dir=base))
        source, log = folder / 'work dir', folder / 'maven.log'
        repeat_build.extract(archive, source, files)
        hashes = prepare_test(source, line)
        if runs and hashes != inputs:
            raise ValueError('대조군 시험 입력 불일치')
        inputs = hashes
        with tempfile.TemporaryDirectory(dir=folder) as directory:
            repo = Path(directory) / 'repo'
            shutil.copytree(cache, repo)
            command = [str(maven), '-o', '-B', '-V', '-ntp', '-Dstyle.color=never',
                       '-s', native.SETTINGS, '-gs', native.SETTINGS, f'-Dmaven.repo.local={repo}',
                       '-pl', f'Foundation/{MODULE}', '-am', '-Dsurefire.failIfNoSpecifiedTests=false',
                       f'-Dtest={CASE}', f'-Dvfs.arm={arm}', 'clean', 'test']
            code = windows.run(command, source, native.environment(folder, source), log)
            windows_log(native.read_log(log), code)
            module = source / 'Foundation' / MODULE
            expected = module / 'target/surefire-reports' / f'TEST-{FILES}.xml'
            if list(source.glob('**/target/surefire-reports/TEST-*.xml')) != [expected]:
                raise ValueError(f'{arm}: 선별 XML 누락 또는 초과')
            row = windows_case(expected, arm, code, module, repo)
            for proof in row['files'].values():
                target = module / proof['path']
                if (target.is_symlink() or not target.is_file() or target.stat().st_size != proof['bytes']
                        or repeat_build.sha256(target) != proof['sha256']):
                    raise ValueError(f'{arm}: 동일성 확인 후 파일 누락·내용 불일치')
            if repeat_build.sha256(repo / VFS_JAR) != jar_hash:
                raise ValueError(f'{arm}: VFS 의존성 변경')
            runs[arm] = dict(row, xml_sha256=repeat_build.sha256(expected), log_sha256=repeat_build.sha256(log))
    if len({row['java'] for row in runs.values()}) != 1:
        raise ValueError('Windows JDK 버전 불일치')
    return {'platform': 'windows/amd64', 'case': CASE, 'inputs': inputs, 'revision': revision,
            'maven': MAVEN, 'commons_vfs2_sha256': jar_hash, 'runs': runs}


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
    source = work / 'source'
    source.mkdir()
    with tarfile.open(archive) as tar:
        tar.extractall(source, filter='data')
    inputs = prepare_test(source, line)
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
        runs[arm] = dict(terminal(arm, path.read_text(encoding='utf-8'), status), log_sha256=repeat_build.sha256(path))
    return {'platform': 'linux/arm64', 'image': image, 'case': CASE, 'inputs': inputs,
            'commons_vfs2_sha256': repeat_build.sha256(ORIGINAL / 'maven43' / VFS_JAR), 'runs': runs}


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
        result = {'decision': 'HOLD', 'commit': COMMIT, 'windows_diagnostic': observed, 'new_windows_runs': 0}
        if args.receipt_only:
            print(json.dumps(result, indent=2))
            return 0
        if args.windows and (os.name != 'nt' or not all(p.is_absolute() for p in args.windows)):
            raise ValueError('격리 Windows의 절대 경로 두 개 필요')
        if not args.windows and os.name == 'nt':
            raise ValueError('Windows에서는 --windows로 격리 실행기 사용')
        parent = BUILD / 'phase15/18'
        parent.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix='vfs-', dir=parent))
        print('실험 폴더:', work.relative_to(BUILD.parent), flush=True)
        if args.windows:
            replay = compare_windows(observed['line'], *args.windows)
            result['windows_replay'] = replay
            result['new_windows_runs'] = len(replay['runs'])
        else:
            archive = work / 'inputs.tar'
            subprocess.run(['git', '-C', BUILD / 'phase5/runtime/objects.git', 'archive', f'--output={archive}',
                            COMMIT, '--', FILE_SOURCE, *ROOTS], check=True)
            replay = compare(work, archive, observed['line'])
            result['local'] = replay
        (work / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        for arm, row in replay['runs'].items():
            forms = len(row['files'].get('roundtrip', {}).get('forms', ()))
            print(f'{replay["platform"]} {arm}: 왕복 {forms}/{len(FORMS)} 확인, '
                  f'{row["stage"]} / {row["status"]} (종료 {row["exit"]})')
        return int(any(row['exit'] for row in replay['runs'].values()))
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, tarfile.TarError,
            native.RunnerError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
