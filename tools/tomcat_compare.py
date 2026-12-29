"""같은 기준 JVM에서 내장 Tomcat 기준판과 직전판의 Servlet 시험을 대조합니다."""

import argparse
import csv
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import mkdtemp

from . import jdks, matrix

PROJECT = jdks.MATRIX.parent / 'tomcat'
ROOT = PROJECT.parents[1]
BUILD = ROOT / 'build/phase6/18'
# Check the baseline independently of the Maven defaults. Override only the previous release.
PINS = {
    'line43': ('5.3.39-egov.2', '9.0.125', '9.0.124'),
    'line51': ('6.2.19-egov.2', '10.1.63', '10.1.62'),
}
TESTS = {
    'TomcatTest.containerAndSpringUseTheSelectedServletApi',
    'TomcatTest.koreanPathAndQueryReachSpringAndReturnUtf8Text',
    'TomcatTest.unmappedPathReturnsNotFound',
}


def read_runtime(folder, row, tomcat, spring):
    reports = list((folder / 'surefire-reports').glob('TEST-*.xml'))
    if len(reports) != 1:
        raise ValueError('시험 XML 누락 또는 중복')
    try:
        root = ET.parse(reports[0]).getroot()
    except (ET.ParseError, LookupError, ValueError) as exc:
        raise ValueError('시험 XML 형식 오류') from exc
    run = matrix.Run(**row)
    run.read_suite(root)
    if run.issues or run.tests != TESTS:
        raise ValueError('실행환경·JVM·시험 목록 또는 시험 결과 오류')
    for key, expected in [('tomcat.version', tomcat), ('egov.framework', spring)]:
        values = [p.get('value') for p in root.findall(f"properties/property[@name='{key}']")]
        if values != [expected]:
            raise ValueError(f'{key} 지정값 불일치 또는 누락·중복')
    markers = [line for node in root.iter('system-out') for line in (node.text or '').splitlines()
               if line.startswith('EGOV_TOMCAT_RUNTIME ')]
    if markers != [f'EGOV_TOMCAT_RUNTIME Apache Tomcat/{tomcat} {spring}']:
        raise ValueError('실제 Tomcat·Spring Web 버전 불일치 또는 기록 누락·중복')
    return next(iter(run.versions))


def compare(output, row, failed):
    profile = row['profile']
    spring, baseline, previous = PINS[profile]
    lines = [f"## {row['line']} · JDK {row['test_jdk']} · Spring Web {spring}", '',
             '| 구분 | 대상 Tomcat | 시험 JVM | 결과 |', '| --- | --- | --- | --- |']
    runtimes = []
    for label, version in [('기준', baseline), ('직전', previous)]:
        folder = output / f'{profile}-{version}'
        runtime = '—'
        if version in failed:
            result = 'Maven 실패 · maven.log 확인'
        else:
            try:
                runtime = read_runtime(folder, row, version, spring)
            except ValueError as exc:
                result = f'미통과 · {exc}'
            else:
                runtimes.append(runtime)
                result = '3/3 통과 · 서버·Servlet 확인, 200·UTF-8, 404'
        lines.append(f'| {label} | {version} | {runtime} | {result} |')
    ok = len(runtimes) == 2 and runtimes[0] == runtimes[1]
    verdict = '정상 동작 일치' if ok else ('시험 JVM 버전 불일치' if len(runtimes) == 2 else '비교 불가')
    return [*lines, '', f'**{verdict}**', ''], ok


def run(profiles):
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        rows = {r['profile']: r for r in csv.DictReader(stream) if r['scope'] == 'baseline'}
    if missing := set(profiles) - rows.keys():
        raise ValueError(f'기준 JDK 조합 누락: {sorted(missing)}')
    required = {int(rows[p]['test_jdk']) for p in profiles}
    homes = {}
    for major, _, home in jdks.discover(required):
        homes.setdefault(major, home)
        if required == homes.keys():
            break
    if missing := required - homes.keys():
        raise ValueError(f'필요한 JDK 미설치: {sorted(missing)}')

    BUILD.mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix='run-', dir=BUILD))
    print(f'결과: {output.relative_to(ROOT)}', flush=True)
    settings = output / 'settings.xml'
    settings.write_text('<settings/>\n', encoding='utf-8')
    lines = ['# 내장 Tomcat 정상 요청 비교', '']
    passed = True
    for profile in profiles:
        row = rows[profile]
        home = homes[int(row['test_jdk'])]
        env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / 'bin') + os.pathsep + os.environ['PATH'])
        _, baseline, previous = PINS[profile]
        failed = set()
        for version in (baseline, previous):
            folder = output / f'{profile}-{version}'
            folder.mkdir()
            print(f'== {folder.name} ==', flush=True)
            cmd = ['mvn', '-B', '-ntp', '-s', settings, '-gs', settings, f'-P{profile}', f'-Dtomcat.output={folder}']
            if version == previous:
                cmd.append(f'-Dtomcat.version={version}')
            with (folder / 'maven.log').open('wb') as log:
                proc = subprocess.run([*cmd, 'test'], cwd=PROJECT, env=env, stdout=log, stderr=subprocess.STDOUT)
            if proc.returncode:
                failed.add(version)
        section, ok = compare(output, row, failed)
        lines.extend(section)
        passed &= ok
    lines.append('시험한 정상 요청만 비교했다. 운영 환경 호환성이나 보안 조치 효과를 판정하지 않는다.')
    text = '\n'.join(lines)
    (output / 'summary.md').write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)
    return passed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=PINS, help='한 계열만 비교 (기본: 두 계열)')
    args = parser.parse_args(argv)
    try:
        return int(not run([args.profile] if args.profile else PINS))
    except (ValueError, OSError) as exc:
        print(f'Tomcat 비교 실패: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
