"""보관 사본과 분리한 로컬 macOS 15 Intel 대조군·진단군 시험."""

from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import platform
import re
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
COMMON = {
    MOCKITO: AGENTS[MOCKITO],
    'org/mockito/mockito-junit-jupiter/5.24.0/mockito-junit-jupiter-5.24.0.jar':
        '904d4ba9769284739dd720eceffe3792a67e9c0e78d8a50ad46925283386e048',
    'net/bytebuddy/byte-buddy-agent/1.17.7/byte-buddy-agent-1.17.7.jar':
        'a9ba887dca252ad61b7d5153294f34e6f3bdf4b2736b04373d13615a695fc0ff',
    'org/objenesis/objenesis/3.3/objenesis-3.3.jar':
        '02dfd0b0439a5591e35b708ed2f5474eb0948f53abf74637e959b8e4ef69bfeb',
}
BUDDY = {
    'net/bytebuddy/byte-buddy/1.17.7/byte-buddy-1.17.7.jar':
        '3575dcb8a98faf943d3c1595c47a16047c4fce8a83ebbb26262f1a2f67546357',
    'net/bytebuddy/byte-buddy/1.18.3/byte-buddy-1.18.3.jar':
        'd78396e3c5bce3f2865c9186647481e5589d34cacc632484715b686108d17c66',
}
REPEATS = 3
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
    for agent, digest in (agents | COMMON | BUDDY if mockito else agents).items():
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
        elif any(arg.startswith('-javaagent:') and not arg.startswith(f'-javaagent:{repo / JACOCO}=') for arg in args):
            raise ValueError('선행 모듈에 Mockito 시작 계측 적용')
    if len(forks) != 1:
        raise ValueError('모듈별 Surefire 포크 누락·중복')
    args = forks[0]
    expected = [f'-javaagent:{repo / JACOCO}=destfile={module / "target/jacoco.exec"}']
    if diagnostic:
        expected.append(f'-javaagent:{repo / MOCKITO}')
    launch = [str(java / 'bin/java'), *expected, '-jar']
    tail = args[len(launch):]
    folder = module / 'target/surefire'
    if (args[:len(launch)] != launch or len(tail) != 5 or tail[1] != str(folder)
            or Path(tail[0]).parent != folder or not re.fullmatch(r'surefirebooter-[0-9]+_\d+\.jar', Path(tail[0]).name)):
        raise ValueError('JVM·JaCoCo·Mockito·Surefire 시작 인수 불일치')
    return ' '.join(tail)


def dependencies(module, repo, classpath):
    version = '1.18.3' if module.name == 'org.egovframe.boot.starter.logging' else '1.17.7'
    buddy = f'net/bytebuddy/byte-buddy/{version}/byte-buddy-{version}.jar'
    pins = COMMON | {buddy: BUDDY[buddy]}
    observed = {}
    digest = hashlib.sha256()
    entries = classpath.split(':')
    if entries[:2] != [str(module / 'target/test-classes'), str(module / 'target/classes')]:
        raise ValueError('대상 시험 클래스 경로 불일치')
    for entry in entries:
        path = Path(entry)
        if '..' in path.parts:
            raise ValueError('시험 경로 이탈')
        if path.suffix == '.jar':
            key = path.relative_to(repo).as_posix()
            sha = repeat_build.sha256(path)
            if key.startswith(('org/mockito/', 'org/objenesis/', 'net/bytebuddy/')):
                if key in observed:
                    raise ValueError('계측 의존성 중복')
                observed[key] = sha
            digest.update(sha.encode())
        else:
            key = path.relative_to(module.parents[1]).as_posix()
        digest.update(key.encode() + b'\0')
    if observed != pins:
        raise ValueError('Mockito·Byte Buddy·Objenesis 시험 의존성 불일치')
    return dict(dependencies_sha256=observed, classpath_sha256=digest.hexdigest())


