"""macOS Beta-2 AI core의 원본 반복 시험을 실행하거나 보존된 회차의 XML을 대조한다."""

import argparse
from datetime import datetime, timezone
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

from tools import jdks, native_compare, receipt_archive
from verification.runtime.controls.macos_ai import CORE, MODULE, REVISION, TIMEOUT, inventory
from verification.runtime.native import cases, macos


HOST = ('revision', 'macos', 'machine', 'cpu', 'logical_cpu', 'java', 'javac')
ARCH = {'arm64': 'aarch64', 'x86_64': 'x86_64'}
RUNS = range(2, 6)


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
    variants = {**native_compare.RUNS, 'diagnostic': native_compare.DIAGNOSTIC}
    for root, variant in zip(roots, ('original', 'control', 'diagnostic'), strict=True):
        pin = variants[variant]
        record = receipt_archive.approved(pin['id'], pin['attempt'], pins)
        if record['variant'] != variant or record['commit'] != pin['sha']:
            raise ValueError('Intel 실행 구분·커밋 불일치')
        name = f"{variant}-macos-line51-{pin['attempt']}"
        job = record['jobs'][name]
        result, evidence = receipt_archive.read_job(root / f'{name}.zip', record, job, pins['line51'])
        project = result['projects'][CORE]
        if project['xml'] != 22 or project['tests'] != len(methods):
            raise ValueError('Intel AI core 실행 범위 불일치')
        issues = None
        if evidence is not None:
            if variant == 'diagnostic':
                evidence.pop('diagnostic')
            patches = native_compare.patches('line51', diagnostic='macos' if variant == 'diagnostic' else None)
            native_compare.check_cases(evidence, result['projects'], 'macos', 'line51', patches)
            issues = attribute(evidence['issues'], methods, limits)
        results[variant] = dict(run=pin['id'], attempt=pin['attempt'], zip_sha256=job['zip_sha256'],
                                maven_exit=result['exit_code'], project=project, issues=issues)
    return results


def jvm_properties(suite, host):
    expected = {'os.name': 'Mac OS X', 'os.arch': ARCH[host['machine']], 'os.version': host['macos'],
                'java.version': host['java']}
    jvm = {}
    for prop in (*expected, 'java.vendor', 'java.runtime.version', 'file.encoding', 'user.language'):
        nodes = suite.findall(f"properties/property[@name='{prop}']")
        if len(nodes) != 1 or not (value := nodes[0].get('value')):
            raise ValueError('시험 JVM 속성 누락·중복')
        if prop in expected and value != expected[prop]:
            raise ValueError('시험 JVM과 호스트 불일치')
        jvm[prop] = value
    return jvm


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
        current = jvm_properties(suite, host)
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
    rows = []
    for number, original in enumerate(saved['runs'], 1):
        root = base / str(number)
        methods, limits = inventory(root)
        row = measure(root, methods, limits, host, rows[0]['jvm'] if rows else None)
        # 12단계에는 jvm·evidence가 없으므로 XML에서 복원한다.
        for key, value in row.items():
            if key in ('jvm', 'evidence') and key not in original:
                continue
            if original[key] != value:
                raise ValueError('보존 집계와 XML 불일치')
        code = original['maven_exit']
        status = 'failed' if code or row['issues'] else 'passed'
        if type(code) is not int or original['status'] != status:
            raise ValueError('보존 회차 상태 불일치')
        rows.append(dict(row, status=status, maven_exit=code, wall_seconds=original['wall_seconds']))
    report = dict(host, started=saved['started'], planned=planned, runs=rows, case_seconds=summarize(rows, limits))
    return report, methods, limits


def compare(baseline, current):
    if baseline['started'] == current['started']:
        raise ValueError('별도 반복 시험이 필요합니다.')
    if (any(baseline[key] != current[key] for key in HOST)
            or baseline['runs'][0]['jvm'] != current['runs'][0]['jvm']):
        raise ValueError('기준과 현재 반복 시험 환경 불일치')
    delta = {}
    for key, after in current['case_seconds'].items():
        before = baseline['case_seconds'][key]
        # 양쪽 모두 전 회차 통과한 메서드만 중앙값 차이를 계산한다.
        if before['n'] == baseline['planned'] and after['n'] == current['planned']:
            delta[key] = round(after['median'] - before['median'], 6)
    return dict(started=baseline['started'], planned=baseline['planned'], case_seconds=baseline['case_seconds'],
                median_delta_seconds=delta)


def trial(root, mvn, home, host, methods, limits):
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
    repo = Path('build/phase7/maven51').resolve(strict=True)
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
    archive = subprocess.check_output(['git', '--git-dir=build/phase5/runtime/objects.git', 'archive',
                                       REVISION, 'pom.xml', MODULE / 'pom.xml', MODULE / 'src'])
    dest = Path('build/phase13/17')
    dest.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=dest)).resolve()
    rows = []
    report = dict(revision=REVISION, started=datetime.now(timezone.utc).isoformat(), planned=count,
                  macos=platform.mac_ver()[0], machine=platform.machine(), logical_cpu=os.cpu_count(),
                  cpu=subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip(),
                  java=java, javac=jdks.version(home / 'bin/javac', jdks.JAVAC), runs=rows)
    for number in range(1, count + 1):
        root = base / str(number)
        root.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive)) as source:
            source.extractall(root, filter='data')
        methods, limits = inventory(root)
        rows.append(trial(root, mvn, home, report, methods, limits))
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
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, BadZipFile, subprocess.SubprocessError) as exc:
        parser.exit(2, f'AI core 시간 대조 불가: {exc}\n')
    if 'case_seconds' not in report:
        return 2
    return int(any(row['status'] != 'passed' for row in report['runs']))


if __name__ == '__main__':
    raise SystemExit(main())
