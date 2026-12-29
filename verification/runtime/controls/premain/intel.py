"""보관 사본과 분리한 로컬 macOS 15 Intel 대조군·진단군 시험."""

from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import shlex
import signal
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from tools import excel_coverage, native_compare, repeat_build
from verification.runtime.native import cases, macos, run


JACOCO = 'org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar'
MOCKITO = 'org/mockito/mockito-core/5.24.0/mockito-core-5.24.0.jar'
MOCKITO_SHA256 = '97a1f835ad84075255aa37809e4379eff541273c02c6201cbad49bd5950932cd'


class ReplayError(Exception):
    """시험에 앞서 확인할 로컬 실행 조건."""


def require_intel(version, machine, brand, translated):
    if (not version.startswith('15.') or machine != 'x86_64' or not brand.startswith('Intel')
            or translated not in ('', '0')):
        raise ReplayError('macOS 15 Intel 실기가 필요합니다. arm64·Rosetta는 대체할 수 없습니다.')


def environment():
    if platform.system() != 'Darwin' or os.environ.get('GITHUB_ACTIONS'):
        raise ReplayError('로컬 macOS 15 Intel에서만 실행하세요.')

    def sysctl(key):
        return subprocess.check_output(['/usr/sbin/sysctl', '-in', key], text=True).strip()

    version, cpu = platform.mac_ver()[0], sysctl('machdep.cpu.brand_string')
    require_intel(version, platform.machine(), cpu, sysctl('sysctl.proc_translated'))
    java = Path(os.environ.get('JAVA_HOME', '')).resolve()
    mvn = Path(os.environ.get('MVN', '')).resolve()
    if (not (java / 'bin/javac').is_file() or not mvn.is_file() or mvn.name != 'mvn'
            or not (mvn.parent.parent / 'lib/maven-core-3.9.16.jar').is_file()):
        raise ReplayError('JAVA_HOME에 JDK 17, MVN에 Maven 3.9.16의 bin/mvn을 지정하세요.')
    release = dict(line.split('=', 1) for line in (java / 'release').read_text().splitlines() if '=' in line)
    runtime = release['JAVA_VERSION'].strip('"')
    if not runtime.startswith('17.') or release['OS_ARCH'].strip('"') != 'x86_64':
        raise ReplayError('Intel용 JDK 17이 필요합니다.')
    return java, mvn, dict(macos=version, cpu=cpu, machine='x86_64', java=runtime, maven='3.9.16')


