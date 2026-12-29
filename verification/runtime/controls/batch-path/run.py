"""Windows 기록과 별개로 Linux 격리 환경 또는 Windows x64에서 Batch 파일 대상을 대조한다."""

import argparse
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

from tools import native_compare, receipt_archive
from verification.runtime.controls.windows_batch import BATCH, MODULE, inventory

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[3] / 'build'
BASE = BUILD / 'phase8/05'
SOURCE = BASE / 'source51' / BATCH
CLASS = 'org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest'
METHOD = 'writerDelimitedFileGuidance'
OUT = BUILD / 'phase13/14'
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
                    ':'.join(f'/base/{jar}' for jar in jars), f'/base/source51/{BATCH}/src'])
    return image, lambda example: subprocess.run([*command, example], env=env, text=True, stdout=subprocess.PIPE)


def require_windows():
    if (sys.platform != 'win32' or os.name != 'nt' or platform.machine().lower() not in ('amd64', 'x86_64')
            or not os.environ.get('JAVA_HOME') or OUT.drive.startswith('\\\\')):
        raise ValueError('로컬 Windows x64·JAVA_HOME(JDK 17) 필요')


def windows(work, jars):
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
        files = directory / 'files'
        files.mkdir()
        return subprocess.run([jdk / 'java.exe', f'-Duser.home={work}', f'-Djava.io.tmpdir={directory}',
                               '-Dfile.encoding=UTF-8', '-cp', '../classes;' + cp, 'Guidance', 'windows', example],
                              env=env, cwd=files, stdout=subprocess.PIPE, text=True, encoding='utf-8')
    return None, trial


def outcomes(output, methods, example, native):
    negative = native and example == URI
    passed = sorted(re.findall(r'^PASS (\w+)$', output, re.M))
    failed = re.findall(r'^FAIL (.*)$', output, re.M)
    writes = re.findall(r'^WRITE (.*)$', output, re.M)
    matrix = output.splitlines().count('MATRIX OK')
    if (passed != [m for m in methods if not negative or m != METHOD]
            or failed != ([METHOD + ':105'] if negative else [])
            or writes != ([] if negative else ['uri'] if example == URI else ['plain', 'backslash', 'space'])
            or matrix != int(example == PLAIN)):
        raise AssertionError('동일 시험·파일 대상 대조 실패')
    return dict(example=example, passed=passed, failed=failed, readback=writes, path_matrix=bool(matrix))


def compare(work, native):
    methods = sorted(name for owner, name in inventory(SOURCE) if owner == CLASS)
    writer = SOURCE / 'src/main/java/org/egovframe/rte/bat/item/DefaultItemWriter.java'
    original = writer.read_bytes()
    if original.count(URI.encode()) != 1 or METHOD not in methods:
        raise ValueError('안내 예시 또는 시험 불일치')
    image, execute = (windows if native else docker)(work, classpath())
    results = []
    for example in (URI, PLAIN):
        (work / writer.name).write_bytes(original.replace(URI.encode(), example.encode()))
        trial = execute(example)
        if trial.returncode == 1:
            raise AssertionError(f'{example}: 안내문 시험 실패')
        trial.check_returncode()
        results.append(outcomes(trial.stdout, methods, example, native))
    return {'platform': 'windows/x64' if native else 'linux/arm64', 'image': image, 'runs': results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--history-only', action='store_true')
    modes.add_argument('--native-windows', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.native_windows:
            require_windows()
        elif not args.history_only and os.name != 'posix':
            raise ValueError('Windows에서는 --native-windows 필요')
        result = dict(decision='HOLD', previous_windows=history(), local=None)
        if not args.history_only:
            if OUT.resolve() != OUT:
                raise ValueError('격리 폴더 경로 불일치')
            OUT.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=OUT) as tmp:
                result['local'] = compare(Path(tmp), args.native_windows)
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
