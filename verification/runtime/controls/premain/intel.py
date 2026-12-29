"""보관 사본과 분리한 로컬 macOS 15 Intel 대조군·진단군 시험."""

from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import shlex
import shutil
import signal
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from tools import excel_coverage, native_compare, reactor51, repeat_build
from verification.runtime.native import cases, macos, run


JACOCO = 'org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar'
MOCKITO = 'org/mockito/mockito-core/5.24.0/mockito-core-5.24.0.jar'
AGENTS = {
    JACOCO: 'fb5b0036a0899ea97edfa0fc2c7985b55f3f7c5695028163e5e60d4f3cf6075d',
    MOCKITO: '97a1f835ad84075255aa37809e4379eff541273c02c6201cbad49bd5950932cd',
}
JAVA = '17.0.21.1'
RUNTIME = JAVA + '+2'
VENDOR = 'Eclipse Adoptium'
MAVEN = '3.9.16'
REQUIRED = dict(macos='15.x', machine='x86_64', cpu='Intel', java=JAVA, runtime=RUNTIME, vendor=VENDOR,
                maven=MAVEN, agents_sha256=AGENTS)


class ReplayError(Exception):
    """시험에 앞서 확인할 로컬 실행 조건."""


def require_intel(version, machine, brand, translated):
    if (not version.startswith('15.') or machine != 'x86_64' or not brand.startswith('Intel')
            or translated not in ('', '0')):
        raise ReplayError('macOS 15 Intel 실기가 필요합니다. arm64·Rosetta는 대체할 수 없습니다.')