def execute(source, repo, java, mvn, modules):
    work = source.parent
    home, tmp = work / 'home', work / 'tmp'
    home.mkdir()
    tmp.mkdir()
    env = dict(JAVA_HOME=str(java), PATH=f'{java}/bin:/usr/bin:/bin', HOME=str(home), TMPDIR=str(tmp),
               LANG='en_US.UTF-8', LC_ALL='en_US.UTF-8', TZ='Asia/Seoul', MAVEN_SKIP_RC='1',
               JAVA_TOOL_OPTIONS=(f'"-Duser.home={home}" "-Djava.io.tmpdir={tmp}" -Dfile.encoding=UTF-8 '
                                  '-Duser.language=en -Duser.country=US -Duser.timezone=Asia/Seoul'))
    # 호스팅 환경 변수를 만들지 않는다. 기존 캐시는 읽기 전용으로 두고 시험 사본만 쓰게 한다.
    command = ['/usr/bin/sandbox-exec']
    for key, path in (('SOURCE', source), ('HOME', home), ('TMPDIR', tmp), ('REPO', tmp)):
        command.extend(['-D', f'{key}={path}'])
    command.extend(['-p', macos._PROFILE, str(mvn), '-B', '-ntp', '-o', '-X', '-Dstyle.color=never',
                    '-s', run.SETTINGS, '-gs', run.SETTINGS,
                    f'-Dmaven.repo.local={repo}', '-fae', '-pl', ','.join(modules), '-am', 'clean', 'test'])
    with (work / 'maven.log').open('x+', encoding='utf-8') as log, subprocess.Popen(
            command, cwd=source, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            code = process.wait(timeout=300)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raise ReplayError('선별 reactor가 300초 안에 끝나지 않았습니다.') from None
        log.seek(0)
        # argLine 속성이 아닌 Surefire의 포크 명령만 읽고 원문은 임시 사본과 함께 삭제한다.
        commands = [line.partition('Forking command line: ')[2] for line in log if 'Forking command line: ' in line]
    return code, commands


def startup(commands, destination, repo, diagnostic):
    forks = [cmd for cmd in commands if f'=destfile={destination}' in cmd]
    if len(forks) != 1:
        raise ValueError('모듈별 JaCoCo 포크 누락·중복')
    agents = [arg for arg in shlex.split(forks[0]) if arg.startswith('-javaagent:')]
    expected = [f'-javaagent:{repo / JACOCO}=destfile={destination}']
    if diagnostic:
        expected.append(f'-javaagent:{repo / MOCKITO}')
    if agents != expected:
        raise ValueError('JaCoCo·Mockito 시작 인수 불일치')
    return dict(jacoco=True, mockito_premain=len(agents) == 2)


def observed(module, java, runtime):
    remaining = set(excel_coverage.beta_inventory(module)['methods'])
    total = len(remaining)
    reports = list((module / 'target/surefire-reports').glob('TEST-*.xml'))
    for path in reports:
        suite = ET.parse(path)
        for key, expected in (('os.name', 'Mac OS X'), ('os.arch', 'x86_64'), ('java.version', runtime),
                              ('java.home', str(java)), ('basedir', str(module))):
            props = suite.findall(f"properties/property[@name='{key}']")
            if len(props) != 1 or props[0].get('value') != expected:
                raise ValueError('Surefire 시험 JVM·경로 불일치')
        versions = suite.findall("properties/property[@name='os.version']")
        if len(versions) != 1 or not versions[0].get('value', '').startswith('15.'):
            raise ValueError('Surefire macOS 버전 불일치')
        for case in suite.iterfind('testcase'):
            remaining.remove(case.attrib['classname'] + '#' + case.attrib['name'])
    if remaining:
        raise ValueError('원본 시험 누락')
    return total, len(reports)


def trial(source, repo, java, mvn, runtime, modules, variant, history):
    diagnostic = variant == 'diagnostic'
    patches = run.apply_controls(source, 'line51', diagnostic_platform='darwin' if diagnostic else None)
    if patches != history['runs'][variant]['patches']:
        raise ValueError('보관 패치와 로컬 패치 불일치')
    code, commands = execute(source, repo, java, mvn, modules)
    issues = cases.collect(source, 'line51')['issues']
    if code != int(any(row['status'] != 'skipped' for row in issues)):
        raise ReplayError('Maven 종료와 시험 결과가 다릅니다. 격리·캐시·컴파일을 확인하세요.')
    rows = {}
    for path in modules:
        module = source / path
        dest = module / 'target/jacoco.exec'
        agents = startup(commands, dest, repo, diagnostic)
        if not dest.stat().st_size:
            raise ValueError('JaCoCo 자료 없음')
        count, xml = observed(module, java, runtime)
        reference = history['modules'][module.name]
        saved = reference['runs'][variant]
        if (count, xml) != (saved['tests'], saved['xml']):
            raise ValueError('보관 시험 범위와 불일치')
        problems = [row for row in issues if row['module'] == module.name]
        same = sorted(problems, key=issue_id) == sorted(reference['issues'][variant], key=issue_id)
        rows[module.name] = dict(tests=count, xml=xml, passed=count - len(problems), issues=problems,
                                 matches_archive=same, **agents)
    return dict(maven_exit=code, modules=rows)


def issue_id(row):
    return row['classname'], row['name']


def rerun(db, repo, work, modules, history):
    java, mvn, host = environment()
    repo = repo.resolve(strict=True)
    run.check_providers('line51', repo)
    if repeat_build.sha256(repo / MOCKITO) != MOCKITO_SHA256:
        raise ReplayError('Mockito 5.24.0 캐시 해시 불일치')
    runs = {}
    started = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        archive = Path(tmp) / 'source.tar'
        pin, files = repeat_build.archive_source('line51', db, archive)
        if pin != native_compare.sources()['line51'] or pin['commit'] != history['source']:
            raise ValueError('보관 원본과 Git 아카이브 불일치')
        for variant in ('control', 'diagnostic'):
            source = Path(tmp) / variant / 'source'
            repeat_build.extract(archive, source, files)
            runs[variant] = trial(source, repo, java, mvn, host['java'], modules, variant, history)
    matched = all(row['matches_archive'] for result in runs.values() for row in result['modules'].values())
    return dict(evidence='local-macos-15-intel', started=started, environment=host, mockito_sha256=MOCKITO_SHA256,
                runs=runs, reproduced=matched and runs['diagnostic']['maven_exit'] == 0)
