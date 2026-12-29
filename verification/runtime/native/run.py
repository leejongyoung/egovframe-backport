"""GitHub 호스팅 러너에서 원본 또는 시험 전용 대조군의 기본 시험을 한 번 실행한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from tools import reactor43, reactor51, runtime43_tests
from . import cases, linux, macos, windows


SETTINGS = str(Path(__file__).resolve().parents[2] / 'web-sample/settings.xml')
PLATFORMS = {'linux': linux, 'darwin': macos, 'win32': windows}
PATCHES = {'line43': ('security-xsd', 'file-home', 'offline-io'), 'line51': ('beta-offline-io',)}
DIAGNOSTICS = {
    ('line43', 'win32'): (),  # 같은 입력에서 SQL·파일 오류 분류만 확장한다.
    ('line51', 'win32'): ('windows-retry', 'windows-guidance'),
    ('line51', 'darwin'): ('macos-reactive', 'macos-logging', 'macos-excel'),
}
PROVIDERS = {
    'line43': 'org.apache.maven.surefire:surefire-junit4:3.5.2',
    'line51': 'org.apache.maven.surefire:surefire-junit-platform:3.6.0',
}
COUNTS = (*reactor51.FIELDS, 'passed', 'xml')
BETA_SKIPS = {'org.egovframe.rte.psl.' + name for name in (
    'data.mongodb', 'reactive.mongodb', 'reactive.cassandra', 'reactive.redis')}
BETA_EMPTY = {'org.egovframe.boot.starter.' + name for name in ('access', 'crypto', 'security')}
ARTIFACT = re.compile(r'(?:artifact |descriptor for |resolved: )([\w.-]+\.[\w.-]+):([\w.-]+):(?:pom|jar):'
                      r'(\d[\w.+-]*)(?=[\s,)]|$)', re.ASCII)


class RunnerError(Exception):
    """원문 대신 결과에 남길 고정 진단 코드."""


def diagnostics(text):
    # URL·경로·인증 정보·시험 예외를 포함할 수 있는 원문을 내보내지 않는다.
    codes = set()
    for line in text.splitlines():
        if not line.startswith('[ERROR]'):
            continue
        lower = line.lower()
        if 'timed out' in lower or 'timeout' in lower:
            codes.add('timeout')
        if 'Non-resolvable import POM' in line:
            codes.add('import-pom')
        if 'offline mode' in line:
            codes.add('offline-cache-miss')
        if 'Could not transfer artifact' in line or 'could not be resolved' in line:
            codes.add('artifact-resolution')
        if 'COMPILATION ERROR' in line:
            codes.add('compilation')
        if match := ARTIFACT.search(line):
            codes.add('gav:' + ':'.join(match.groups()))
    return sorted(codes, key=lambda item: (item.startswith('gav:'), item))[:12]


def environment(base, cwd):
    home, tmp = base / 'home', base / 'tmp'
    home.mkdir(parents=True)
    tmp.mkdir()
    env = {key: os.environ[key] for key in ('JAVA_HOME', 'PATH', 'RUNNER_TEMP', 'GITHUB_ACTIONS', 'RUNNER_OS')}
    env.update(HOME=str(home), TMPDIR=str(tmp), TMP=str(tmp), TEMP=str(tmp), LANG='en_US.UTF-8',
               LC_ALL='en_US.UTF-8', TZ='Asia/Seoul', MAVEN_BASEDIR=str(cwd), MAVEN_SKIP_RC='1',
               JAVA_TOOL_OPTIONS=(f'"-Duser.home={home}" "-Djava.io.tmpdir={tmp}" -Dfile.encoding=UTF-8 '
                                  '-Duser.language=en -Duser.country=US -Duser.timezone=Asia/Seoul'))
    if os.name == 'nt':
        system = Path(os.environ['SystemRoot'])
        env.update(SYSTEMROOT=str(system), WINDIR=str(system), COMSPEC=str(system / 'System32/cmd.exe'),
                   PATHEXT='.COM;.EXE;.BAT;.CMD', USERPROFILE=str(home))
    return env


def online(command, cwd, env, log):
    if os.name == 'nt':
        command = windows._maven(Path(env['COMSPEC']), command)
    with log.open('xb') as stream:
        return subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              stdout=stream, stderr=subprocess.STDOUT).returncode


def read_log(log):
    text = log.read_text(encoding='utf-8')
    # reactor43.FAILURE는 원본의 POSIX 상대 경로까지 대조한다.
    return text.replace('\\', '/') if os.name == 'nt' else text


def check_package(line, modules, text, code):
    if line == 'line43':
        plan = {name: {'packaging': kind} for name, kind in modules.items()}
        _, rows = runtime43_tests.reactor(text, plan, code, require_clean=True)
        if (rows[reactor43.MVC].get('reason') != 'fieldchecks-compile' or
                any(row['reactor'] != 'SUCCESS' for name, row in rows.items() if name != reactor43.MVC)):
            raise RunnerError('expected-mvc-only')
    else:
        build, rows = reactor51.reactor(text.splitlines(), modules)
        if code or build != 'SUCCESS':
            raise RunnerError('package-failed')
    if any('counts' in row for row in rows.values()):
        raise RunnerError('unexpected-warmup-tests')


def check_providers(line, repo):
    group, provider, version = PROVIDERS[line].split(':')
    names = [provider, 'common-java5']
    if line == 'line43':
        names.extend(['common-junit3', 'common-junit4'])
    required = [(group, name, version) for name in names]
    if line == 'line51':
        # Integration의 JUnit과 Surefire가 사용하는 버전이 서로 다르다.
        required.extend(('org.junit.platform', 'junit-platform-launcher', v) for v in ('1.12.2', '1.14.4'))
    for group, name, version in required:
        directory = repo / group.replace('.', '/') / name / version
        for ext in ('pom', 'jar'):
            if not (directory / f'{name}-{version}.{ext}').is_file():
                raise RunnerError(f'missing:{group}:{name}:{version}')


def summarize(result, data):
    projects = {name: {key: row[key] for key in ('reactor', 'classification', *COUNTS)}
                for name, row in data['projects'].items()}
    totals = {key: data['totals'][key] for key in COUNTS}
    result.update(build=data['build'], totals=totals, projects=projects)
    red = data['build'] == 'FAILURE'
    if result['exit_code'] != int(red):
        raise RunnerError('maven-exit-mismatch')
    if not totals['xml'] or totals['tests'] <= totals['skipped']:
        raise RunnerError('no-executed-tests')
    for name, row in projects.items():
        state = row['classification']
        if row['reactor'] == 'FAILURE':
            if state not in ('fieldchecks-compile', 'compile', 'testCompile', 'test-issues'):
                raise RunnerError('unclassified-build-failure')
        elif row['reactor'] == 'SUCCESS':
            if result['line'] == 'line51' and name in BETA_SKIPS:
                valid = state == 'tests-skipped'
            elif result['line'] == 'line51' and name in BETA_EMPTY:
                valid = state == 'no-tests'
            else:
                valid = state in ('passed', 'partial', 'all-skipped', 'pom', 'no-test-source')
            if not valid:
                raise RunnerError('unexpected-test-coverage')
    if projects.get(reactor43.MVC, {}).get('classification') == 'fieldchecks-compile':
        result['diagnostics'].append('fieldchecks-compile')
    result['status'] = 'maven-failure' if red else 'success'


def apply_controls(source, line, *, diagnostic_platform=None):
    """원본 캐시를 준비한 뒤 일회용 사본의 시험 입력만 교체한다."""
    digests = {}
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(source.parent))
    names = PATCHES[line]
    if diagnostic_platform is not None:
        names += DIAGNOSTICS[line, diagnostic_platform]
    for name in names:
        patch = Path(__file__).resolve().parents[1] / 'controls' / f'{name}.patch'
        data = patch.read_bytes().replace(b'\r\n', b'\n')
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error', '-'],
                       input=data, cwd=source, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        digests[patch.name] = hashlib.sha256(data).hexdigest()
    if line == 'line43':
        runtime43_tests.inventory(source, 'native')
    return digests


def execute(args, result):
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RunnerError('github-hosted-required')
    platform = PLATFORMS[sys.platform]
    source, work, line = args.source.resolve(strict=True), args.work.resolve(), args.line
    if (not args.source.is_absolute() or not args.maven.is_absolute() or not args.maven.is_file() or
            args.maven.name != ('mvn.cmd' if os.name == 'nt' else 'mvn')):
        raise RunnerError('invalid-path')
    modules = reactor43.projects(source / 'pom.xml') if line == 'line43' else reactor51.projects(source)
    if any(source.rglob('target')):
        raise RunnerError('non-pristine-source')
    repo = work / 'repo'
    repo.mkdir()
    command = [str(args.maven), '-B', '-V', '-ntp', '-s', SETTINGS, '-gs', SETTINGS,
               '-Dstyle.color=never', f'-Dmaven.repo.local={repo}']
    # -fae에서 건너뛴 모듈도 준비 단계의 target을 물려받지 않는다.
    seed = work / 'seed'
    shutil.copytree(source, seed)
    env = environment(work / 'online', seed)
    result['stage'] = 'package'
    code = online([*command, '-DskipTests', '-Dmaven.javadoc.skip=true', '-fae', 'clean', 'package'],
                  seed, env, work / 'package.log')
    result['package_exit'] = code
    check_package(line, modules, read_log(work / 'package.log'), code)

    result['stage'] = 'provider'
    # 프로젝트의 dependencyManagement와 별도로 provider의 전이 의존성을 받는다.
    env['MAVEN_BASEDIR'] = str(work)
    code = online([*command, 'org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get',
                   f'-Dartifact={PROVIDERS[line]}', '-Dtransitive=true'], work, env, work / 'provider.log')
    result['provider_exit'] = code
    if code:
        raise RunnerError('provider-download')
    check_providers(line, repo)

    control = args.variant != 'original'
    diagnostic = args.variant == 'diagnostic'
    if control:
        result['stage'] = 'controls'
        patches = apply_controls(source, line, diagnostic_platform=sys.platform if diagnostic else None)
    result['stage'] = 'test'
    log = work / 'test.log'
    result['exit_code'] = platform.run([*command, '-o', '-fae', 'clean', 'test'], source,
                                       environment(work, source), log)
    result['stage'] = 'report'
    text = read_log(log)
    if line == 'line43':
        data = runtime43_tests.report(source, 'native' if control else 'original', text, result['exit_code'])
    else:
        data = reactor51.report(text.splitlines(), modules)
    if control:
        evidence = cases.collect(source, line)
        evidence['patches'] = patches
        if diagnostic:
            evidence['diagnostic'] = cases.diagnostics(source)
        (work / 'cases.json').write_text(json.dumps(evidence, separators=(',', ':')) + '\n', encoding='utf-8')
    summarize(result, data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=PROVIDERS, required=True)
    parser.add_argument('--variant', choices=('original', 'control', 'diagnostic'), default='original')
    for name in ('source', 'maven', 'work'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args(argv)
    work = args.work
    if not work.is_absolute() or work.resolve().is_relative_to(args.source.resolve()):
        parser.error('소스 밖의 새 절대 작업 경로가 필요합니다.')
    try:
        work.mkdir(parents=True, exist_ok=True)
        if any(work.iterdir()):
            parser.error('빈 작업 폴더가 필요합니다.')
    except OSError:
        parser.error('작업 폴더를 준비할 수 없습니다.')
    result = dict(line=args.line, stage='setup', status='runner-failure', package_exit=None,
                  provider_exit=None, exit_code=None, build=None, totals={}, projects={}, diagnostics=[])
    try:
        execute(args, result)
    except (RunnerError, KeyError, OSError, ValueError, subprocess.SubprocessError, ET.ParseError) as exc:
        result['diagnostics'].append(str(exc) if isinstance(exc, RunnerError) else type(exc).__name__)
        stage = result['stage']
        log = work / ('test.log' if stage == 'report' else f'{stage}.log')
        if log.is_file():
            result['diagnostics'].extend(diagnostics(log.read_text(encoding='utf-8', errors='replace')))
    print(json.dumps({k: v for k, v in result.items() if k != 'projects'}), flush=True)
    (work / 'result.json').write_text(json.dumps(result, separators=(',', ':')) + '\n', encoding='utf-8')
    return {'success': 0, 'maven-failure': 1, 'runner-failure': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
