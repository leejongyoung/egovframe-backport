"""Beta-2 파일 시험의 OS 조건과 한 호스팅 대조군의 미통과 목록을 대조한다."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.windows_cases import PACKAGE, PINS, REVISION, TESTS, windows_methods


HERE = Path(__file__).resolve().parent
SOURCES = {
    'EgovFilesTest.java': PINS[TESTS / 'EgovFilesTest.java'],
    'EgovFilesDeleteRecursivelyTest.java': 'a531fe19f8a70169af887af29ee2510876045b04ba4c0fe315fcdaf432bce920',
    'archive/EgovArchivesSecurityTest.java': '92163e3da180418ea8dc35e4769afb1a28d95bd296909d992fd8cc23933e8bf5',
    'upload/EgovFileStoreSecurityTest.java': 'c3060c33d466ef21f8a22ff123ce293266a0878528f3aa1d6dd06cfeec337176',
    'FilehandlingServiceTest.java': '75efba24a5353b3f1f982f3893fe83ab595ebc5cd9b1df0231d48cfaebc48726',
}
DISABLED = re.compile(r'@DisabledOnOs\(OS\.WINDOWS\)\s+(?:@DisplayName\("[^"\n]*"\)\s+)?'
                      r'(?:public )?void (\w+)\(\)')


def groups(source):
    windows = sorted(f'{cls}#{name}' for cls, names in windows_methods(source).items() for name in names)
    receipt = json.loads((HERE.parent / 'windows/result.json').read_bytes())['artifact']['receipt']
    if (receipt['revision'] != REVISION or receipt['cases'] != windows or receipt['passed'] != 5
            or not receipt['environment']['os.name'].startswith('Windows ')):
        raise ValueError('Windows 선별 실행과 태그 불일치')
    others = []
    for name, pin in SOURCES.items():
        data = (source / TESTS / name).read_bytes()
        if sha256(data).hexdigest() != pin:
            raise ValueError(f'{name}: 원본 SHA-256 불일치')
        cls = PACKAGE + '.' + name.removesuffix('.java').replace('/', '.')
        others.extend(f'{cls}#{method}' for method in DISABLED.findall(data.decode()))
    if len(others) != 8 or len(set(others)) != 8:
        raise ValueError('비 Windows 조건부 시험 8건 불일치')
    return {'windows_only': windows, 'non_windows_only': sorted(others)}


def compare(base, methods):
    revision = json.loads((base / 'revision.json').read_bytes())
    result = json.loads((base / 'work/result.json').read_bytes())
    cases = json.loads((base / 'work/cases.json').read_bytes())
    system = revision['RUNNER_OS']
    patch = HERE / 'beta-offline-io.patch'
    digest = sha256(patch.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    if (revision['commit'] != REVISION or revision['LINE'] != 'line51' or system not in ('Windows', 'Linux', 'macOS')
            or result['line'] != 'line51' or result['stage'] != 'report'
            or result['status'] not in ('success', 'maven-failure') or cases['patches'] != {patch.name: digest}):
        raise ValueError('호스팅 대조군 계열·OS·보고 단계·패치 불일치')
    expected = methods['non_windows_only' if system == 'Windows' else 'windows_only']
    issues = [row for row in cases['issues'] if row['module'] == PACKAGE]
    skips = sorted(f"{row['classname']}#{row['name']}" for row in issues if row['status'] == 'skipped')
    project = result['projects'][PACKAGE]
    matched = (skips == expected and len(issues) == len(expected) and project['reactor'] == 'SUCCESS'
               and project['tests'] == 191 and project['xml'] == 17 and project['skipped'] == len(expected)
               and project['errors'] == project['failures'] == 0 and project['passed'] == 191 - len(expected))
    return dict(os=system, run=revision['GITHUB_RUN_ID'], attempt=revision['GITHUB_RUN_ATTEMPT'],
                project=project, issues=issues, expected_skips=expected, matches=matched,
                maven_exit=result['exit_code'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', required=True, type=Path, help='패치 전 Beta-2 원본 루트')
    parser.add_argument('--control', type=Path, help='검증한 호스팅 대조군 한 건의 압축 해제 루트')
    args = parser.parse_args()
    try:
        methods = groups(args.source)
        report = compare(args.control, methods) if args.control else methods
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(bool(args.control) and (not report['matches'] or report['maven_exit'] != 0))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f'파일 시험 대조 실패: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
