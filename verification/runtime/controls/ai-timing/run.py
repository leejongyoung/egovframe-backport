"""macOS Beta-2 AI core의 원본 반복 시험을 실행하거나 보존된 회차의 XML을 대조한다."""

import argparse
from datetime import datetime, timezone
from hashlib import file_digest, sha256
from itertools import zip_longest
import io
import json
import math
import os
from pathlib import Path
import platform
import signal
from statistics import median
import subprocess
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import jdks, native_compare
from tools.validation_inputs import update_tree
from verification.runtime.controls.macos_ai import CORE, MODULE, REVISION, TIMEOUT, inventory
from verification.runtime.controls.premain import intel as machine, run as premain
from verification.runtime.native import cases, macos


HOST = ('revision', 'macos', 'machine', 'cpu', 'logical_cpu', 'java', 'javac')
ARCH = {'arm64': 'aarch64', 'x86_64': 'x86_64'}
RUNS = range(2, 6)
CACHE = Path('build/phase7/maven51')
INTEGRATIONS = ('org.egovframe.rte.ai.langchain4j', 'org.egovframe.rte.ai.springai')
# Beta-2: 루트·AI core POM과 src 전체. 제한 시험뿐 아니라 측정 대상 구현도 고정한다.
INPUTS = '6835dc527ba07031bc74bcdeb3b6070695cf9e39593ab744075521816db45c46'


def inputs(root):
    paths = [root / 'pom.xml', root / MODULE / 'pom.xml']
    paths.extend(path for path in (root / MODULE / 'src').rglob('*') if path.is_file())
    digest = sha256()
    for path in sorted(paths, key=Path.as_posix):
        with path.open('rb') as stream:
            update_tree(digest, path.relative_to(root).as_posix(), file_digest(stream, 'sha256').hexdigest())
    if digest.hexdigest() != INPUTS:
        raise ValueError('AI core POM·구현·시험 원본 불일치')
    return inventory(root)


def attribute(rows, methods, limits):
    issues = {}
    for row in rows:
        if row['module'] != CORE:
            continue
        key = row['classname'] + '#' + row['name']
        if key not in methods or key in issues or row['status'] not in cases.OUTCOMES:
            raise ValueError('AI core 미통과 사례 불일치')
        timeout = (key in limits and row['status'] == 'failure'
                   and row['type'] == 'org.opentest4j.AssertionFailedError'
                   and row.get('cause') == TIMEOUT and row.get('line') in (None, limits[key]['assert_line']))
        issues[key] = dict(status=row['status'], line=row.get('line'), junit_timeout_signal=timeout,
                           type=cases.exception_type(row['type']), cause=cases.exception_type(row.get('cause', '')))
    return issues


def intel(roots, methods, limits):
    """Intel 전체 reactor의 세 시도를 구별한다. 원본에는 미통과 메서드 기록이 없다."""
    pins = native_compare.sources()
    if pins['line51']['commit'] != REVISION:
        raise ValueError('AI core 원본 커밋 불일치')
    results = {}
    for root, variant in zip(roots, ('original', 'control', 'diagnostic'), strict=True):
        projects, evidence, record = premain.hosted(root, variant, pins)
        project = projects[CORE]
        if project['xml'] != 22 or project['tests'] != len(methods):
            raise ValueError('Intel AI core 실행 범위 불일치')
        issues = attribute(evidence['issues'], methods, limits) if evidence is not None else None
        results[variant] = dict(run=record['id'], attempt=str(record['attempt']), commit=record['commit'],
                                zip_sha256=record['zip_sha256'], patches=record['patches'],
                                maven_exit=record['maven_exit'], project=project, issues=issues,
                                integrations={key: projects[key] for key in INTEGRATIONS})
    return results