def observed(module, expected, methods):
    verdicts = {}
    skipped = {}
    classpath = None
    reports = sorted((module / 'target/surefire-reports').glob('TEST-*.xml'))
    for path in reports:
        suite = ET.parse(path)
        for key in ('java.class.path', 'surefire.test.class.path'):
            props = suite.findall(f"properties/property[@name='{key}']")
            if len(props) != 1 or not (value := props[0].get('value')) or classpath not in (None, value):
                raise ValueError('Surefire 시험 클래스 경로 불일치')
            classpath = value
        for key, value in expected.items():
            props = suite.findall(f"properties/property[@name='{key}']")
            if len(props) != 1 or props[0].get('value') != value:
                raise ValueError(f'Surefire 시험 환경 불일치: {key}')
        for case in suite.iterfind('testcase'):
            key = case.attrib['classname'] + '#' + case.attrib['name']
            if key in verdicts:
                raise ValueError('시험 메서드 중복')
            # cases.collect가 알 수 없는 결과·재시도·중복 결과를 먼저 거부한다.
            outcome = next((child for child in case if child.tag in cases.OUTCOMES), None)
            verdicts[key] = outcome.tag if outcome is not None else 'passed'
            if verdicts[key] == 'skipped':
                reason = outcome.get('message') or outcome.text
                skipped[key] = hashlib.sha256(reason.encode()).hexdigest() if reason else None
    if verdicts.keys() != set(methods):
        raise ValueError('원본 시험 누락·교체')
    return dict(xml=len(reports), verdicts=verdicts, skip_reason_sha256=skipped), classpath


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
    launch = startup(commands, module, repo, java, diagnostic)
    jacoco = module / 'target/jacoco.exec'
    if not jacoco.stat().st_size:
        raise ValueError('JaCoCo 자료 없음')
    expected = jvm(java, version)
    expected.update({'basedir': str(module), 'maven.repo.local': str(repo), 'user.home': str(source.parent / 'home'),
                     'java.io.tmpdir': str(source.parent / 'tmp')})
    expected['sun.java.command'] = launch
    evidence, classpath = observed(module, expected, methods)
    identity = dependencies(module, repo, classpath)
    if repeat_build.sha256(repo / JACOCO) != AGENTS[JACOCO]:
        raise ValueError('JaCoCo JAR 변경')
    variant = 'diagnostic' if diagnostic else 'control'
    saved = reference['runs'][variant]
    counts = (len(methods), *(sum(row['status'] == key for row in problems) for key in cases.OUTCOMES))
    if (rows[module.name]['counts'] != counts or (len(methods), evidence['xml']) != (saved['tests'], saved['xml'])):
        raise ValueError('Maven·XML·보관 시험 범위 불일치')
    same = sorted(problems, key=issue_id) == sorted(reference['issues'][variant], key=issue_id)
    return dict(maven_exit=code, reactor={name: row['status'] for name, row in rows.items()},
                tests=len(methods), passed=len(methods) - len(problems), issues=sorted(problems, key=issue_id),
                matches_archive=same, mockito_premain=diagnostic, jacoco_sha256=repeat_build.sha256(jacoco),
                fork_sha256=hashlib.sha256(launch.encode()).hexdigest(), **identity, **evidence)


def issue_id(row):
    return row['classname'], row['name']


def compare(pairs):
    first = pairs[0]['control']
    forks = set()
    stable = True
    reproduced = True
    for pair in pairs:
        before, after = pair['control'], pair['diagnostic']
        for variant, row in pair.items():
            if (row['fork_sha256'] in forks or row['mockito_premain'] != (variant == 'diagnostic')
                    or row['reactor'].keys() != first['reactor'].keys()
                    or row['verdicts'].keys() != first['verdicts'].keys()
                    or row['classpath_sha256'] != first['classpath_sha256']):
                raise ValueError('독립 포크·선별 reactor·시험 범위·의존성 불일치')
            forks.add(row['fork_sha256'])
            stable &= all(row[key] == pairs[0][variant][key]
                          for key in ('verdicts', 'issues', 'skip_reason_sha256', 'maven_exit'))
            reproduced &= row['matches_archive']
        reproduced &= before['maven_exit'] == 1 and after['maven_exit'] == 0 and after['passed'] == after['tests']
    changes = [{key: [status, pair['diagnostic']['verdicts'][key]]
                for key, status in pair['control']['verdicts'].items()
                if status != pair['diagnostic']['verdicts'][key]} for pair in pairs]
    return dict(pairs=pairs, changes=changes, stable=stable,
                reproduced=len(pairs) == REPEATS and stable and reproduced)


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
            methods = excel_coverage.beta_inventory(configured / target)['methods']
            pairs = []
            for _ in range(REPEATS):
                pair = {}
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
                pairs.append(pair)
            results[name] = compare(pairs)
    return dict(evidence='local-macos-15-intel', started=started, modules=results,
                reproduced=all(row['reproduced'] for row in results.values()))
