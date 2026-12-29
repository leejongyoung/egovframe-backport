"""macOS에서 Beta-2 AI core 전체를 새 작업 공간마다 한 번씩 실행한다."""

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

from tools import jdks
from verification.runtime.controls.macos_ai import MODULE, REVISION, TIMEOUT, inventory
from verification.runtime.native import cases, macos


def measure(root, methods, limits, java):
    issues = {}
    for row in cases.collect(root, 'line51')['issues']:
        key = row['classname'] + '#' + row['name']
        timeout = (key in limits and row['status'] == 'failure'
                   and row['type'] == 'org.opentest4j.AssertionFailedError'
                   and row.get('cause') == TIMEOUT and row.get('line') in (None, limits[key]['assert_line']))
        issues[key] = 'junit_timeout_signal' if timeout else row['status']
    seen, timed = set(), {}
    for xml in (root / MODULE / 'target/surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(xml).getroot()
        for prop, value in [('os.name', 'Mac OS X'), ('java.version', java)]:
            props = suite.findall(f"properties/property[@name='{prop}']")
            if len(props) != 1 or props[0].get('value') != value:
                raise ValueError('시험 JVM 불일치')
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
    if seen != methods:
        raise ValueError('시험 누락')
    return dict(passed=len(seen) - len(issues), issues=issues, timed=timed,
                timeout_signals=list(issues.values()).count('junit_timeout_signal'))


def trial(root, archive, mvn, home, java):
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        source.extractall(root, filter='data')
    methods, limits = inventory(root)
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
        result.update(measure(root, methods, limits, java))
    except (ValueError, KeyError, ET.ParseError) as exc:
        return dict(result, status='incomplete', reason=type(exc).__name__)
    return dict(result, status='failed' if code or result['issues'] else 'passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--runs', type=int, choices=range(2, 6), default=3, help='사전에 정한 직렬 실행 횟수')
    args = parser.parse_args()
    jdk = next(jdks.discover({17}), None)
    if platform.system() != 'Darwin' or not jdk:
        parser.error('macOS와 JDK 17이 필요합니다.')
    _, java, home = jdk
    mvn = Path(os.environ.get('MVN', '')).resolve()
    if not mvn.is_file() or not (mvn.parent.parent / 'lib/maven-core-3.9.16.jar').is_file():
        parser.error('Maven 3.9.16의 bin/mvn을 MVN으로 지정하세요.')
    archive = subprocess.check_output(['git', '--git-dir=build/phase5/runtime/objects.git', 'archive',
                                       REVISION, 'pom.xml', MODULE / 'pom.xml', MODULE / 'src'])
    dest = Path('build/phase12/18')
    dest.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=dest)).resolve()
    rows = []
    report = dict(revision=REVISION, started=datetime.now(timezone.utc).isoformat(), planned=args.runs,
                  macos=platform.mac_ver()[0], machine=platform.machine(), logical_cpu=os.cpu_count(),
                  cpu=subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip(),
                  java=java, javac=jdks.version(home / 'bin/javac', jdks.JAVAC), runs=rows)
    for number in range(1, args.runs + 1):
        root = base / str(number)
        root.mkdir()
        rows.append(trial(root, archive, mvn, home, java))
        if rows[-1]['status'] in ('process_timeout', 'incomplete'):
            break
    durations = {}
    for row in rows:
        for key, case in row.get('timed', {}).items():
            durations.setdefault(key, []).append(case['seconds'])
    report['case_seconds'] = {key: dict(n=len(xs), minimum=min(xs), median=median(xs), maximum=max(xs))
                              for key, xs in durations.items()}
    path = base / 'summary.json'
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(path.relative_to(Path.cwd()))
    if rows[-1]['status'] in ('process_timeout', 'incomplete'):
        return 2
    return int(any(row['status'] != 'passed' for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
