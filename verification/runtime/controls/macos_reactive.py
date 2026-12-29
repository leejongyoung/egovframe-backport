"""Beta-2 fdl.reactive의 16개 원본 메서드와 Surefire XML 또는 macOS 호스팅 대조군을 대조한다."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from verification.runtime.native import cases


REVISION = '617153f5854ed707b93a3783f2b95743035460b1'
NAME = 'org.egovframe.rte.fdl.reactive'
MODULE = Path('Foundation') / NAME
PINS = {
    'idgnr.EgovSequenceGeneratorTest': 'd9b0852088900a0759f5aac83047337f365f16bdb68c24895725654a669222cc',
    'logging.EgovMdcContextConfigTest': '054acf113e2c786e5dc2d5c5c76c97bac8a9632e00317eb7b3c93056fe5b0bfa',
    'logging.EgovReactiveUserIdWebFilterTest': '95671cbbff4b6a0bf138813c54e36abc023cf4ac301dc2da4cabd945f68c2bf9',
    'logging.EgovReactiveWebAccessLogFilterTest': 'c5dbd4a0ce8c02e4c6f6949ebe5063eb175241b82e0eb71c486d9a8f4d682b61',
}


def inventory(source):
    methods = set()
    for cls, digest in PINS.items():
        owner = NAME + '.' + cls
        data = (source / MODULE / 'src/test/java' / (owner.replace('.', '/') + '.java')).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError('Beta-2 시험 소스 불일치')
        for method in re.findall(r'@Test\s+(?:public )?void (\w+)\(\)', data.decode()):
            methods.add(owner + '#' + method)
    if len(methods) != 16:
        raise ValueError('원본 메서드 수 불일치')
    return methods


def xml_report(source, methods):
    reports = source / MODULE / 'target/surefire-reports'
    owners = {key.partition('#')[0] for key in methods}
    environments, seen, issues = set(), set(), {}
    for path in reports.glob('TEST-*.xml'):
        suite = ET.parse(path).getroot()
        owner = suite.get('name')
        if (suite.tag != 'testsuite' or owner not in owners or path.name != f'TEST-{owner}.xml'
                or suite.get('flakes', '0') != '0' or suite.find("properties/property[@name='test']") is not None
                or any(node.tag not in ('properties', 'testcase', 'system-out', 'system-err') for node in suite)):
            raise ValueError('기본 시험 보고서 불일치')
        owners.remove(owner)
        env = []
        for prop in ('os.name', 'os.arch', 'java.version'):
            item, = suite.findall(f"properties/property[@name='{prop}']")
            env.append(item.attrib['value'])
        environments.add(tuple(env))
        counts = Counter()
        for case in suite.iterfind('testcase'):
            key = owner + '#' + case.attrib['name']
            if key not in methods or key in seen or case.get('classname') != owner or 'status' in case.attrib:
                raise ValueError('사례 불일치 또는 중복')
            seen.add(key)
            counts['tests'] += 1
            outcomes = [node for node in case if node.tag not in ('system-out', 'system-err')]
            if outcomes:
                node, = outcomes
                counts[cases.OUTCOMES[node.tag]] += 1
                trace = node.text or ''
                line, cause = cases.trace_fields(trace, owner)
                # 프레임만 분류한다. 메시지·경로는 출력하지 않으며 한 단서로 원인을 단정하지 않는다.
                frames = re.findall(r'^\s*at (?:[\w.]+/)?([\w.$]+)\(', trace, re.M)
                issues[key] = dict(status=node.tag, type=cases.exception_type(node.get('type', '')),
                                   cause=cause, line=line,
                                   attach_frame=any(f.startswith(('sun.tools.attach.', 'com.sun.tools.attach.',
                                                                  'net.bytebuddy.agent.ByteBuddyAgent.')) for f in frames),
                                   socket_frame=any(f.startswith(('java.net.Socket.', 'java.net.ServerSocket.',
                                                                  'sun.nio.ch.SocketChannelImpl.')) for f in frames))
        if any(suite.get(field) != str(counts[field]) for field in cases.FIELDS):
            raise ValueError('XML 집계 불일치')
    if owners or seen != methods:
        raise ValueError('시험 누락')
    (os_name, arch, java), = environments
    if (os_name, arch) not in {('Mac OS X', 'x86_64'), ('Mac OS X', 'aarch64'), ('Linux', 'aarch64'),
                               ('Linux', 'amd64')} or not re.fullmatch(r'17(?:\.\d+)+', java):
        raise ValueError('실행 환경 불일치')
    return dict(os=os_name, arch=arch, java=java, passed=len(seen) - len(issues), issues=issues)


def control(base, methods):
    rev = json.loads((base / 'revision.json').read_bytes())
    result = json.loads((base / 'work/result.json').read_bytes())
    evidence = json.loads((base / 'work/cases.json').read_bytes())
    patch = Path(__file__).with_name('beta-offline-io.patch')
    if (rev['commit'] != REVISION or rev['LINE'] != 'line51' or rev['RUNNER_OS'] != 'macOS'
            or rev['RUNNER_ARCH'] != 'X64' or result['line'] != 'line51' or result['stage'] != 'report'
            or (result['status'], result['build'], result['exit_code']) not in (
                ('success', 'SUCCESS', 0), ('maven-failure', 'FAILURE', 1))
            or evidence['patches'] != {patch.name: sha256(patch.read_bytes().replace(b'\r\n', b'\n')).hexdigest()}):
        raise ValueError('호스팅 대조군 불일치')
    issues, counts = {}, Counter()
    for row in evidence['issues']:
        if row['module'] != NAME:
            continue
        key = row['classname'] + '#' + row['name']
        line = row.get('line')
        if key not in methods or key in issues or (line is not None and (type(line) is not int or not 1 <= line <= 99999)):
            raise ValueError('사례·행 불일치')
        counts[cases.OUTCOMES[row['status']]] += 1
        issues[key] = dict(status=row['status'], type=cases.exception_type(row['type']), line=line,
                           cause=cases.exception_type(row.get('cause', '')))
    project = result['projects'][NAME]
    failed = counts['failures'] + counts['errors'] > 0
    if (project['tests'] != len(methods) or project['xml'] != len(PINS) or project['passed'] != len(methods) - len(issues)
            or any(project[field] != counts[field] for field in cases.OUTCOMES.values())
            or project['reactor'] != ('FAILURE' if failed else 'SUCCESS') or (failed and not result['exit_code'])):
        raise ValueError('호스팅 집계 불일치')
    return dict(run=rev['GITHUB_RUN_ID'], attempt=rev['GITHUB_RUN_ATTEMPT'], maven_exit=result['exit_code'],
                passed=project['passed'], issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path, help='Beta-2 원본 시험 소스 루트')
    parser.add_argument('--control', type=Path, help='로컬 XML 대신 검증한 macOS line51 대조군 압축 해제 루트')
    args = parser.parse_args()
    try:
        methods = inventory(args.source)
        report = control(args.control, methods) if args.control else xml_report(args.source, methods)
    except (OSError, ET.ParseError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f'반응형 시험 대조 불가: {type(exc).__name__}\n')
    print(json.dumps(dict(revision=REVISION, tests=len(methods), **report), ensure_ascii=False, indent=2))
    return int(bool(report['issues'] or report.get('maven_exit')))


if __name__ == '__main__':
    raise SystemExit(main())