def jvm_properties(suite, host, root):
    def prop(name):
        nodes = suite.findall(f"properties/property[@name='{name}']")
        if len(nodes) != 1 or not (value := nodes[0].get('value')):
            raise ValueError('시험 JVM 속성 누락·중복')
        return value

    # 보관 폴더의 상위 경로는 옮길 수 있지만 묶음·회차가 다른 XML은 섞지 않는다.
    home = Path(prop('user.home'))
    if (not home.is_absolute() or home.parts[-2:] != root.parts[-2:]
            or prop('basedir') != str(home / MODULE) or prop('user.dir') != str(home / MODULE)
            or prop('java.io.tmpdir') != str(home / 'tmp')):
        raise ValueError('회차별 시험 경로 불일치')
    expected = {'os.name': 'Mac OS X', 'os.arch': ARCH[host['machine']], 'os.version': host['macos'],
                'java.version': host['java']}
    if 'intel_environment' in host:
        java = prop('java.home')
        if sha256(java.encode()).hexdigest() != host['java_home_sha256']:
            raise ValueError('사전 확인과 시험 JDK 경로 불일치')
        expected.update(machine.jvm(java, host['macos']))
    if any(prop(key) != value for key, value in expected.items()):
        raise ValueError('시험 JVM과 호스트 불일치')
    return {key: prop(key) for key in ('os.name', 'os.arch', 'os.version', 'java.version', 'java.vendor',
                                      'java.runtime.version', 'file.encoding', 'user.language')}