def preflight(work, repo, *, mockito=True):
    if platform.system() != 'Darwin' or os.environ.get('GITHUB_ACTIONS') or os.environ.get('RUNNER_ENVIRONMENT'):
        raise ReplayError('로컬 macOS 15 Intel에서만 실행하세요.')

    def sysctl(key):
        return subprocess.check_output(['/usr/sbin/sysctl', '-in', key], text=True).strip()

    version, cpu = platform.mac_ver()[0], sysctl('machdep.cpu.brand_string')
    translated = sysctl('sysctl.proc_translated')
    require_intel(version, platform.machine(), cpu, translated)
    java = Path(os.environ.get('JAVA_HOME', ''))
    mvn = Path(os.environ.get('MVN', ''))
    if not java.is_absolute() or not mvn.is_absolute():
        raise ReplayError('JAVA_HOME과 MVN에 절대 경로를 지정하세요.')
    java, mvn = java.resolve(), mvn.resolve()
    if (mvn.name != 'mvn' or not (mvn.parent.parent / f'lib/maven-core-{MAVEN}.jar').is_file() or
            any(not path.is_file() or not os.access(path, os.X_OK)
                for path in (java / 'bin/java', java / 'bin/javac', mvn, Path('/usr/bin/sandbox-exec')))):
        raise ReplayError('Intel Temurin JDK, Maven bin/mvn과 sandbox-exec 실행 파일을 확인하세요.')
    try:
        run.check_providers('line51', repo)
    except run.RunnerError as exc:
        raise ReplayError(f'오프라인 시험 제공자 누락: {exc}') from None
    agents = AGENTS if mockito else {JACOCO: AGENTS[JACOCO]}
    for agent, digest in agents.items():
        if not (repo / agent).is_file() or repeat_build.sha256(repo / agent) != digest:
            raise ReplayError(f'계측 JAR 누락·해시 불일치: {agent}')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        source = Path(tmp) / 'source'
        source.mkdir()
        sandbox, env = isolated(source, java)

        def probe(*args):
            result = subprocess.run([*sandbox, *args], cwd=source, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
            if result.returncode:
                raise ReplayError('격리된 도구 버전 확인 실패')
            return result.stdout.splitlines()

        if f'javac {JAVA}' not in probe(java / 'bin/javac', '-version'):
            raise ReplayError('javac 버전 불일치')
        # Maven을 실제로 시작한 JVM의 설정을 읽는다. 시험에는 이 옵션을 전달하지 않는다.
        env['MAVEN_OPTS'] = '-XshowSettings:properties'
        lines = probe(mvn, '-B', '-o', '-Dstyle.color=never', '-version')
        check_runtime(lines, java, version)
    return java, mvn, dict(REQUIRED, macos=version, cpu=cpu, translated=translated, agents_sha256=agents)


def jvm(java, version):
    return {'java.home': str(java), 'java.version': JAVA, 'java.runtime.version': RUNTIME,
            'java.vendor': VENDOR, 'java.vm.vendor': VENDOR, 'java.vm.version': RUNTIME,
            'java.vm.name': 'OpenJDK 64-Bit Server VM', 'os.name': 'Mac OS X', 'os.arch': 'x86_64',
            'os.version': version}


def check_runtime(lines, java, version):
    props = [line.strip() for line in lines if ' = ' in line]
    if (sum(line.startswith(f'Apache Maven {MAVEN} (') for line in lines) != 1 or
            any([line for line in props if line.startswith(key + ' = ')] != [f'{key} = {value}']
                for key, value in jvm(java, version).items())):
        raise ReplayError('Maven 또는 실행 JVM의 배포판·빌드·경로·OS 불일치')


def isolated(source, java):
    work = source.parent
    home, tmp = work / 'home', work / 'tmp'
    home.mkdir()
    tmp.mkdir()
    env = dict(JAVA_HOME=str(java), PATH=f'{java}/bin:/usr/bin:/bin', HOME=str(home), TMPDIR=str(tmp),
               LANG='en_US.UTF-8', LC_ALL='en_US.UTF-8', TZ='Asia/Seoul', MAVEN_SKIP_RC='1', MAVEN_BASEDIR=str(source),
               JAVA_TOOL_OPTIONS=(f'"-Duser.home={home}" "-Djava.io.tmpdir={tmp}" -Dfile.encoding=UTF-8 '
                                  '-Duser.language=en -Duser.country=US -Duser.timezone=Asia/Seoul'))
    # 호스팅 환경 변수를 만들지 않는다. 기존 캐시는 읽기 전용으로 두고 시험 사본만 쓰게 한다.
    command = ['/usr/bin/sandbox-exec']
    for key, path in (('SOURCE', source), ('HOME', home), ('TMPDIR', tmp), ('REPO', tmp)):
        command.extend(['-D', f'{key}={path}'])
    command.extend(['-p', macos._PROFILE])
    return command, env


def execute(source, repo, java, mvn, target):
    command, env = isolated(source, java)
    command.extend([str(mvn), '-B', '-ntp', '-o', '-X', '-Dstyle.color=never',
                    '-s', run.SETTINGS, '-gs', run.SETTINGS,
                    f'-Dmaven.repo.local={repo}', '-fae', '-pl', target, '-am', 'clean', 'test'])
    with (source.parent / 'maven.log').open('x+', encoding='utf-8') as log, subprocess.Popen(
            command, cwd=source, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            code = process.wait(timeout=300)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raise ReplayError('선별 reactor가 300초 안에 끝나지 않았습니다.') from None
        log.seek(0)
        # argLine 속성이 아닌 Surefire의 포크 명령만 읽고 원문은 임시 사본과 함께 삭제한다.
        commands, selected = [], {}
        for line in log:
            if 'Forking command line: ' in line:
                commands.append(line.partition('Forking command line: ')[2])
            if match := reactor51.ROW.fullmatch(line.rstrip()):
                selected[match[1]] = None
        log.seek(0)
        _, rows = reactor51.reactor(log, selected)
    return code, commands, rows


def startup(commands, module, repo, java, diagnostic):
    forks = []
    for command in commands:
        args = shlex.split(command)
        if args[:2] != ['/bin/sh', '-c']:
            raise ValueError('Surefire 포크 형식 불일치')
        args = shlex.split(args[2]) if len(args) == 3 else args[2:]
        if args[:3] == ['cd', str(module), '&&']:
            forks.append(args[3:])
        elif any(arg.startswith(f'-javaagent:{repo / MOCKITO}') for arg in args):
            raise ValueError('선행 모듈에 Mockito 시작 계측 적용')
    if len(forks) != 1:
        raise ValueError('모듈별 Surefire 포크 누락·중복')
    args = forks[0]
    agents = [arg for arg in args if arg.startswith('-javaagent:')]
    expected = [f'-javaagent:{repo / JACOCO}=destfile={module / "target/jacoco.exec"}']
    if diagnostic:
        expected.append(f'-javaagent:{repo / MOCKITO}')
    if (args[:1] != [str(java / 'bin/java')] or agents != expected or
            any('DisableAttachMechanism' in arg or 'jdk.attach.allowAttachSelf' in arg for arg in args)):
        raise ValueError('JVM·JaCoCo·Mockito 시작 인수 불일치')
    return dict(jacoco=True, mockito_premain=len(agents) == 2)


def observed(module, expected, methods):
    remaining = set(methods)
    reports = list((module / 'target/surefire-reports').glob('TEST-*.xml'))
    for path in reports:
        suite = ET.parse(path)
        for key, value in expected.items():
            props = suite.findall(f"properties/property[@name='{key}']")
            if len(props) != 1 or props[0].get('value') != value:
                raise ValueError(f'Surefire 시험 환경 불일치: {key}')
        for case in suite.iterfind('testcase'):
            remaining.remove(case.attrib['classname'] + '#' + case.attrib['name'])
    if remaining:
        raise ValueError('원본 시험 누락')
    return len(reports)


def trial(module, repo, java, mvn, version, methods, diagnostic, reference):
    source = module.parents[1]
    target = module.relative_to(source).as_posix()
    code, commands, rows = execute(source, repo, java, mvn, target)
    issues = cases.collect(source, 'line51')['issues']
    problems = [row for row in issues if row['module'] == module.name]
    failed = any(row['status'] != 'skipped' for row in problems)
    if (code != int(failed) or rows[module.name]['status'] != ('FAILURE' if failed else 'SUCCESS')
            or any(row['status'] != 'SUCCESS' for name, row in rows.items() if name != module.name)):
        raise ReplayError('Maven 종료와 시험 결과가 다릅니다. 격리·캐시·컴파일을 확인하세요.')
    agents = startup(commands, module, repo, java, diagnostic)
    if not (module / 'target/jacoco.exec').stat().st_size:
        raise ValueError('JaCoCo 자료 없음')
    expected = jvm(java, version)
    expected.update({'basedir': str(module), 'maven.repo.local': str(repo), 'user.home': str(source.parent / 'home'),
                     'java.io.tmpdir': str(source.parent / 'tmp')})
    xml = observed(module, expected, methods)
    variant = 'diagnostic' if diagnostic else 'control'
    saved = reference['runs'][variant]
    counts = (len(methods), *(sum(row['status'] == key for row in problems) for key in cases.OUTCOMES))
    if (rows[module.name]['counts'] != counts or (len(methods), xml) != (saved['tests'], saved['xml'])):
        raise ValueError('Maven·XML·보관 시험 범위 불일치')
    same = sorted(problems, key=issue_id) == sorted(reference['issues'][variant], key=issue_id)
    return dict(maven_exit=code, reactor={name: row['status'] for name, row in rows.items()},
                tests=len(methods), xml=xml, passed=len(methods) - len(problems), issues=problems,
                matches_archive=same, **agents)


def issue_id(row):
    return row['classname'], row['name']


def rerun(db, repo, work, modules, history, configured, java, mvn):
    results = {}
    started = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        archive = Path(tmp) / 'source.tar'
        pin, files = repeat_build.archive_source('line51', db, archive)
        if pin != native_compare.sources()['line51'] or pin['commit'] != history['source']:
            raise ValueError('보관 원본과 Git 아카이브 불일치')
        for target, patch in modules.items():
            name = Path(target).name
            pair = {}
            methods = excel_coverage.beta_inventory(configured / target)['methods']
            for variant in ('control', 'diagnostic'):
                with tempfile.TemporaryDirectory(dir=tmp) as trial_dir:
                    source = Path(trial_dir) / 'source'
                    repeat_build.extract(archive, source, files)
                    patches = run.apply_controls(source, 'line51')
                    if patches != history['runs']['control']['patches']:
                        raise ValueError('보관 패치와 로컬 패치 불일치')
                    module = source / target
                    if variant == 'diagnostic':
                        # 세 모듈을 동시에 바꾼 보관 진단에서 검증한 대상 POM 하나만 옮긴다.
                        shutil.copyfile(configured / target / 'pom.xml', module / 'pom.xml')
                        patches[patch] = history['runs']['diagnostic']['patches'][patch]
                    pair[variant] = trial(module, repo, java, mvn, history['preflight']['environment']['macos'],
                                          methods, variant == 'diagnostic', history['modules'][name])
                    pair[variant]['patches'] = patches
            if pair['control']['reactor'].keys() != pair['diagnostic']['reactor'].keys():
                raise ValueError('선별 reactor 범위 불일치')
            results[name] = dict(methods=methods, runs=pair,
                                 reproduced=all(row['matches_archive'] for row in pair.values())
                                 and pair['control']['maven_exit'] == 1 and pair['diagnostic']['maven_exit'] == 0)
    return dict(evidence='local-macos-15-intel', started=started, modules=results,
                reproduced=all(row['reproduced'] for row in results.values()))
