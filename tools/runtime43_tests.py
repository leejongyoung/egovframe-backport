"""4.3.2 태그의 기본 JUnit 4 대상과 한 번의 Maven 3.9 배치 로그·JDK 8 XML을 대조한다."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from . import phase2, reactor43, review_packet, validation_inputs
from .reactor51 import FIELDS, TOTAL, ENVIRONMENT

# v4.3.2-Final: validation 이외의 모듈 POM 29개와 시험 Java 395개 (update_tree 순서).
TEST_INPUTS = 'cef24debbabd98f4f2ad06956cfcbf128f45f5b71c91a6f17f0a5f8220607a41'
SERVICES = {'org.egovframe.rte.' + suffix for suffix in (
    'fdl.access', 'psl.data.mongodb', 'psl.reactive.cassandra', 'psl.reactive.mongodb', 'psl.reactive.redis')}
METHOD = re.compile(r'^\s*@Test\b[^;{}]*?public\s+void\s+(\w+)\s*\(', re.M)
NETWORK = re.compile(r'ConnectException|UnknownHostException|SocketTimeoutException|MongoTimeoutException|AllNodesFailedException|'
                     r'RedisConnectionFailureException|SSLHandshakeException|Operation not permitted')


def inventory(source, kind):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pom = phase2.checked_xml(source / 'pom.xml', tags[phase2.CURRENT['4.3.2']])
    paths = {reactor43.ROOT: source}
    for node in pom.findall('modules/module', phase2.NS):
        path = source / node.text.strip()
        paths[path.name] = path
    validation = paths[reactor43.VALIDATION]
    if kind == 'derived':
        field = validation / 'src/main/resources' / (validation_inputs.FIELD + '.class')
        if not field.is_file() or field.read_bytes()[:4] != b'\xca\xfe\xba\xbe':
            raise ValueError('파생본 validation 리소스에 FieldChecks.class 보충 근거 필요')
    else:
        validation_inputs.module_files(validation)
        if any((validation / 'target/classes').rglob('*.class')):
            raise ValueError('원본 validation에 없는 클래스: 파생본과 구분 필요')
    hashes, rows = {}, {}
    for name, path in paths.items():
        if name not in (reactor43.ROOT, reactor43.VALIDATION):
            child = path / 'pom.xml'
            hashes[child.relative_to(source).as_posix()] = hashlib.sha256(child.read_bytes()).hexdigest()
        tests = path / 'src/test'
        suites, excluded, helpers, enclosed = {}, {}, [], {}
        files = list((tests / 'java').rglob('*.java'))
        for file in sorted(files):
            data = file.read_bytes()
            hashes[file.relative_to(source).as_posix()] = hashlib.sha256(data).hexdigest()
            text = data.decode()
            methods = METHOD.findall(text)
            if not methods:
                if file.match('*Test.java'):
                    helpers.append(file.stem)
                continue
            package = re.search(r'^\s*package\s+([\w.]+);', text, re.M)
            if not package:
                raise ValueError(f'{file.name}: 시험 패키지 누락')
            suite = f'{package[1]}.{file.stem}'
            target = suites if file.match('*Test.java') and not file.name.startswith('Abstract') else excluded
            target[suite] = methods
            if '@RunWith(Enclosed.class)' in text:
                pieces = re.split(r'public\s+static\s+class\s+(\w+)\s*\{', text)
                enclosed[suite] = {method: f'{suite}${nested}' for nested, block in zip(pieces[1::2], pieces[2::2])
                                   for method in METHOD.findall(block)}
                if len(enclosed[suite]) != len(methods):
                    raise ValueError(f'{suite}: 중첩 시험 메서드 구분 불가')
        rows[name] = {'packaging': 'pom' if path == source or path.parent.name == 'Parent' else 'jar',
                      'java': len(files), 'resources': sum(p.is_file() for p in (tests / 'resources').rglob('*')),
                      'suites': suites, 'enclosed': enclosed, 'excluded': excluded, 'without_test': helpers}
    digest = hashlib.sha256()
    for name, sha in sorted(hashes.items()):
        validation_inputs.update_tree(digest, name, sha)
    if digest.hexdigest() != TEST_INPUTS:
        raise ValueError('4.3.2 시험 Java·모듈 POM 목록 또는 SHA-256 불일치')
    return paths, rows


def reactor(text, modules, exit_code, control=False):
    title = '[INFO] Reactor Summary' + (f' for {reactor43.ROOT} 4.3.2:' if control else ':')
    if text.count('[INFO] Reactor Summary') != 1 or title + '\n' not in text:
        raise ValueError('요청 범위와 일치하는 단일 Reactor Summary 필요')
    body, summary = text.split(title + '\n')
    rows = reactor43.summary_rows(summary, modules.keys(), control)
    result = 'FAILURE' if 'FAILURE' in rows.values() else 'SUCCESS'
    if (re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M) != [result] or
            f'[INFO] BUILD {result}\n' not in summary or exit_code != int(result == 'FAILURE')):
        raise ValueError('BUILD 결과·프로젝트 상태·종료 코드 불일치')
    plan = re.findall(r'^\[INFO] (\S+) +\[(pom|jar)]$', body, re.M)
    starts = list(reactor43.BUILD.finditer(body))
    active = [name for name, status in rows.items() if status != 'SKIPPED']
    if (plan != [(name, modules[name]['packaging']) for name in rows] or
            [m[1] for m in starts] != active or (result == 'SUCCESS' and len(active) != len(rows))):
        raise ValueError('POM·빌드 계획·실행·요약 불일치')
    builds = {name: {'reactor': status} for name, status in rows.items()}
    # Maven 3.9 -fae의 [n/total]은 SKIPPED를 분모에만 포함한다.
    environment = {m[1] for line in summary.splitlines() if ENVIRONMENT.search(line)
                   if (m := re.search(r' on project ([^: ]+):', line))}
    for i, start in enumerate(starts):
        name, version, index, total = start.groups()
        if (version, index, total) != (reactor43.project_version(name), str(i + 1), str(len(rows))):
            raise ValueError(f'{name}: 버전·순번 불일치')
        block = body[start.end():starts[i + 1].start() if i + 1 < len(starts) else len(body)]
        build = builds[name]
        for line in block.splitlines():
            if match := TOTAL.fullmatch(line.rstrip()):
                if 'counts' in build:
                    raise ValueError(f'{name}: 시험 집계 중복')
                build['counts'] = tuple(map(int, match.groups()))
            elif line.startswith('[INFO] --- compiler:'):
                build['phase'] = line.split()[2].split(':')[-1]
            elif re.fullmatch(r'\[INFO] --- surefire:\S+:test \(default-test\) @ ' + re.escape(name) + ' ---', line):
                build['phase'] = 'test'
            elif line in ('[INFO] Tests are skipped.', '[INFO] No tests to run.'):
                build['reason'] = 'tests-skipped' if 'skipped' in line else 'no-tests'
        if rows[name] == 'FAILURE':
            if name == reactor43.MVC and reactor43.FAILURE.search(summary):
                build['reason'] = 'fieldchecks-compile'
            elif name in environment:
                build['reason'] = 'environment-signal'
            elif '[ERROR] COMPILATION ERROR' in block and build.get('phase') in ('compile', 'testCompile'):
                build['reason'] = build['phase']
    return result, builds


def suite_counts(path, methods, exceptions, enclosed):
    suite = ET.parse(path).getroot()
    name = suite.get('name')
    if suite.tag != 'testsuite' or path.name != f'TEST-{name}.xml':
        raise ValueError(f'{path.name}: testsuite 이름 불일치')
    props = {node.get('name'): node.get('value', '') for node in suite.findall('properties/property')}
    if not props.get('java.version', '').startswith('1.8.') or 'test' in props:
        raise ValueError(f'{name}: JDK 8 기본 선택 실행 필요')
    if not props.get('basedir') or Path(props['basedir']).resolve() != path.parents[2].resolve():
        raise ValueError(f'{name}: Surefire 실행 디렉터리와 XML 위치 불일치')
    counts, seen = Counter(), set()
    for case in suite.findall('testcase'):
        method = case.get('name')
        outcomes = [node for node in case if node.tag not in ('system-out', 'system-err')]
        owner = enclosed.get((method or '').partition('[')[0], name)
        if not method or case.get('classname') != owner or method in seen or len(outcomes) > 1:
            raise ValueError(f'{name}: testcase 이름·중복·결과 오류')
        seen.add(method)
        counts['tests'] += 1
        if outcomes:
            node, = outcomes
            key = {'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}.get(node.tag)
            if not key:
                raise ValueError(f'{name}: 알 수 없는 결과 {node.tag}')
            counts[key] += 1
            detail = (node.text or '') + ' ' + node.get('message', '')
            exceptions.append({'case': f'{owner}#{method}', 'outcome': node.tag, 'type': node.get('type'),
                               'environment_signal': bool(ENVIRONMENT.search(detail) or NETWORK.search(detail))})
    if any(suite.get(key) != str(counts[key]) for key in FIELDS):
        raise ValueError(f'{name}: XML 집계와 testcase 불일치')
    observed = {method.partition('[')[0] for method in seen}
    if observed - set(methods) and not (counts['errors'] or counts['failures']):
        raise ValueError(f'{name}: 소스와 다른 시험 메서드')
    return counts, sorted(set(methods) - observed)


def project(path, module, build):
    counts = Counter(dict.fromkeys((*FIELDS, 'xml'), 0))
    exceptions, missing = [], dict(module['suites'])
    for file in sorted((path / 'target/surefire-reports').glob('TEST-*.xml')):
        suite = file.stem.removeprefix('TEST-')
        if suite not in missing:
            raise ValueError(f'{file.name}: 기본 대상 밖의 XML')
        cases, absent = suite_counts(file, missing.pop(suite), exceptions, module.get('enclosed', {}).get(suite, {}))
        if absent:
            missing[suite] = absent
        counts.update(cases)
        counts['xml'] += 1
    if 'counts' in build or counts['xml']:
        if (build.get('counts') != tuple(counts[key] for key in FIELDS) or build.get('phase') != 'test' or
                build.get('reason') in ('tests-skipped', 'no-tests') or build['reactor'] in ('SKIPPED', 'EXCLUDED')):
            raise ValueError(f'{path.name}: Surefire 실행·로그와 XML 불일치')
    counts['passed'] = counts['tests'] - counts['failures'] - counts['errors'] - counts['skipped']
    if counts['failures'] or counts['errors']:
        state = 'test-issues'
    elif build['reactor'] == 'FAILURE':
        state = build.get('reason', 'build-failure')
    elif build['reactor'] != 'SUCCESS':
        state = 'reactor-' + build['reactor'].lower()
    elif build.get('reason') == 'tests-skipped':
        state = 'tests-skipped'
    elif not module['suites']:
        state = 'pom' if module['packaging'] == 'pom' else 'no-test-source'
    elif missing:
        state = build.get('reason', 'incomplete')
    elif counts['skipped']:
        state = 'partial' if counts['passed'] else 'all-skipped'
    else:
        state = 'passed'
    return {'reactor': build['reactor'], 'classification': state, **counts,
            'missing': missing, 'exceptions': exceptions}


def report(source, kind, text=None, exit_code=None, exclude_services=False):
    paths, modules = inventory(source, kind)
    metadata = Counter()
    for row in modules.values():
        metadata.update(java=row['java'], resources=row['resources'], suites=len(row['suites']),
                        methods=sum(map(len, row['suites'].values())), excluded=len(row['excluded']),
                        excluded_methods=sum(map(len, row['excluded'].values())), without_test=len(row['without_test']))
    data = {'kind': kind, 'inventory': metadata}
    if text is None:
        return {**data, 'projects': modules}
    excluded = set(SERVICES) if exclude_services else set()
    if kind == 'control':
        excluded.add(reactor43.VALIDATION)
    active = {name: row for name, row in modules.items() if name not in excluded}
    result, builds = reactor(text, active, exit_code, kind == 'control')
    projects, totals = {}, Counter()
    for name, module in modules.items():
        row = project(paths[name], module, builds.get(name, {'reactor': 'EXCLUDED'}))
        projects[name] = row
        totals.update({key: row[key] for key in (*FIELDS, 'passed', 'xml')})
        totals['missing_methods'] += sum(map(len, row['missing'].values()))
    complete = (result == 'SUCCESS' and not exclude_services and totals['passed'] > 0 and
                all(p['classification'] in ('passed', 'pom', 'no-test-source')
                    for name, p in projects.items() if name not in excluded))
    return {**data, 'build': result, 'exit_code': exit_code, 'complete': complete,
            'totals': totals, 'projects': projects}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path, help='별도로 푼 루트 또는 시험 실행 트리')
    parser.add_argument('--kind', choices=('original', 'derived', 'control'), default='original',
                        help='태그 원본 / validation 보충 / validation 모듈 제외')
    parser.add_argument('--log', type=Path, help='-B -ntp -fae test 전체 로그')
    parser.add_argument('--exit-code', type=int, choices=(0, 1), help='해당 Maven 종료 코드')
    parser.add_argument('--exclude-services', action='store_true', help='서버 관련 5개 모듈을 -pl로 제외한 부분 실행')
    parser.add_argument('--output', type=Path, help='저장소 build/ 아래의 입력 밖 JSON')
    args = parser.parse_args(argv)
    if (args.log is None) != (args.exit_code is None) or (args.exclude_services and not args.log):
        parser.error('--log와 --exit-code를 함께 지정하세요. --exclude-services도 실행 로그가 필요합니다.')
    try:
        data = report(args.source, args.kind, args.log.read_text(encoding='utf-8') if args.log else None,
                      args.exit_code, args.exclude_services)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            target = review_packet.local_file(phase2.ROOT, args.output, '.json')
            if target.is_relative_to(args.source.resolve()) or (args.log and target == args.log.resolve()):
                raise ValueError('입력과 출력 경로를 분리하세요.')
            review_packet.save(target, encoded.encode())
        else:
            print(encoded, end='')
    except (ValueError, OSError, ET.ParseError) as exc:
        parser.exit(2, f'4.3.2 시험 근거 오류: {exc}\n')
    if args.log and not data['complete']:
        parser.exit(1)


if __name__ == '__main__':
    main()
