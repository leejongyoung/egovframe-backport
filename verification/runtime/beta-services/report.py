"""Beta-2 기본 시험과 네 서비스 모듈의 추가 시험을 분리해 대조한다."""

from collections import Counter
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from tools import reactor51
from verification.runtime.native.run import BETA_EMPTY, BETA_SKIPS, apply_controls


PREREQUISITES = {reactor51.ROOT, 'org.egovframe.rte.fdl.logging', 'org.egovframe.rte.fdl.cmmn'}
FILES = 'org.egovframe.rte.fdl.filehandling'
IO_CASE = FILES + '.FilehandlingServiceTest#testIOUtils'


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def declared_cases(module):
    # 이 태그의 네 모듈은 모두 인자 없는 일반 @Test다. 설정 시험도 제외하지 않는다.
    cases = []
    root = module / 'src/test/java'
    for path in sorted(root.rglob('*Test.java')):
        source = path.read_text(encoding='utf-8')
        methods = re.findall(r'@Test\s+(?:@\w+\([^\n]*\)\s+)*public void (\w+)\(\)', source)
        if not methods or len(methods) != source.count('@Test'):
            raise ValueError(f'{path}: @Test 목록을 확인하세요.')
        cls = '.'.join(path.relative_to(root).with_suffix('').parts)
        cases.extend(f'{cls}#{method}' for method in methods)
    if not cases or len(cases) != len(set(cases)):
        raise ValueError(f'{module.name}: 원본 사례 누락 또는 중복')
    return cases


def prepare(work, *, services_only=False):
    services = work / 'services/source'
    plan = {}
    if not services_only:
        plan['default_controls'] = apply_controls(work / 'default/source', 'line51')
    modules = reactor51.projects(services)
    expected = {}
    paths = []
    for name in sorted(BETA_SKIPS):
        module = modules[name]
        paths.append(module.relative_to(services).as_posix())
        pom = module / 'pom.xml'
        data = pom.read_bytes()
        skip = b'<skipTests>true</skipTests>'
        if data.count(skip) != 1:
            raise ValueError(f'{name}: 원본 skipTests 설정 불일치')
        pom.write_bytes(data.replace(skip, b'<skipTests>false</skipTests>'))
        expected[name] = declared_cases(module)
    dump(work / 'expected.json', {**plan, 'services': expected})
    (work / 'projects').write_text(','.join(paths) + '\n', encoding='utf-8')


def cases(module):
    return Counter(f"{case.get('classname')}#{case.get('name')}"
                   for path in (module / 'target/surefire-reports').glob('TEST-*.xml')
                   for case in ET.parse(path).iterfind('testcase'))


def service_coverage(modules, rows, inventory, issues):
    if inventory.keys() != BETA_SKIPS:
        raise ValueError('서비스 시험 대상 모듈 불일치')
    totals = Counter()
    for name in sorted(BETA_SKIPS):
        actual = cases(modules[name])
        expected = Counter(inventory[name])
        if not expected or any(count != 1 for count in expected.values()):
            raise ValueError(f'{name}: 원본 사례 누락 또는 중복')
        row = rows[name]
        row['case_ids'] = sorted(actual.elements())
        if actual != expected:
            row['missing'] = sorted((expected - actual).elements())
            row['unexpected'] = sorted((actual - expected).elements())
            issues.append(f'{name}: 원본 사례와 XML 불일치')
        if row['passed'] != len(expected):
            issues.append(f'{name}: 서비스 시험 미통과')
        totals.update({key: row[key] for key in (*reactor51.FIELDS, 'passed', 'xml')})
    return totals


def service_modules(modules):
    selected = PREREQUISITES | BETA_SKIPS
    for name in modules.keys() - selected:
        if any((modules[name] / 'target/surefire-reports').glob('TEST-*.xml')):
            raise ValueError(f'{name}: 서비스 범위 밖 시험 XML')
    return {name: modules[name] for name in selected}


def measure(work, group):
    out = work / group
    modules = reactor51.projects(out / 'source')
    if group == 'services':
        modules = service_modules(modules)
    with (out / 'maven.log').open(encoding='utf-8') as log:
        data = reactor51.report(log, modules)
    status = int((out / 'maven.status').read_text(encoding='ascii'))
    if status != int(data['build'] == 'FAILURE'):
        raise ValueError(f'{group}: Maven 종료 코드와 요약 불일치')
    rows = data['projects']
    issues = []
    for name, row in rows.items():
        expected = 'passed'
        if name == reactor51.ROOT or modules[name].parent.name == 'Parent':
            expected = 'pom'
        elif group == 'default' and name in BETA_SKIPS:
            expected = 'tests-skipped'
        elif name in BETA_EMPTY:
            expected = 'no-tests'
        if row['classification'] != expected:
            issues.append(f"{name}: {row['classification']}")
    if group == 'default':
        if cases(modules[FILES])[IO_CASE] != 1 or any(item['case'] == IO_CASE for item in rows[FILES]['exceptions']):
            issues.append(f'{IO_CASE}: 1건 통과 필요')
        # 원본 POM의 생략은 정상적인 기록이지만 전체 통과는 아니다.
        data['pom_skips'] = sorted(name for name in BETA_SKIPS if rows[name]['classification'] == 'tests-skipped')
        print('기본 시험:', dict(data['totals']), 'POM 생략:', len(data['pom_skips']))
    else:
        inventory = json.loads((work / 'expected.json').read_text(encoding='utf-8'))['services']
        data['service_totals'] = service_coverage(modules, rows, inventory, issues)
        print('서비스 시험(선행 모듈 제외):', dict(data['service_totals']))
    _, _, run = (work / 'inputs').read_text(encoding='ascii').splitlines()
    data.update(scope=group, execution=f'{run}:{group}', exit_code=status, issues=issues)
    dump(out / 'results.json', data)
    for issue in issues:
        print(issue, file=sys.stderr)
    return int(bool(status or issues or data.get('pom_skips')))


if __name__ == '__main__':
    work = Path(sys.argv[1])
    action = sys.argv[2]
    try:
        if action in ('prepare', 'prepare-services'):
            prepare(work, services_only=action == 'prepare-services')
        elif action in ('default', 'services'):
            sys.exit(measure(work, action))
        else:
            raise ValueError('실행 범위를 확인하세요.')
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f'Beta-2 시험 근거 오류: {exc}', file=sys.stderr)
        sys.exit(2)
