"""전체 reactor 대조 뒤 같은 Surefire XML에서 사례별 공개 가능 필드만 추린다."""

from collections import Counter
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from tools.reactor51 import FIELDS
from tools.windows_cases import MODULE, PACKAGE


WINDOWS_CLASS = PACKAGE + '.EgovFilesSecurityTest'
WINDOWS_METHODS = frozenset({
    '윈도우_드라이브_UNC_루트상대_경로는_차단된다',
    '윈도우_드라이브_상대_경로는_기준_드라이브_기준으로_붙어_기준_안에_남는다',
    '윈도우_ADS와_끝_공백은_경로로_해석되지_않아_거부된다',
    '윈도우_예약_장치명은_거부된다',
})
OUTCOMES = {'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}
MODULE_NAME = re.compile(r'org\.egovframe\.(?:rte|boot)(?:\.[a-z][a-z0-9]*)+')
CLASS_NAME = re.compile(r'org\.egovframe\.(?:rte|boot)(?:\.[^\W\d]\w*)+(?:\$[^\W\d]\w*)*')
# JUnit 4 method[label], JUnit Platform method(Path), factory()[index].
METHOD = re.compile(r'([^\W\d]\w*)(?:\([^\r\n]*\))?(?:\[[^\r\n]*\])?')
EXCEPTION = re.compile(
    r'(?:(?:java|javax|jakarta|org\.(?:apache|assertj|bson|egovframe|h2|hibernate|hsqldb|junit|mariadb|'
    r'mockito|mybatis|opentest4j|postgresql|springframework|xml)|'
    r'com\.(?:datastax|fasterxml|mongodb|mysql|zaxxer)|io\.(?:lettuce|netty|r2dbc)|reactor|junit)'
    r'(?:\.[a-z][a-z0-9_]*)*\.)?(?:[A-Z][A-Za-z0-9_]*\$)*(?:[A-Z][A-Za-z0-9_]*)?(?:Exception|Error|Failure|Throwable)')
FRAME = re.compile(r'\s*at ([\w.$]+)\.[\w$<>]+\((\w+)\.java:([1-9][0-9]{0,4})\)')


def exception_type(value):
    return value if EXCEPTION.fullmatch(value) else ''


def trace_fields(text, classname):
    number, cause = None, ''
    owner = classname.rsplit('.', 1)[-1].partition('$')[0]
    for line in text.splitlines():
        if number is None and (frame := FRAME.fullmatch(line)):
            if frame[1] == classname and frame[2] == owner:
                number = int(frame[3])
        if line.startswith('Caused by: '):
            # 인쇄된 마지막 원인이 허용 형식 밖이면 앞선 예외로 대신하지 않는다.
            cause = exception_type(re.split('[:;]', line.removeprefix('Caused by: '), maxsplit=1)[0])
    return number, cause


def diagnostics(source):
    """오류 메시지·경로·SQL 대신 정해진 분류만 남긴다."""
    groups = {
        'org.egovframe.rte.psl.dataaccess.mybatis.ParameterMapTest': {
            'object-or-privilege': 'user lacks privilege or object not found',
            'unexpected-token': 'unexpected token',
            'unexpected-end': 'unexpected end of statement',
            'invalid-character': 'invalid character',
            'type-mismatch': 'incompatible data types',
            'parameter-not-set': 'parameter not set',
            'parameter-index': 'invalid argument in jdbc call',
            'invalid-conversion': 'invalid conversion',
            'sql-prepare': 'preparestatement(',
            'sql-bind': 'setparameters(',
            'sql-execute': 'preparedstatement.execute',
            'hsqldb-parse': 'org.hsqldb.parser',
            'mapped-insert': 'insertempusingparametermap',
        },
        PACKAGE + '.FilehandlingServiceTest': {
            'resolve': 'resolvefile(',
            'relative': 'relative file name',
            'create': 'createfile(',
            'local-file': 'localfile',
        },
        'org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest': {
            'invalid-path': 'invalidpathexception',
            'filesystem-resource': 'filesystemresource.',
            'drive-colon': 'illegal char <:>',
        },
    }
    result = {}
    for path in source.glob('*/*/target/surefire-reports/TEST-*.xml'):
        probes = groups.get(path.name[5:-4])
        if not probes:
            continue
        for case in ET.parse(path).iterfind('testcase'):
            for outcome in case:
                if outcome.tag not in ('failure', 'error'):
                    continue
                text = (outcome.get('message', '') + '\\n' + (outcome.text or '')).lower()
                result[case.get('name')] = [key for key, pattern in probes.items() if pattern in text]
    return result


def collect(source: Path, line: str) -> dict:
    """한 번의 기본 시험에서 미통과 전부와 4.3.2 Windows 조건부 네 건을 보존한다."""
    if line not in ('line43', 'line51'):
        raise ValueError('실행환경 계열 불일치')
    issues, windows = [], []
    suites, seen = set(), set()
    # 두 태그 모두 시험 모듈은 루트 아래 영역/프로젝트이며 디렉터리명이 프로젝트명이다.
    for path in sorted(source.glob('*/*/target/surefire-reports/TEST-*.xml')):
        module = path.parents[2].name
        suite = ET.parse(path).getroot()
        name = suite.get('name', '')
        if (not MODULE_NAME.fullmatch(module) or suite.tag != 'testsuite' or not CLASS_NAME.fullmatch(name)
                or (module, name) in suites or path.name != f'TEST-{name}.xml' or suite.get('flakes', '0') != '0'
                or any(node.tag not in ('properties', 'testcase', 'system-out', 'system-err') for node in suite)):
            raise ValueError('Surefire 모듈·시험 묶음 또는 재시도 기록 오류')
        suites.add((module, name))
        versions = suite.findall("properties/property[@name='java.version']")
        version = versions[0].get('value', '') if len(versions) == 1 else ''
        if (not (version.startswith('1.8.') if line == 'line43' else version.partition('.')[0] == '17')
                or suite.find("properties/property[@name='test']") is not None):
            raise ValueError('계열별 기본 시험 JVM 기록 불일치')
        counts = Counter()
        for case in suite.iterfind('testcase'):
            classname, raw = case.get('classname', ''), case.get('name', '')
            method = METHOD.fullmatch(raw)
            key = module, classname, raw
            if (not method or not CLASS_NAME.fullmatch(classname) or key in seen
                    or not (classname == name or classname.startswith(name + '$'))):
                raise ValueError('시험 클래스·메서드 누락, 불일치 또는 중복')
            seen.add(key)  # 서로 다른 매개변수 사례는 이름을 줄이기 전에 구분한다.
            counts['tests'] += 1
            outcomes = [node for node in case if node.tag not in ('system-out', 'system-err')]
            if (len(outcomes) > 1 or (outcomes and outcomes[0].tag not in OUTCOMES)
                    or 'status' in case.attrib):
                raise ValueError('시험 결과 중복·재시도 또는 미확인 상태')
            status, kind = 'passed', ''
            if outcomes:
                outcome, = outcomes
                status = outcome.tag
                counts[OUTCOMES[status]] += 1
                kind = exception_type(outcome.get('type', ''))
            target = line == 'line43' and classname == WINDOWS_CLASS and method[1] in WINDOWS_METHODS
            if not outcomes and not target:
                continue
            row = dict(module=module, classname=classname, name=method[1], status=status, type=kind)
            if status in ('failure', 'error'):
                row['line'], row['cause'] = trace_fields(outcome.text or '', classname)
            if outcomes:
                issues.append(row)
            if target:
                if path.parents[2] != source / MODULE or raw != method[1]:
                    raise ValueError('Windows 조건부 시험 위치·이름 불일치')
                systems = suite.findall("properties/property[@name='os.name']")
                if status == 'passed' and (len(systems) != 1 or not systems[0].get('value', '').startswith('Windows ')):
                    raise ValueError('Windows 실행 근거 없는 조건부 시험 통과')
                windows.append(row)
        if not counts['tests'] or any(suite.get(field) != str(counts[field]) for field in FIELDS):
            raise ValueError('Surefire XML 집계와 시험 사례 불일치')
    if not seen or (line == 'line43' and {row['name'] for row in windows} != WINDOWS_METHODS):
        raise ValueError('시험 기록 또는 Windows 조건부 시험 누락')
    return {'issues': issues, 'windows43': windows}
