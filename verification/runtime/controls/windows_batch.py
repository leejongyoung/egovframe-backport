"""Beta-2 Batch 기본 시험과 한 실행의 XML·로그 또는 Windows 대조군의 미통과 목록을 대조한다."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from tools import provenance, reactor51, validation_inputs, windows_cases
from verification.runtime.native import cases


MODULE = 'org.egovframe.rte.bat.core'
BATCH = Path('Batch') / MODULE
# 617153f5: 모듈 POM과 src/ 270개. 기본 선택에는 매개변수 시험이 없다.
INPUTS = '7ded4fbce872602c0792ef3d4c73de0ce786427fef22a7a3e0bf0c110f105856'
TEST = re.compile(r'^\s*@Test(?:\(\))?\s*(?:@DisplayName\([^\n]+\)\s*)?'
                  r'(?:public\s+)?void\s+(\w+)\(\)', re.M)


def inventory(module):
    digest = hashlib.sha256()
    methods = {}
    java = module / 'src/test/java'
    files = [module / 'pom.xml', *(p for p in (module / 'src').rglob('*') if p.is_file())]
    for path in sorted(files, key=Path.as_posix):
        data = path.read_bytes()
        validation_inputs.update_tree(digest, path.relative_to(module).as_posix(), hashlib.sha256(data).hexdigest())
        if path.is_relative_to(java) and path.match('*Test.java') and not path.name.startswith('Abstract'):
            owner = '.'.join(path.relative_to(java).with_suffix('').parts)
            text = data.decode()
            for match in TEST.finditer(text):
                methods[owner, match[1]] = (text.count('\n', 0, match.start(1)) + 1, text.count('\n') + 1)
    if digest.hexdigest() != INPUTS or len(methods) != 171 or len({c for c, _ in methods}) != 48:
        raise ValueError('Batch 소스 불일치')
    return methods


def reports(source, log, methods):
    with log.open(encoding='utf-8') as stream:
        build, rows = reactor51.reactor(stream, reactor51.projects(source))
    row = rows[MODULE]
    if not row.get('clean') or 'reason' in row:
        raise ValueError('Batch clean·실행 기록 필요')
    seen, issues = set(), []
    folder = source / BATCH / 'target/surefire-reports'
    for path in folder.glob('TEST-*.xml'):
        suite = ET.parse(path).getroot()
        owner = suite.get('name')
        version = suite.findall("properties/property[@name='java.version']")
        if (suite.tag != 'testsuite' or path.name != f'TEST-{owner}.xml' or suite.get('flakes', '0') != '0'
                or len(version) != 1 or not version[0].get('value', '').startswith('17.')
                or suite.find("properties/property[@name='test']") is not None):
            raise ValueError('기본 시험 XML 불일치')
        counts = Counter()
        for case in suite.iterfind('testcase'):
            key = case.get('classname'), case.get('name')
            outcomes = [item for item in case if item.tag not in ('system-out', 'system-err')]
            if (key[0] != owner or key not in methods or key in seen or 'status' in case.attrib
                    or len(outcomes) > 1 or (outcomes and outcomes[0].tag not in cases.OUTCOMES)):
                raise ValueError('시험 사례·상태 불일치')
            seen.add(key)
            counts['tests'] += 1
            if outcomes:
                outcome, = outcomes
                counts[cases.OUTCOMES[outcome.tag]] += 1
                line, cause = cases.trace_fields(outcome.text or '', owner)
                issues.append(dict(classname=owner, name=key[1], status=outcome.tag,
                                   type=cases.exception_type(outcome.get('type', '')), line=line, cause=cause))
        if not counts['tests'] or any(suite.get(k) != str(counts[k]) for k in reactor51.FIELDS):
            raise ValueError('XML 집계 불일치')
    if seen != methods.keys():
        raise ValueError('기본 시험 누락')
    return build, row['status'], row['counts'], issues


def hosted(artifact):
    def load(name):
        return json.loads((artifact / name).read_bytes(), object_pairs_hook=provenance.unique_object)

    revision = load('revision.json')
    result = load('work/result.json')
    evidence = load('work/cases.json')
    patch = Path(__file__).with_name('beta-offline-io.patch')
    sha = hashlib.sha256(patch.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    pin = dict(LINE='line51', RUNNER_OS='Windows', RUNNER_ARCH='X64', commit=windows_cases.REVISION,
               tag='v5.1.0-Beta-2', root_pom_sha256=windows_cases.PINS[Path('pom.xml')])
    if (any(revision[k] != v for k, v in pin.items()) or evidence['patches'] != {patch.name: sha}
            or result['line'] != 'line51' or result['stage'] != 'report'
            or (result['build'], result['status'], result['exit_code']) not in (
                ('FAILURE', 'maven-failure', 1), ('SUCCESS', 'success', 0))):
        raise ValueError('Windows 대조군 입력 불일치')
    row = result['projects'][MODULE]
    issues = [item for item in evidence['issues'] if item['module'] == MODULE]
    if row['xml'] != 48 or row['passed'] != 171 - len(issues):
        raise ValueError('Batch 보고서·집계 불일치')
    return result['build'], row['reactor'], tuple(row[k] for k in reactor51.FIELDS), issues


def diagnose(args):
    methods = inventory(args.source / BATCH)
    build, status, totals, issues = (hosted(args.artifact) if args.artifact else
                                     reports(args.source, args.log, methods))
    found = {}
    counts = Counter(tests=len(methods))
    for issue in issues:
        key = issue['classname'], issue['name']
        declaration, length = methods[key]
        outcome = issue['status']
        counts[cases.OUTCOMES[outcome]] += 1
        line = issue.get('line')
        if key in found or (line is not None and (type(line) is not int or not 1 <= line <= length)):
            raise ValueError('중복 사례·행 번호 오류')
        found[key] = dict(case='#'.join(key), declaration=declaration, status=outcome, line=line,
                          type=cases.exception_type(issue['type']), cause=cases.exception_type(issue.get('cause', '')))
    failed = counts['failures'] or counts['errors']
    if (tuple(counts[k] for k in reactor51.FIELDS) != totals or status != ('FAILURE' if failed else 'SUCCESS')
            or (failed and build != 'FAILURE')):
        raise ValueError('Batch 집계·리액터 불일치')
    return dict(evidence='windows-control-summary' if args.artifact else 'log-and-xml', build=build,
                reactor=status, passed=len(methods) - len(found), tests=len(methods),
                issues=[found[k] for k in sorted(found)])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path)
    evidence = parser.add_mutually_exclusive_group(required=True)
    evidence.add_argument('--log', type=Path, help='같은 시험 사본의 전체 Maven 로그')
    evidence.add_argument('--artifact', type=Path, help='검증한 Windows 대조군 한 작업의 압축 해제 경로')
    try:
        result = diagnose(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
        parser.exit(2, f'Batch 근거 대조 불가: {type(error).__name__}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result['build'] != 'SUCCESS' or bool(result['issues']))


if __name__ == '__main__':
    sys.exit(main())
