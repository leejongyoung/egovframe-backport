"""5.1.0-Beta-2 전체 reactor의 Maven 3.9 로그와 JDK 17 Surefire XML을 대조한다."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from . import phase2
from .reactor43 import BUILD, ROOT, ROW


TOTAL = re.compile(r'\[(?:INFO|WARNING|ERROR)] Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)')
FIELDS = ('tests', 'failures', 'errors', 'skipped')
ENVIRONMENT = re.compile(r'Connection refused|UnknownHostException|NoRouteToHostException|'
                         r'Could not (?:resolve dependencies|transfer artifact)|offline mode|'
                         r'Could not find a valid Docker environment')


def projects(source):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    root = phase2.checked_xml(source / 'pom.xml', tags[phase2.CURRENT['5.1.0-Beta-2']])
    modules = {ROOT: source}
    for node in root.findall('modules/module', phase2.NS):
        path = source / node.text.strip()
        name = ET.parse(path / 'pom.xml').findtext('name', '', phase2.NS)
        if not name or name in modules:
            raise ValueError(f'{path}: 프로젝트 이름 누락 또는 중복')
        modules[name] = path
    return modules


def reactor(lines, modules):
    plan, builds, rows, artifacts = {}, {}, {}, {}
    summary = False
    result = None
    current = None
    for line in lines:
        if not line.startswith(('[INFO]', '[WARNING]', '[ERROR]')):
            continue
        line = line.rstrip()
        if line.startswith('[INFO] Reactor Summary'):
            if summary or line != f'[INFO] Reactor Summary for {ROOT} 5.1.0:':
                raise ValueError('5.1.0 전체 요약 하나만 필요')
            summary = True
        elif summary:
            if match := ROW.fullmatch(line):
                name, version, status = match.groups()
                if version or name in rows or result:
                    raise ValueError(f'{name}: 요약 버전·순서 또는 중복 오류')
                rows[name] = status
            elif line.startswith('[INFO] BUILD '):
                if result:
                    raise ValueError('BUILD 결과 중복')
                result = line.split()[-1]
            elif line.startswith('[ERROR]') and ENVIRONMENT.search(line):
                project = re.search(r' on project ([^: ]+):', line)
                if project and project[1] in artifacts:
                    artifacts[project[1]]['environment'] = True
        elif match := re.fullmatch(r'\[INFO] (\S+) +\[(pom|jar)]', line):
            plan[match[1]] = match[2]
        elif match := BUILD.fullmatch(line):
            name, version, index, total = match.groups()
            if name in builds or version != '5.1.0' or int(total) != len(modules) or name not in plan:
                raise ValueError(f'{name}: 전체 빌드 기록 불일치')
            current = builds[name] = {'index': int(index)}
        elif current is not None:
            if match := re.fullmatch(r'\[INFO] --- clean:\S+:clean \(default-clean\) @ (\S+) ---', line):
                artifacts[match[1]] = current
                current['clean'] = True
            elif match := TOTAL.fullmatch(line):
                if 'counts' in current:
                    raise ValueError(f'{name}: 시험 집계 중복')
                current['counts'] = tuple(map(int, match.groups()))
            elif line == '[INFO] Tests are skipped.':
                current['reason'] = 'tests-skipped'
            elif line == '[INFO] No tests to run.':
                current['reason'] = 'no-tests'
            elif line.startswith('[INFO] --- compiler:'):
                current['phase'] = line.split()[2].split(':')[-1]
            elif line.startswith('[ERROR] COMPILATION ERROR') and 'phase' in current:
                current['reason'] = current['phase']
            elif line.startswith('[ERROR]') and ENVIRONMENT.search(line):
                current['environment'] = True
    if modules.keys() != rows.keys() or list(plan) != list(rows) or next(iter(rows), None) != ROOT:
        raise ValueError('POM·빌드 계획·요약 불일치: ' + str(sorted(modules.keys() ^ rows.keys())))
    if result != ('FAILURE' if 'FAILURE' in rows.values() else 'SUCCESS'):
        raise ValueError('BUILD 결과 누락 또는 불일치')
    # Maven 3.9 -fae: SKIPPED는 [실행 순번/전체 프로젝트]의 분모에만 포함된다.
    started = 0
    for name, status in rows.items():
        if status == 'SKIPPED':
            if name in builds or result == 'SUCCESS':
                raise ValueError(f'{name}: SKIPPED 불일치')
            builds[name] = {'reason': 'reactor-skipped'}
        else:
            started += 1
            if builds.get(name, {}).get('index') != started:
                raise ValueError(f'{name}: 빌드 순번 불일치')
            if status == 'SUCCESS' and 'clean' not in builds[name]:
                raise ValueError(f'{name}: clean 누락')
        builds[name].update(status=status, packaging=plan[name])
    return result, {name: builds[name] for name in rows}


def suite_counts(path, cases):
    suite = ET.parse(path).getroot()
    if suite.tag != 'testsuite' or path.name != f"TEST-{suite.get('name')}.xml":
        raise ValueError(f'{path}: testsuite 이름 불일치')
    java = suite.find("properties/property[@name='java.version']")
    if java is None or java.get('value', '').split('.')[0] != '17':
        raise ValueError(f'{path}: JDK 17 기록 필요')
    counts = Counter()
    for case in suite.iterfind('testcase'):
        counts['tests'] += 1
        outcomes = [node for node in case if node.tag in ('failure', 'error', 'skipped')]
        if not case.get('classname') or not case.get('name') or len(outcomes) > 1:
            raise ValueError(f'{path}: testcase 이름 또는 결과 오류')
        if outcomes:
            node, = outcomes
            counts[{'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}[node.tag]] += 1
            item = {'case': f"{case.get('classname')}#{case.get('name')}", 'outcome': node.tag}
            if node.tag != 'skipped':
                item['type'] = node.get('type')
                item['environment_signal'] = bool(ENVIRONMENT.search(node.text or '') or
                                                  ENVIRONMENT.search(node.get('message', '')))
            cases.append(item)
    for field in FIELDS:
        if suite.get(field) != str(counts[field]):
            raise ValueError(f'{path}: {field} 집계와 testcase 불일치')
    return counts


def classify(build, counts):
    if counts['failures'] or counts['errors']:
        return 'test-issues'
    if build['status'] == 'FAILURE':
        if build.get('reason') in ('compile', 'testCompile'):
            return build['reason']
        return 'environment-signal' if build.get('environment') else 'build-failure'
    if 'reason' in build:
        return build['reason']
    if build['packaging'] == 'pom':
        return 'pom'
    if not counts['tests']:
        return 'empty-xml' if counts['xml'] else 'no-xml'
    if counts['skipped'] == counts['tests']:
        return 'all-skipped'
    return 'partial' if counts['skipped'] else 'passed'


def report(lines, modules):
    result, builds = reactor(lines, modules)
    total = Counter()
    rows = {}
    for name, build in builds.items():
        counts = Counter(dict.fromkeys((*FIELDS, 'xml'), 0))
        cases = []
        for path in sorted((modules[name] / 'target/surefire-reports').glob('TEST-*.xml')):
            counts.update(suite_counts(path, cases))
            counts['xml'] += 1
        if 'counts' in build or counts['xml']:
            if (build.get('counts') != tuple(counts[key] for key in FIELDS) or
                    'reason' in build or build['packaging'] == 'pom'):
                raise ValueError(f'{name}: Surefire 로그와 XML 불일치')
        counts['passed'] = counts['tests'] - counts['failures'] - counts['errors'] - counts['skipped']
        total.update(counts)
        rows[name] = {'reactor': build['status'], 'classification': classify(build, counts),
                      **counts, 'exceptions': cases}
    return {'build': result, 'totals': total, 'projects': rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', type=Path, required=True, help='원본 시험을 실행한 소스 디렉터리')
    parser.add_argument('--log', type=Path, required=True, help='-B -ntp -fae clean verify 전체 로그')
    args = parser.parse_args(argv)
    try:
        with args.log.open(encoding='utf-8') as lines:
            data = report(lines, projects(args.source))
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.exit(1, f'5.1 시험 기록 오류: {exc}\n')
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
