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


def prepare(work):
    default = work / 'default/source'
    services = work / 'services/source'
    controls = apply_controls(default, 'line51')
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
            raise ValueError(f'{name}: 원본 사례 누락 또는 중복')
        expected[name] = cases
    dump(work / 'expected.json', {'default_controls': controls, 'services': expected})
    (work / 'projects').write_text(','.join(paths) + '\n', encoding='utf-8')


def cases(module):
    return Counter(f"{case.get('classname')}#{case.get('name')}"
                   for path in (module / 'target/surefire-reports').glob('TEST-*.xml')
                   for case in ET.parse(path).iterfind('testcase'))


def measure(work, group):
    out = work / group
    modules = reactor51.projects(out / 'source')
    if group == 'services':
        modules = {name: modules[name] for name in PREREQUISITES | BETA_SKIPS}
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
        totals = Counter()
        for name in sorted(BETA_SKIPS):
            actual = cases(modules[name])
            expected_cases = Counter(inventory[name])
            if actual != expected_cases:
                rows[name]['missing'] = sorted((expected_cases - actual).elements())
                rows[name]['unexpected'] = sorted((actual - expected_cases).elements())
                issues.append(f'{name}: 원본 사례와 XML 불일치')
            totals.update({k: rows[name][k] for k in data['totals']})
        data['service_totals'] = totals
        print('서비스 시험(선행 모듈 제외):', dict(totals))
    data.update(exit_code=status, issues=issues)
    dump(out / 'results.json', data)
    for issue in issues:
        print(issue, file=sys.stderr)
    return int(bool(status or issues or data.get('pom_skips')))


if __name__ == '__main__':
    work = Path(sys.argv[1])
    action = sys.argv[2]
    try:
        if action == 'prepare':
            prepare(work)
        else:
            sys.exit(measure(work, action))
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f'Beta-2 시험 근거 오류: {exc}', file=sys.stderr)
        sys.exit(2)
