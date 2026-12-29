"""로컬 전체 reactor의 Maven 기록과 모든 Surefire 사례를 대조해 비식별 영수증을 만든다."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from tools import native_compare, phase2, provenance, reactor43, reactor51, review_packet, runtime43_tests
from . import cases


EXECUTION = 'egovframe.backport.execution'
RUN_ID = re.compile(r'(?:native-[0-9a-f]{32}|egov51-[0-9a-f]{24}:default)')
COUNTS = native_compare.run.COUNTS


def platform(suite, line, run_id):
    props = {}
    for prop in suite.findall('properties/property'):
        key = prop.get('name')
        if key in (EXECUTION, 'java.version', 'os.name', 'os.arch', 'test'):
            if key in props or key == 'test':
                raise ValueError('중복 속성 또는 선별 시험')
            props[key] = prop.get('value', '')
    system = props['os.name']
    if re.fullmatch(r'Windows (?:Server )?\d+(?:\.\d+)?', system):
        system = 'windows'
    else:
        system = {'Linux': 'linux', 'Mac OS X': 'macos'}[system]
    arch = props['os.arch']
    version = props['java.version']
    if (props[EXECUTION] != run_id or arch not in ('aarch64', 'arm64', 'amd64', 'x86_64')
            or not re.fullmatch(r'1\.8\.0_\d+' if line == 'line43' else r'17(?:\.\d+)*', version)):
        raise ValueError('실행 ID·아키텍처·JDK 불일치')
    return system, arch, version


def skip_reason(node, owner, method):
    message = node.get('message', '')
    if re.fullmatch(r'Disabled on operating system: (?:Linux|Mac OS X|Windows(?: Server)? \d+)', message):
        return 'os-condition'
    if message == 'got: <false>, expected: is <true>':
        if owner == cases.WINDOWS_CLASS and method in cases.WINDOWS_METHODS:
            return 'windows-assumption'
        return 'assumption'
    return 'other' if message or node.text or node.get('type') else 'unspecified'


def read_suite(path, line, run_id, seen):
    suite = ET.parse(path).getroot()
    name = suite.get('name', '')
    if (suite.tag != 'testsuite' or not cases.CLASS_NAME.fullmatch(name) or path.name != f'TEST-{name}.xml'
            or suite.get('flakes', '0') != '0' or any(child.tag not in (
                'properties', 'testcase', 'system-out', 'system-err') for child in suite)):
        raise ValueError('시험 묶음 또는 재시도 기록 오류')
    host = platform(suite, line, run_id)
    rows = []
    counts = Counter(dict.fromkeys(reactor51.FIELDS, 0))
    for case in suite.iterfind('testcase'):
        owner, raw = case.get('classname', ''), case.get('name', '')
        method = cases.METHOD.fullmatch(raw)
        if (not method or not cases.CLASS_NAME.fullmatch(owner) or not (owner == name or owner.startswith(name + '$'))
                or (owner, raw) in seen or 'status' in case.attrib):
            raise ValueError('사례 식별자·상태 오류')
        seen.add((owner, raw))
        row = dict(classname=owner, name=method[1], status='passed')
        if raw != method[1]:
            # 매개변수·표시명은 내보내지 않되 순서가 바뀌어도 같은 호출을 구별한다.
            row['invocation_sha256'] = sha256(raw.encode()).hexdigest()
        outcomes = [node for node in case if node.tag not in ('system-out', 'system-err')]
        if outcomes:
            if len(outcomes) != 1 or outcomes[0].tag not in cases.OUTCOMES:
                raise ValueError('중복·재시도 또는 미확인 결과')
            node, = outcomes
            row['status'] = node.tag
            counts[cases.OUTCOMES[node.tag]] += 1
            if node.tag == 'skipped':
                row['reason'] = skip_reason(node, owner, method[1])
        rows.append(row)
    counts['tests'] = len(rows)
    if not rows or any(suite.get(key) != str(value) for key, value in counts.items()):
        raise ValueError('XML 집계와 사례 불일치')
    counts['passed'] = len(rows) - counts['failures'] - counts['errors'] - counts['skipped']
    return host, dict(name=name, counts=counts, cases=rows)


def reactor(source, line, text, code):
    if line == 'line43':
        tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
        pom = phase2.checked_xml(source / 'pom.xml', tags[phase2.CURRENT['4.3.2']])
        paths = {reactor43.ROOT: source}
        for node in pom.findall('modules/module', phase2.NS):
            path = source / node.text.strip()
            paths[path.name] = path
        plan = {name: dict(packaging='pom' if path == source or path.parent.name == 'Parent' else 'jar')
                for name, path in paths.items()}
        result, builds = runtime43_tests.reactor(text.replace('\\', '/'), plan, code, require_clean=True)
        for name, build in builds.items():
            build.update(status=build['reactor'], **plan[name])
    else:
        paths = reactor51.projects(source)
        result, builds = reactor51.reactor(text.splitlines(), paths)
    if paths.keys() != native_compare.PROJECTS[line] or code != int(result == 'FAILURE'):
        raise ValueError('전체 프로젝트·종료 코드 불일치')
    return result, paths, builds


def project(path, line, run_id, build, hosts):
    suites, seen = [], set()
    counts = Counter(dict.fromkeys(COUNTS, 0))
    for xml in sorted((path / 'target/surefire-reports').glob('TEST-*.xml')):
        if xml.resolve() != xml:
            raise ValueError('외부 XML 참조')
        host, suite = read_suite(xml, line, run_id, seen)
        hosts.add(host)
        counts.update(suite['counts'])
        suites.append(suite)
    counts['xml'] = len(suites)
    state = build['status']
    if suites or 'counts' in build:
        if (build.get('counts') != tuple(counts[k] for k in reactor51.FIELDS) or not suites
                or 'reason' in build or state == 'SKIPPED' or build['packaging'] != 'jar'
                or (line == 'line43' and build.get('phase') != 'test')
                or (state == 'SUCCESS' and (counts['errors'] or counts['failures']))):
            raise ValueError('Maven·XML 시험 집계 불일치')
    if state == 'SKIPPED':
        kind = 'reactor-skipped'
    elif state == 'FAILURE' and not suites:
        kind = build.get('reason', 'build-failure')
    else:
        kind = reactor51.classify(build, counts)
    return dict(reactor=state, classification=kind, **counts, suites=suites)


def collect(run, line):
    run = run.resolve(strict=True)
    source = run / 'source'
    status = native_compare.read_bytes(run / 'maven.status').decode('ascii').splitlines()
    if status not in (['0'], ['1']):
        raise ValueError('Maven 종료 코드 오류')
    code = int(status[0])
    log = native_compare.read_bytes(run / 'maven.log')
    text = log.decode().replace('\r\n', '\n')
    marker = EXECUTION + '='
    saved = native_compare.read_object(run / 'results.json') if (run / 'results.json').exists() else None
    if text.startswith(marker):
        run_id = text[len(marker):text.index('\n')]
        if '\n' + marker in text or (saved and saved.get('execution', run_id) != run_id):
            raise ValueError('실행 ID 중복 또는 불일치')
    elif saved is not None:
        # beta-services 기본 실행은 별도 집계와 XML 양쪽에 ID를 기록한다.
        run_id = saved['execution']
    else:
        raise ValueError('실행 ID 누락')
    if not RUN_ID.fullmatch(run_id) or (run_id.startswith('egov51-') and line != 'line51'):
        raise ValueError('실행 ID 형식 오류')
    result, paths, builds = reactor(source, line, text, code)
    hosts, projects, totals = set(), {}, Counter()
    for name, build in builds.items():
        row = projects[name] = project(paths[name], line, run_id, build, hosts)
        totals.update({key: row[key] for key in COUNTS})
    if len(hosts) != 1 or not totals['tests']:
        raise ValueError('OS·아키텍처·JDK 혼합 또는 사례 없음')
    if saved is not None and (saved['build'] != result or saved['exit_code'] != code
                              or any(saved['totals'][k] != totals[k] for k in COUNTS)
                              or not isinstance(saved['projects'], dict) or saved['projects'].keys() != projects.keys()
                              or any(saved['projects'][name][key] != row[key]
                                     for name, row in projects.items() for key in ('reactor', *COUNTS))):
        raise ValueError('기존 결과와 재집계 불일치')
    system, arch, java = hosts.pop()
    return dict(decision='HOLD', line=line, run_id=run_id, os=system, arch=arch, java=java,
                log_sha256=sha256(log).hexdigest(), exit_code=code, build=result, totals=totals, projects=projects)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=native_compare.PROJECTS, required=True)
    parser.add_argument('--run', type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path)
    action.add_argument('--verify', type=Path)
    args = parser.parse_args(argv)
    if os.environ.get('GITHUB_ACTIONS') == 'true' or os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted':
        parser.error('로컬 실행만 허용합니다.')
    try:
        target = review_packet.local_file(phase2.ROOT, args.output or args.verify, '.json')
        if target.is_relative_to(args.run.resolve()):
            raise ValueError('입력 외부에 보관해야 합니다.')
        data = collect(args.run, args.line)
        encoded = provenance.encode(data)
        if args.output:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(encoded)
        elif native_compare.read_bytes(target) != encoded:
            raise ValueError('영수증 불일치')
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as exc:
        parser.exit(2, f'전체 시험 기록·저장 경로 또는 영수증 오류 ({type(exc).__name__})\n')
    print('HOLD', data['run_id'], data['os'], data['arch'], 'Maven', data['exit_code'], json.dumps(data['totals']))
    return data['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
