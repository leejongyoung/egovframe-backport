"""Linux 두 계열의 Windows 전용 생략을 소스·XML·별도 Windows 기록과 대조한다."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from verification.runtime.native.cases import WINDOWS_CLASS, WINDOWS_METHODS
from . import native_compare as native, windows_cases as files


# v4.3.2-Final의 EgovFilesSecurityTest.java. Beta-2는 선별 판독기의 원본 해시를 쓴다.
SECURITY = files.TESTS / 'EgovFilesSecurityTest.java'
SHA43 = 'a67e141948982c99e40ca9f12e10e0839a53c34e8b296e41a312f6dbd7ef0196'
ASSUME = 'org.junit.Assume.assumeTrue(System.getProperty("os.name").toLowerCase(java.util.Locale.ROOT).contains("win"));'
ENABLED = '@EnabledOnOs(OS.WINDOWS)'
REASONS = {'line43': 'got: <false>, expected: is <true>', 'line51': 'Disabled on operating system: Linux'}
# 서비스 대조군과 Beta-2 기본 사본. 별도 서비스 사본을 합치지 않는다.
RUNS = {'line43': ('1.8', 180, 1957), 'line51': ('17', 374, 3104)}


def guards(source, line, commit):
    old = line == 'line43'
    paths = {SECURITY: SHA43} if old else {p: h for p, h in files.PINS.items() if p.parent == files.TESTS}
    guard = ASSUME if old else ENABLED
    rows = {}
    for path, digest in paths.items():
        data = (source / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'{line}: {path.name} 원본 불일치')
        lines = data.decode().splitlines()
        for index, text in enumerate(lines):
            if text.strip() != guard:
                continue
            method = index - 1 if old else index + 1
            match = re.fullmatch(r'\s*public void (\w+)\(\)(?: throws Exception)? \{', lines[method])
            if not match:
                raise ValueError(f'{line}: OS 조건에 대응하는 메서드 누락')
            key = f'{files.PACKAGE}.{path.stem}#{match[1]}'
            start = min(method, index) + 1
            rows[key] = dict(guard=guard, guard_line=index + 1, method_line=method + 1,
                             source=f'https://github.com/eGovFramework/egovframe-runtime/blob/{commit}/{path}#L{start}-L{start + 1}')
    if len(rows) != (4 if old else 5) or not all(f'{WINDOWS_CLASS}#{name}' in rows for name in WINDOWS_METHODS):
        raise ValueError(f'{line}: Windows 전용 메서드 불일치')
    return rows


def linux_skips(source, line, expected):
    java, xml_count, tests = RUNS[line]
    found = {}
    seen = set()
    paths = list(source.glob('*/*/target/surefire-reports/TEST-*.xml'))
    if len(paths) != xml_count:
        raise ValueError(f'{line}: XML 수 불일치')
    for path in paths:
        suite = ET.parse(path).getroot()
        name = suite.get('name')
        if (suite.tag != 'testsuite' or not name or path.name != f'TEST-{name}.xml'
                or any(suite.get(field) != '0' for field in ('failures', 'errors')) or suite.get('flakes', '0') != '0'):
            raise ValueError(f'{line}: 시험 묶음 이름·실패·오류·재시도 확인 필요')
        for prop, value in (('os.name', 'Linux'), ('java.specification.version', java)):
            if [p.get('value') for p in suite.iterfind(f"properties/property[@name='{prop}']")] != [value]:
                raise ValueError(f'{line}: {prop} 불일치')
        count = skipped = 0
        module = path.parents[2].relative_to(source)
        for case in suite.iterfind('testcase'):
            key = f"{case.get('classname')}#{case.get('name')}"
            if (not case.get('classname') or not case.get('name') or (module, key) in seen
                    or 'status' in case.attrib or any(n.tag not in ('system-out', 'system-err', 'skipped') for n in case)):
                raise ValueError(f'{line}: 사례 누락·중복 또는 결과 오류')
            seen.add((module, key))
            count += 1
            nodes = case.findall('skipped')
            if not nodes:
                continue
            if (module != files.MODULE or case.get('classname') != name or key not in expected
                    or len(nodes) != 1 or nodes[0].get('message') != REASONS[line]):
                raise ValueError(f'{line}: Windows 전용 생략 ID·이유 불일치')
            found[key] = dict(xml=path.relative_to(source).as_posix(), reason=REASONS[line])
            skipped += 1
        if not count or suite.get('tests') != str(count) or suite.get('skipped') != str(skipped):
            raise ValueError(f'{line}: XML 집계 불일치')
    if len(seen) != tests or found.keys() != expected.keys():
        raise ValueError(f'{line}: 사례 수 또는 생략 목록 불일치')
    return found


def selected_windows(expected):
    result = native.read_object(native.phase2.ROOT / 'verification/runtime/windows/result.json')
    receipt = result['artifact']['receipt']
    env = receipt['environment']
    if (result['run']['run_id'] != 52456741973 or result['run']['run_attempt'] != 1
            or receipt['revision'] != files.REVISION or not env['os.name'].startswith('Windows ')
            or env['java.specification.version'] != '17' or receipt['passed'] != len(expected)
            or sorted(receipt['cases']) != sorted(expected)):
        raise ValueError('Beta-2 Windows 선별 기록 불일치')
    return result['run']['run_id']


def windows_status(evidence, expected):
    statuses = {}
    for row in evidence['windows43'] + evidence['issues']:
        key = f"{row['classname']}#{row['name']}"
        if row['module'] == files.PACKAGE and key in expected:
            if key in statuses and statuses[key] != row['status']:
                raise ValueError('Windows 메서드 기록 충돌')
            statuses[key] = row['status']
    return statuses


def report(line43, line51, control):
    pins = native.sources()
    run = native.RUNS['control']
    result = {'release': 'HOLD', 'windows_control': run['id'], 'attempt': run['attempt']}
    for line, source in (('line43', line43), ('line51', line51)):
        methods = guards(source, line, pins[line]['commit'])
        skips = linux_skips(source, line, methods)
        native.artifact(control, 'control', 'windows', line, pins[line], native.patches(line))
        evidence = native.read_object(control / f"control-windows-{line}-{run['attempt']}/work/cases.json")
        statuses = windows_status(evidence, methods)
        selected = selected_windows(methods) if line == 'line51' else None
        result[line] = {
            'linux_skipped': len(skips), 'windows_control_missing': sorted(methods.keys() - statuses.keys()),
            'windows_selected_pass_run': selected,
            'methods': {key: dict(**methods[key], **skips[key], windows_control=statuses.get(key, 'missing'))
                        for key in sorted(methods)},
        }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ('line43', 'line51', 'control'):
        parser.add_argument('--' + key, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(report(**vars(args)), ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as exc:
        parser.exit(2, f'조건부 생략 근거 오류: {exc}\n')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
