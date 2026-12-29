"""5.1.0-Beta-2 원본의 Windows 전용 파일 처리 시험을 선택하고 Surefire XML을 대조한다."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


REVISION = '617153f5854ed707b93a3783f2b95743035460b1'
PACKAGE = 'org.egovframe.rte.fdl.filehandling'
MODULE = Path('Foundation') / PACKAGE
JAVA_PACKAGE = PACKAGE.replace('.', '/')
TESTS = MODULE / 'src/test/java' / JAVA_PACKAGE
PINS = {
    Path('pom.xml'): 'f687c2a674d0436f02fe762e0d9034251d6c7894a0bd7d96870a78b0c78bc907',
    MODULE / 'pom.xml': '98b6548ccc206355b43525aa22c93e5cf8032dac29315c9951ab5f6e8864d051',
    MODULE / 'src/main/java' / JAVA_PACKAGE / 'EgovFiles.java':
        'b71a90acfaa35dca3479f8280bd2157868423142f2562f952194949e167fd2de',
    TESTS / 'EgovFilesTest.java': '3434e0e24b8ec925580c7bcb22d44b7b1c32c5c0a2c9826f021655164d95718d',
    TESTS / 'EgovFilesSecurityTest.java': '57b458c57caa3c693d2677329edb17e8c81c11f30a2d6725010d449c2f994145',
}


def windows_methods(source):
    methods = {}
    for path, expected in PINS.items():
        data = (source / path).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f'{path}: {REVISION}의 SHA-256과 다름')
        if path.parent == TESTS:
            names = re.findall(r'@EnabledOnOs\(OS\.WINDOWS\)\s+public void (\w+)\(\)', data.decode())
            methods[f'{PACKAGE}.{path.stem}'] = names
    if [len(names) for names in methods.values()] != [1, 4]:
        raise ValueError('Windows 전용 시험 1건과 4건을 식별할 수 없음')
    return methods


def environment(suite):
    props = {}
    for name in ('os.name', 'os.arch', 'java.version', 'java.specification.version'):
        matches = suite.findall(f"properties/property[@name='{name}']")
        if len(matches) != 1 or not matches[0].get('value'):
            raise ValueError(f'{name}: 환경 속성 누락 또는 중복')
        props[name] = matches[0].get('value')
    if not (props['os.name'].startswith('Windows ') and props['java.specification.version'] == '17'
            and re.match(r'17(?:[.\-+]|$)', props['java.version'])):
        raise ValueError('Windows · Java 17 시험 기록이 아님')
    return props


def validate(reports, methods):
    if {p.name for p in reports.glob('TEST-*.xml')} != {f'TEST-{cls}.xml' for cls in methods}:
        raise ValueError('지정한 두 클래스의 XML만 필요함')
    runtime = None
    passed = []
    for cls, names in methods.items():
        suite = ET.parse(reports / f'TEST-{cls}.xml').getroot()
        if suite.tag != 'testsuite' or suite.get('name') != cls:
            raise ValueError(f'{cls}: 시험 묶음 이름 불일치')
        props = environment(suite)
        if runtime is not None and props != runtime:
            raise ValueError('두 XML의 실행 환경 불일치')
        runtime = props
        if (suite.get('tests') != str(len(names)) or suite.get('flakes', '0') != '0'
                or any(suite.get(key) != '0' for key in ('errors', 'failures', 'skipped'))):
            raise ValueError(f'{cls}: 시험 수 불일치 또는 미통과')
        cases = suite.findall('testcase')
        if (any(case.get('classname') != cls for case in cases)
                or sorted(case.get('name', '') for case in cases) != sorted(names)):
            raise ValueError(f'{cls}: 시험 메서드 누락·중복 또는 이름 불일치')
        for case in cases:
            if any(node.tag not in ('system-out', 'system-err') for node in case):
                raise ValueError(f"{cls}#{case.get('name')}: 건너뜀·실패·오류 또는 미확인 결과")
            passed.append(f"{cls}#{case.get('name')}")
    return {'revision': REVISION, 'environment': runtime, 'passed': len(passed), 'cases': sorted(passed)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--source', type=Path, required=True, help='git archive로 푼 소스 루트')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--selector', action='store_true', help='Maven -Dtest 값만 출력')
    mode.add_argument('--reports', type=Path, help='선별 실행의 surefire-reports 디렉터리')
    args = parser.parse_args(argv)
    try:
        methods = windows_methods(args.source)
        if args.selector:
            print(','.join(cls.split('.')[-1] + '#' + '+'.join(names) for cls, names in methods.items()))
        else:
            print(json.dumps(validate(args.reports, methods), ensure_ascii=False, indent=2))
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.exit(1, f'Windows 원본 시험 확인 실패: {exc}\n')


if __name__ == '__main__':
    main()
