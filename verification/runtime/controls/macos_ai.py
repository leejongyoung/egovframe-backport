"""Beta-2 AI core의 시간 제한과 macOS 시험 근거를 대조한다. 시험은 실행하지 않는다."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from verification.runtime.native import cases


REVISION = '617153f5854ed707b93a3783f2b95743035460b1'
CORE = 'org.egovframe.rte.ai.core'
MODULE = Path('AI') / CORE
TEST = re.compile(r'@Test\s+(?:@DisplayName\(".*"\)\s+)?void (\w+)\((?:@TempDir Path dir)?\)')
LIMIT = re.compile(r'assertTimeoutPreemptively\((?:java\.time\.)?Duration\.ofSeconds\((\d+)\)')
TIMEOUT = 'org.junit.jupiter.api.AssertTimeoutPreemptively$ExecutionTimeoutException'
PATCH = Path(__file__).with_name('beta-offline-io.patch')


def inventory(source):
    base = source / MODULE / 'src/test/java' / CORE.replace('.', '/')
    digest = sha256()
    methods, limits = set(), {}
    for path in sorted(base.rglob('*.java')):
        name = path.relative_to(base).as_posix()
        data = path.read_bytes()
        digest.update(name.encode() + b'\0')
        digest.update(data)
        text = data.decode()
        owner = CORE + '.' + name.removesuffix('.java').replace('/', '.')
        for match in TEST.finditer(text):
            key = owner + '#' + match[1]
            methods.add(key)
            end = text.index('\n\t}', match.end())
            if limit := LIMIT.search(text, match.end(), end):
                limits[key] = {'assert_line': text.count('\n', 0, limit.start()) + 1,
                               'seconds_per_call': int(limit[1])}
    if (digest.hexdigest() != '37e0b63729e101f74c811318cbc38f477d35f7decb98d5a722c2b237b0f6a39d'
            or len(methods) != 134 or len(limits) != 4):
        raise ValueError('Beta-2 AI core 원본 불일치')
    return methods, limits


def reference(source, methods, limits):
    # 보존된 Apple Silicon 기본 시험만 사용한다. XML 시간은 메서드 전체 시간이다.
    observed, times = set(), {}
    suites = {key.partition('#')[0] for key in methods}
    for path in (source / MODULE / 'target/surefire-reports').glob('TEST-*.xml'):
        root = ET.parse(path).getroot()
        owner = root.get('name')
        if (root.tag != 'testsuite' or owner not in suites or path.name != f'TEST-{owner}.xml'
                or root.find("properties/property[@name='test']") is not None
                or any(root.get(k, '0') != '0' for k in ('errors', 'failures', 'skipped', 'flakes'))):
            raise ValueError('기준 보고서·결과 불일치')
        suites.remove(owner)
        for prop, value in [('os.name', 'Mac OS X'), ('os.arch', 'aarch64'), ('java.version', '17.0.21.1')]:
            props = root.findall(f"properties/property[@name='{prop}']")
            if len(props) != 1 or props[0].get('value') != value:
                raise ValueError('기준 JVM 불일치')
        rows = root.findall('testcase')
        if root.get('tests') != str(len(rows)):
            raise ValueError('기준 사례 수 불일치')
        for case in rows:
            key = owner + '#' + case.get('name', '').removesuffix('(Path)')
            if (case.get('classname') != owner or key in observed or 'status' in case.attrib
                    or any(node.tag not in ('system-out', 'system-err') for node in case)):
                raise ValueError('기준 시험 미통과 또는 사례 불일치')
            observed.add(key)
            if key in limits:
                time = case.get('time', '')
                if not re.fullmatch(r'\d+(?:\.\d+)?', time):
                    raise ValueError('메서드 시간 누락')
                times[key] = time
    if suites or observed != methods:
        raise ValueError('기준 시험 누락·추가')
    return {'reference': 'macOS-aarch64', 'passed': len(observed), 'case_seconds': times}


def control(base, methods, limits):
    revision = json.loads((base / 'revision.json').read_bytes())
    result = json.loads((base / 'work/result.json').read_bytes())
    evidence = json.loads((base / 'work/cases.json').read_bytes())
    patch = sha256(PATCH.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    if (revision['commit'] != REVISION or revision['LINE'] != 'line51' or revision['RUNNER_OS'] != 'macOS'
            or revision['RUNNER_ARCH'] != 'X64' or result['line'] != 'line51' or result['stage'] != 'report'
            or (result['status'], result['build'], result['exit_code']) not in (
                ('success', 'SUCCESS', 0), ('maven-failure', 'FAILURE', 1))
            or evidence['patches'] != {PATCH.name: patch} or evidence['windows43'] != []):
        raise ValueError('macOS Intel 대조군 불일치')
    issues, counts = {}, Counter()
    for row in evidence['issues']:
        if row['module'] != CORE:
            continue
        key = row['classname'] + '#' + row['name']
        status = row['status']
        if key not in methods or key in issues or status not in cases.OUTCOMES:
            raise ValueError('AI core 사례 식별자·결과 불일치')
        counts[cases.OUTCOMES[status]] += 1
        line = row.get('line')
        if line is not None and (type(line) is not int or not 1 <= line <= 99999):
            raise ValueError('시험 원본 행 번호 오류')
        kind = cases.exception_type(row['type'])
        cause = cases.exception_type(row.get('cause', ''))
        timed_out = (key in limits and status == 'failure' and kind == 'org.opentest4j.AssertionFailedError'
                     and cause == TIMEOUT and line in (None, limits[key]['assert_line']))
        issues[key] = dict(status=status, line=line, type=kind, cause=cause, junit_timeout_signal=timed_out)
    project = result['projects'][CORE]
    failed = counts['failures'] + counts['errors'] > 0
    if (project['tests'] != len(methods) or project['xml'] != 22 or project['passed'] != len(methods) - len(issues)
            or any(project[field] != counts[field] for field in cases.OUTCOMES.values())
            or project['reactor'] != ('FAILURE' if failed else 'SUCCESS') or (failed and not result['exit_code'])):
        raise ValueError('AI core 사례와 전체 집계 불일치')
    return dict(run=revision['GITHUB_RUN_ID'], attempt=revision['GITHUB_RUN_ATTEMPT'],
                maven_exit=result['exit_code'], project=project, issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path, help='Beta-2 AI core 원본이 있는 루트')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--reference', action='store_true', help='같은 루트에 남은 8단계 기본 시험 XML 대조')
    group.add_argument('--control', type=Path, help='검증한 macOS line51 대조군의 압축 해제 루트')
    args = parser.parse_args()
    try:
        methods, limits = inventory(args.source)
        report = (reference(args.source, methods, limits) if args.reference
                  else control(args.control, methods, limits))
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as exc:
        parser.exit(2, f'AI core 시험 대조 불가: {type(exc).__name__}\n')
    print(json.dumps(dict(revision=REVISION, limits=limits, **report), indent=2, sort_keys=True))
    return int(not args.reference and bool(report['maven_exit'] or report['issues']))


if __name__ == '__main__':
    raise SystemExit(main())
