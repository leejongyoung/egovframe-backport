"""Windows 기록과 별개로 Linux 격리 환경 또는 Windows x64에서 Batch 파일 대상을 대조한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from tools import native_compare, provenance, receipt_archive
from verification.runtime.controls.windows_batch import BATCH, MODULE, inventory

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[3] / 'build'
BASE = BUILD / 'phase8/05'
SOURCE = BASE / 'source51' / BATCH
CLASS = 'org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest'
METHOD = 'writerDelimitedFileGuidance'
OUT = BUILD / 'phase15/19'
SHARE = '\\\\127.0.0.1\\egov-batch\\'
IMAGE = BUILD / 'phase9/12/line51-arm64.iid'
URI = 'file:./inputs/csvData.csv'
PLAIN = URI.removeprefix('file:')


def history():
    pins = native_compare.sources()
    results = {}
    for variant, pin in {**native_compare.RUNS, 'diagnostic': native_compare.DIAGNOSTIC}.items():
        record = receipt_archive.approved(pin['id'], pin['attempt'], pins)
        folder = 'phase10/hosted-M3p5dBem' if variant == 'original' else 'phase11/hosted-NO5kPZz7'
        name = f'{variant}-windows-line51-{pin["attempt"]}'
        job = record['jobs'][name]
        summary, cases = receipt_archive.read_job(
            BUILD / folder / pin['id'] / f'{name}.zip', record, job, pins['line51'])
        row = summary['projects'][MODULE]
        diagnostic = variant == 'diagnostic'
        if record['commit'] != pin['sha'] or (row['xml'], row['tests'], row['failures'], row['errors'],
                                              row['skipped']) != (48, 171, int(not diagnostic), 1, 0):
            raise ValueError('Windows Batch 실행·집계 불일치')
        issues = None
        if cases is not None:
            if diagnostic and cases.pop('diagnostic') != {METHOD: ['invalid-path', 'filesystem-resource', 'drive-colon']}:
                raise ValueError('Windows 안내문 표식 불일치')
            native_compare.check_cases(cases, summary['projects'], 'windows', 'line51',
                                       native_compare.patches('line51', diagnostic='windows' if diagnostic else None))
            issues = [i for i in cases['issues'] if i['module'] == MODULE]
            issue, = [i for i in issues if (i['classname'], i['name']) == (CLASS, METHOD)]
            expected = (('error', 'java.nio.file.InvalidPathException', 41) if diagnostic else
                        ('failure', 'org.opentest4j.AssertionFailedError', 105))
            if (issue['status'], issue['type'], issue['line']) != expected:
                raise ValueError('Windows 안내문 진단 불일치')
        results[variant] = dict(run=pin['id'], attempt=pin['attempt'], zip_sha256=job['zip_sha256'],
                                batch=row, issues=issues)
    return results


def classpath():
    report = ET.parse(SOURCE / f'target/surefire-reports/TEST-{CLASS}.xml')
    prop, = report.findall("properties/property[@name='java.class.path']")
    # 보존한 macOS XML의 절대 경로를 Windows에서도 같은 자료 묶음 기준으로 옮긴다.
    first, second, *entries = map(PurePosixPath, prop.attrib['value'].split(':'))
    source = PurePosixPath('source51', BATCH.as_posix(), 'target')
    root = first.parents[len(source.parts)]
    if first != root / source / 'test-classes' or second != root / source / 'classes' or not entries:
        raise ValueError('보존한 Batch 클래스 경로 불일치')
    jars = [Path(entry.relative_to(root)) for entry in entries]
    # 시험 실행기만 추가한다. 이전 Batch classes/test-classes는 재사용하지 않는다.
    jars.append(Path('repo/org/junit/platform/junit-platform-launcher/1.12.2/junit-platform-launcher-1.12.2.jar'))
    if any(jar.suffix != '.jar' or jar.parts[0] not in {'repo', 'source51'} or '..' in jar.parts
           or not (BASE / jar).is_file() or not (BASE / jar).resolve().is_relative_to(BASE) for jar in jars):
        raise ValueError('보존한 Batch 의존성 경로 불일치')
    return jars


SCRIPT = '''
export PATH=/opt/java/openjdk/bin:/usr/bin:/bin HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul
mkdir "$HOME" /tmp/classes
cd /tmp
javac -encoding UTF-8 -proc:none -d classes -cp "$1" -sourcepath "$2/main/java" \
    /trial/DefaultItemWriter.java "$2/test/java/org/egovframe/rte/bat/item/DefaultItemGuidanceKeyTest.java" \
    /probe/Guidance.java || exit 2
mkdir files
cd files
java -Duser.home="$HOME" -Djava.io.tmpdir=/tmp -Dfile.encoding=UTF-8 -cp "/tmp/classes:$1" Guidance linux "$3"
'''


def docker(work, jars):
    image = IMAGE.read_text().strip()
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
                    ':'.join(f'/base/{jar}' for jar in jars), f'/base/source51/{BATCH}/src'])
    return image, lambda example: subprocess.run([*command, example], env=env, text=True, stdout=subprocess.PIPE)


def require_windows():
    if (sys.platform != 'win32' or os.name != 'nt' or platform.machine().lower() not in ('amd64', 'x86_64')
            or not os.environ.get('JAVA_HOME') or OUT.drive.startswith('\\\\')):
        raise ValueError('로컬 Windows x64·JAVA_HOME(JDK 17) 필요')
    from ctypes import windll
    for path in (OUT, Path(os.environ['JAVA_HOME'])):
        if (not path.is_absolute() or path.drive.startswith('\\\\')
                or windll.kernel32.GetDriveTypeW(path.anchor) != 3):  # DRIVE_FIXED
            raise ValueError('작업 경로와 JDK는 로컬 고정 드라이브 필요')


def windows(work, jars, loopback):
    jdk = Path(os.environ['JAVA_HOME']) / 'bin'
    env = {k: os.environ[k] for k in ('SystemRoot', 'PATH')}
    env.update(TEMP=str(work), TMP=str(work), USERPROFILE=str(work), TZ='Asia/Seoul')
    cp = os.pathsep.join(str(BASE / jar) for jar in jars)
    test = SOURCE / 'src/test/java' / (CLASS.replace('.', '/') + '.java')

    def trial(example):
        directory = work / ('original' if example == URI else 'plain')
        directory.mkdir()
        subprocess.run([jdk / 'javac.exe', '-encoding', 'UTF-8', '-proc:none', '-d', 'classes', '-cp', cp,
                        '-sourcepath', SOURCE / 'src/main/java', work / 'DefaultItemWriter.java', test,
                        HERE / 'Guidance.java'], env=env, cwd=directory, check=True)
        shared = loopback and example == PLAIN
        base = OUT / 'readback' if shared else directory
        if base.resolve() != base or not base.is_dir():
            raise ValueError('로컬 읽기 대조 폴더 필요')
        with tempfile.TemporaryDirectory(dir=base) as scratch:
            files = Path(scratch) / 'files'
            files.mkdir()
            return subprocess.run([jdk / 'java.exe', f'-Duser.home={work}', f'-Djava.io.tmpdir={scratch}',
                                   '-Dfile.encoding=UTF-8', '-cp', str(directory / 'classes') + ';' + cp,
                                   'Guidance', 'windows', example, *(['loopback'] if shared else [])],
                                  env=env, cwd=files, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    return None, trial


def check_run(run, methods, example, native, loopback):
    if loopback and not native:
        raise ValueError('UNC 실행 환경 불일치')
    negative = native and example == URI
    if (run['example'] != example or run['passed'] != [m for m in methods if not negative or m != METHOD]
            or run['failed'] != ([METHOD + ':105'] if negative else [])):
        raise AssertionError('안내문 시험·행 불일치')
    if example == URI:
        paths = ['guidance-uri invalid-colon:4' if native else 'guidance-uri relative']
        targets = {} if native else {'uri': URI}
    else:
        paths = [
            'absolute-uri invalid-colon:4' if native else 'absolute-uri relative',
            'drive absolute' if native else 'drive relative',
            'drive-relative relative',
            'unc unc' if native else 'unc relative',
            'parent relative',
            'drive-uri invalid-colon:4' if native else 'drive-uri relative',
            'extra-colon invalid-colon:11' if native else 'extra-colon relative',
        ]
        targets = {'plain': 'inputs/csvData.csv',
                   'backslash': 'inputs/other.csv' if native else r'.\inputs\other.csv',
                   'korean': '입력/자료.csv', 'space': 'input files/data file.csv',
                   'mixed': '한 글/data file.csv'}
        if loopback:
            targets['unc-loopback'] = targets['mixed']
        targets['decoded-uri'] = 'URI 경로/a+b %20.csv'
    if run['path_matrix'] != paths:
        raise AssertionError('경로 종류·예외 위치 불일치')
    data = b'sample,17\r\n' if native else b'sample,17\n'
    digest = hashlib.sha256(data).hexdigest()
    expected = [dict(case=case, source=SHARE if case == 'unc-loopback' else 'local',
                     target=target, hex=data.hex(), sha256=digest,
                     renamed=target + '.renamed', renamed_sha256=digest, cleanup='removed')
                for case, target in targets.items()]
    if run['readback'] != expected:
        raise AssertionError('닫은 뒤 파일 대상·읽기 경로·내용·이름 변경·정리 불일치')


def outcomes(output, methods, example, native, loopback=False):
    readback = []
    for line in re.findall(r'^READ (.*)$', output, re.M):
        case, source, target, data, digest, renamed, moved_digest, cleanup = line.split(' ')
        readback.append(dict(case=case, source=source, target=bytes.fromhex(target).decode(),
                             hex=data, sha256=digest, renamed=bytes.fromhex(renamed).decode(),
                             renamed_sha256=moved_digest, cleanup=cleanup))
    run = dict(example=example, passed=sorted(re.findall(r'^PASS (\w+)$', output, re.M)),
               failed=re.findall(r'^FAIL (.*)$', output, re.M), readback=readback,
               path_matrix=re.findall(r'^PATH (.*)$', output, re.M))
    check_run(run, methods, example, native, loopback)
    return run


def guidance_methods():
    return sorted(name for owner, name in inventory(SOURCE) if owner == CLASS)


def compare(work, native, loopback):
    methods = guidance_methods()
    writer = SOURCE / 'src/main/java/org/egovframe/rte/bat/item/DefaultItemWriter.java'
    original = writer.read_bytes()
    if original.count(URI.encode()) != 1 or METHOD not in methods:
        raise ValueError('안내 예시 또는 시험 불일치')
    jars = classpath()
    image, execute = windows(work, jars, loopback) if native else docker(work, jars)
    results = []
    for example in (URI, PLAIN):
        (work / writer.name).write_bytes(original.replace(URI.encode(), example.encode()))
        trial = execute(example)
        if trial.returncode == 1:
            raise AssertionError(f'{example}: 안내문 시험 실패')
        trial.check_returncode()
        results.append(outcomes(trial.stdout, methods, example, native, loopback))
    return dict(platform='windows/x64' if native else 'linux/arm64', image=image, runs=results,
                unc_readback='loopback' if loopback else 'not-run')


def check_report(report, previous, methods, require_unc):
    if report['decision'] != 'HOLD' or provenance.encode(report['previous_windows']) != provenance.encode(previous):
        raise ValueError('과거 Windows 근거·판정 불일치')
    local = report['local']
    if not isinstance(local, dict) or local['platform'] not in ('windows/x64', 'linux/arm64'):
        raise ValueError('실행한 대조 결과 필요')
    native = local['platform'] == 'windows/x64'
    if local['image'] != (None if native else IMAGE.read_text().strip()):
        raise ValueError('실행 이미지 불일치')
    if local['unc_readback'] not in (('loopback', 'not-run') if native else ('not-run',)):
        raise ValueError('UNC 실행 환경 불일치')
    loopback = local['unc_readback'] == 'loopback'
    for run, example in zip(local['runs'], (URI, PLAIN), strict=True):
        check_run(run, methods, example, native, loopback)
    if require_unc and not loopback:
        raise AssertionError('Windows 로컬 공유 읽기 미실행')
    return dict(decision='HOLD', checked_report=local['platform'], unc_readback=local['unc_readback'],
                readbacks=sum(len(run['readback']) for run in local['runs']))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--history-only', action='store_true')
    modes.add_argument('--native-windows', action='store_true')
    modes.add_argument('--compare', type=Path, metavar='JSON', help='저장한 결과를 실행 없이 다시 대조')
    parser.add_argument('--loopback-unc', action='store_true', help='Windows의 기존 로컬 전용 공유에서 이름 변경 전후 읽기')
    parser.add_argument('--require-unc', action='store_true', help='저장한 결과에 Windows UNC 읽기·정리 확인 요구')
    args = parser.parse_args(argv)
    if args.loopback_unc and not args.native_windows:
        parser.error('--loopback-unc에는 --native-windows 필요')
    if args.require_unc and not args.compare:
        parser.error('--require-unc에는 --compare 필요')
    try:
        if args.native_windows:
            require_windows()
        elif not args.history_only and not args.compare and os.name != 'posix':
            raise ValueError('Windows에서는 --native-windows 필요')
        result = dict(decision='HOLD', previous_windows=history(), local=None)
        if args.compare:
            result = check_report(native_compare.read_object(args.compare), result['previous_windows'],
                                  guidance_methods(), args.require_unc)
        elif not args.history_only:
            if OUT.resolve() != OUT:
                raise ValueError('격리 폴더 경로 불일치')
            OUT.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=OUT) as tmp:
                result['local'] = compare(Path(tmp), args.native_windows, args.loopback_unc)
        print(json.dumps(result, indent=2))
    except subprocess.CalledProcessError as error:
        print(f'Docker 또는 컴파일 오류: {error.returncode}', file=sys.stderr)
        return 2
    except AssertionError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, IndexError, ET.ParseError, zipfile.BadZipFile) as error:
        print(f'입력 확인 필요: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