def measure(root, methods, limits, host, previous=None):
    evidence = attribute(cases.collect(root, 'line51')['issues'], methods, limits)
    issues = {key: 'junit_timeout_signal' if row['junit_timeout_signal'] else row['status']
              for key, row in evidence.items()}
    seen, timed = set(), {}
    suites = {key.partition('#')[0] for key in methods}
    jvm = previous
    for xml in (root / MODULE / 'target/surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(xml).getroot()
        suites.remove(suite.attrib['name'])
        current = jvm_properties(suite, host, root)
        if jvm is not None and jvm != current:
            raise ValueError('반복 시험 JVM 불일치')
        jvm = current
        for case in suite.iterfind('testcase'):
            key = case.attrib['classname'] + '#' + case.attrib['name'].removesuffix('(Path)')
            if key in seen or key not in methods:
                raise ValueError('시험 중복·추가')
            seen.add(key)
            if key in limits:
                seconds = float(case.attrib['time'])
                if not math.isfinite(seconds) or seconds < 0:
                    raise ValueError('시간 오류')
                timed[key] = dict(seconds=seconds, status=issues.get(key, 'passed'))
    if suites or seen != methods:
        raise ValueError('시험 누락')
    return dict(passed=len(seen) - len(issues), issues=issues, evidence=evidence, timed=timed, jvm=jvm,
                timeout_signals=list(issues.values()).count('junit_timeout_signal'))


def summarize(rows, limits):
    """통과 시간만 비교하고 미통과는 종류별로 해당 회차를 보존한다."""
    result = {}
    for key, limit in limits.items():
        times, outcomes = [], {}
        for number, row in enumerate(rows, 1):
            case = row['timed'][key]
            outcomes.setdefault(case['status'], []).append(number)
            if case['status'] == 'passed':
                times.append(case['seconds'])
        result[key] = dict(limit, outcomes=outcomes, n=len(times), minimum=min(times) if times else None,
                           median=median(times) if times else None, maximum=max(times) if times else None)
    return result


def replay(base):
    saved = native_compare.read_object(base / 'summary.json')
    host = {key: saved[key] for key in HOST}
    planned = saved['planned']
    if (host['revision'] != REVISION or type(host['logical_cpu']) is not int or host['logical_cpu'] < 1
            or any(not isinstance(host[key], str) or not host[key] for key in HOST if key != 'logical_cpu')
            or any(jdks.major(host[key]) != 17 for key in ('java', 'javac'))
            or type(planned) is not int or planned not in RUNS or len(saved['runs']) != planned):
        raise ValueError('반복 시험 환경·회차 불일치')
    if 'intel_environment' in saved:
        environment = saved['intel_environment']
        machine.require_intel(host['macos'], host['machine'], host['cpu'], environment['translated'])
        expected = dict(machine.REQUIRED, macos=host['macos'], cpu=host['cpu'], translated=environment['translated'],
                        agents_sha256={machine.JACOCO: machine.AGENTS[machine.JACOCO]})
        if environment != expected or host['java'] != machine.JAVA or host['javac'] != machine.JAVA:
            raise ValueError('Intel 사전 확인과 회차 환경 불일치')
        host.update(intel_environment=environment, java_home_sha256=saved['java_home_sha256'])
    rows = []
    for number, original in enumerate(saved['runs'], 1):
        root = base / str(number)
        methods, limits = inputs(root)
        row = measure(root, methods, limits, host, rows[0]['jvm'] if rows else None)
        # 12단계에는 jvm·evidence가 없으므로 XML에서 복원한다.
        for key, value in row.items():
            if key in ('jvm', 'evidence') and key not in original:
                continue
            if original[key] != value:
                raise ValueError('보존 집계와 XML 불일치')
        code = original['maven_exit']
        status = 'failed' if code or row['issues'] else 'passed'
        wall = original['wall_seconds']
        if (type(code) is not int or original['status'] != status or type(wall) not in (int, float)
                or not math.isfinite(wall) or wall < 0):
            raise ValueError('보존 회차 상태 불일치')
        rows.append(dict(row, status=status, maven_exit=code, wall_seconds=original['wall_seconds']))
    report = dict(host, started=saved['started'], planned=planned, runs=rows, case_seconds=summarize(rows, limits))
    if saved['case_seconds'] != report['case_seconds']:
        legacy = {key: {k: value[k] for k in ('minimum', 'median', 'maximum', 'n')}
                  for key, value in report['case_seconds'].items()}
        if 'jvm' in saved['runs'][0] or saved['case_seconds'] != legacy:
            raise ValueError('보존 시간 통계와 XML 불일치')
    return report, methods, limits


def compare(baseline, current):
    if baseline['started'] == current['started']:
        raise ValueError('별도 반복 시험이 필요합니다.')
    if (any(baseline[key] != current[key] for key in HOST)
            or baseline.get('intel_environment') != current.get('intel_environment')
            or baseline.get('java_home_sha256') != current.get('java_home_sha256')
            or baseline['runs'][0]['jvm'] != current['runs'][0]['jvm']):
        raise ValueError('기준과 현재 반복 시험 환경 불일치')
    delta, outcomes = {}, {}
    for key, after in current['case_seconds'].items():
        before = baseline['case_seconds'][key]
        changed, missing = [], []
        for number, (left, right) in enumerate(zip_longest(baseline['runs'], current['runs']), 1):
            if left is None or right is None:
                missing.append(number)
            elif left['timed'][key]['status'] != right['timed'][key]['status']:
                changed.append(number)
        outcomes[key] = dict(changed=len(changed), changed_runs=changed, missing_pairs=len(missing),
                             unpaired_runs=missing)
        # 양쪽 모두 전 회차 통과한 메서드만 중앙값 차이를 계산한다.
        if before['n'] == baseline['planned'] and after['n'] == current['planned']:
            delta[key] = round(after['median'] - before['median'], 6)
    return dict(started=baseline['started'], planned=baseline['planned'], case_seconds=baseline['case_seconds'],
                median_delta_seconds=delta, outcome_comparison=outcomes)


def trial(root, mvn, home, host, methods, limits, repo):
    tmp = root / 'tmp'
    tmp.mkdir()
    env = dict(JAVA_HOME=str(home), HOME=str(root), TMPDIR=str(tmp), PATH='/usr/bin:/bin',
               LANG='en_US.UTF-8', MAVEN_SKIP_RC='1',
               JAVA_TOOL_OPTIONS=f'"-Duser.home={root}" "-Djava.io.tmpdir={tmp}"')
    # 호스팅 러너로 가장하지 않는다. 같은 쓰기 정책에서 원본 캐시에는 쓰기를 허용하지 않는다.
    command = ['/usr/bin/sandbox-exec']
    for key in ('SOURCE', 'HOME', 'TMPDIR', 'REPO'):
        command.extend(['-D', f'{key}={root}'])
    settings = str(Path('verification/web-sample/settings.xml').resolve(strict=True))
    command.extend(['-p', macos._PROFILE, str(mvn), '-B', '-o', '-ntp', '-s', settings, '-gs', settings,
                    f'-Dmaven.repo.local={repo}', 'test'])
    start = time.monotonic()
    with (root / 'maven.log').open('xb') as log, subprocess.Popen(
            command, cwd=root / MODULE, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT) as proc:
        try:
            code = proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            return dict(status='process_timeout', wall_seconds=round(time.monotonic() - start, 3))
    result = dict(maven_exit=code, wall_seconds=round(time.monotonic() - start, 3))
    try:
        previous = host['runs'][0]['jvm'] if host['runs'] else None
        result.update(measure(root, methods, limits, host, previous))
    except (ValueError, KeyError, ET.ParseError) as exc:
        return dict(result, status='incomplete', reason=type(exc).__name__)
    return dict(result, status='failed' if code or result['issues'] else 'passed')


def fresh(count, parser):
    jdk = next(jdks.discover({17}), None)
    if platform.system() != 'Darwin' or not jdk:
        parser.error('macOS와 JDK 17이 필요합니다.')
    _, java, home = jdk
    mvn = Path(os.environ.get('MVN', '')).resolve()
    if not mvn.is_file() or not (mvn.parent.parent / 'lib/maven-core-3.9.16.jar').is_file():
        parser.error('Maven 3.9.16의 bin/mvn을 MVN으로 지정하세요.')
    host = dict(macos=platform.mac_ver()[0], machine=platform.machine(), java=java,
                cpu=subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip(),
                javac=jdks.version(home / 'bin/javac', jdks.JAVAC))
    return repeat(count, Path('build/phase13/17'), home, mvn, host, CACHE)


def repeat(count, dest, home, mvn, host, repo):
    archive = subprocess.check_output(['git', '--no-replace-objects', '--git-dir=build/phase5/runtime/objects.git',
                                       'archive', REVISION, 'pom.xml', MODULE / 'pom.xml', MODULE / 'src'])
    repo = repo.resolve(strict=True)
    dest.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=dest)).resolve()
    rows = []
    report = dict(host, revision=REVISION, started=datetime.now(timezone.utc).isoformat(), planned=count,
                  logical_cpu=os.cpu_count(), runs=rows)
    for number in range(1, count + 1):
        root = base / str(number)
        root.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive)) as source:
            source.extractall(root, filter='data')
        methods, limits = inputs(root)
        rows.append(trial(root, mvn, home, report, methods, limits, repo))
        if rows[-1]['status'] in ('process_timeout', 'incomplete'):
            break
    if len(rows) == count and rows[-1]['status'] in ('failed', 'passed'):
        report['case_seconds'] = summarize(rows, limits)
    return base, report, methods, limits


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--runs', type=int, choices=RUNS, default=3, help='사전에 정한 직렬 실행 횟수')
    mode.add_argument('--replay', type=Path, help='summary.json과 회차별 XML이 있는 보존 폴더 판독')
    parser.add_argument('--baseline', type=Path, help='동일 환경의 별도 반복 폴더와 중앙값 비교')
    parser.add_argument('--intel', nargs=3, type=Path, metavar=('ORIGINAL', 'CONTROL', 'DIAGNOSTIC'),
                        help='Intel 보존 ZIP이 있는 세 폴더(원본·대조군·추가 진단 순)')
    args = parser.parse_args()
    try:
        baseline = replay(args.baseline)[0] if args.baseline else None
        if args.replay:
            report, methods, limits = replay(args.replay)
        else:
            base, report, methods, limits = fresh(args.runs, parser)
        report['decision'] = 'HOLD'
        if args.intel:
            report['archived_intel'] = intel(args.intel, methods, limits)
        if baseline and 'case_seconds' in report:
            report['baseline'] = compare(baseline, report)
        data = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
        if args.replay:
            print(data)
        else:
            path = base / 'summary.json'
            path.write_text(data + '\n')
            print(path.relative_to(Path.cwd()))
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, BadZipFile, machine.ReplayError,
            tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'AI core 시간 대조 불가: {exc}\n')
    if 'case_seconds' not in report:
        return 2
    return int(any(row['status'] != 'passed' for row in report['runs']))


if __name__ == '__main__':
    raise SystemExit(main())
