"""Compare Surefire and Gradle JUnit XML from one verification run, offline."""

import argparse
import csv
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from . import jdks

PACKAGE = 'org.egovframe.backport.'
REQUIRED = {'FrameworkTest', 'IntegrationTest', 'SecurityTest', 'MvcTest', 'JdbcTest'}
SCOPES = {'baseline': '기준', 'exploratory': '탐색', 'excluded': '제외'}
OUTCOMES = {'failure': ('failures', '실패'), 'error': ('errors', '오류'), 'skipped': ('skipped', '건너뜀')}


@dataclass
class Run:
    line: str
    profile: str
    test_jdk: str
    target: str
    servlet_api: str
    scope: str
    suites: set[str] = field(default_factory=set)
    tests: set[str] = field(default_factory=set)
    counts: Counter = field(default_factory=Counter)
    seconds: Decimal | None = Decimal(0)
    versions: set[str] = field(default_factory=set)
    issues: list[str] = field(default_factory=list)

    @property
    def tool(self):
        return 'Maven' if self.scope == 'baseline' else 'Gradle'

    @property
    def directory(self):
        return f'{self.profile}-jdk{self.test_jdk}-{self.tool.lower()}'

    def observe(self, suite, line, version):
        if line != self.line:
            self.issues.append(f'{suite}: 실행환경 불일치 (요청 {self.line})')
        if not re.fullmatch(r'[0-9]+(?:[._][0-9]+)*(?:[-+][a-zA-Z0-9.+_-]+)?', version):
            self.issues.append(f'{suite}: java.version 형식 오류')
            return
        self.versions.add(version)
        if jdks.major(version) != int(self.test_jdk):
            self.issues.append(f'{suite}: 시험 JVM 불일치 (요청 {self.test_jdk}, 관측 {version})')

    def runtime(self, suite, root):
        if self.tool == 'Maven':
            values = []
            for key in ('egov.line', 'java.version'):
                props = root.findall(f"properties/property[@name='{key}']")
                if len(props) != 1 or not props[0].get('value'):
                    self.issues.append(f'{suite}: {key} 누락 또는 중복')
                    return
                values.append(props[0].get('value'))
            self.observe(suite, *values)
        elif suite == 'FrameworkTest':
            markers = [line.split() for node in root.iter('system-out')
                       for line in (node.text or '').splitlines() if line.strip().startswith('EGOV_TEST_RUNTIME')]
            if len(markers) != 1 or len(markers[0]) != 3 or markers[0][0] != 'EGOV_TEST_RUNTIME':
                self.issues.append('FrameworkTest: EGOV_TEST_RUNTIME 한 줄 필요')
            else:
                self.observe(suite, *markers[0][1:])

    def read_suite(self, root):
        full_name = root.get('name', '')
        if root.tag != 'testsuite' or not re.fullmatch(re.escape(PACKAGE) + r'\w+Test', full_name):
            self.issues.append('공통 시험의 testsuite 형식 또는 클래스 이름 오류')
            return
        suite = full_name.removeprefix(PACKAGE)
        if suite in self.suites:
            self.issues.append(f'{suite}: 클래스 XML 중복')
            return
        self.suites.add(suite)
        self.runtime(suite, root)
        time = root.get('time', '')
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', time):
            self.seconds = None
        elif self.seconds is not None:
            self.seconds += Decimal(time)

        counts = Counter()
        for case in root.findall('testcase'):
            counts['tests'] += 1
            method = case.get('name', '')
            if case.get('classname') != full_name or not re.fullmatch(r'\w+', method):
                self.issues.append(f'{suite}: 시험 클래스 또는 메서드 이름 오류')
                continue
            name = f'{suite}.{method}'
            if name in self.tests:
                self.issues.append(f'{name}: 시험 중복')
            self.tests.add(name)
            for tag, (key, label) in OUTCOMES.items():
                if case.find(tag) is not None:
                    counts[key] += 1
                    self.issues.append(f'{name}: {label}')
        if not counts['tests']:
            self.issues.append(f'{suite}: 시험 없음')
        for key in ('tests', 'failures', 'errors', 'skipped'):
            if root.get(key) != str(counts[key]):
                self.issues.append(f'{suite}: {key} 집계와 testcase 불일치')
        self.counts.update(counts)

    def collect(self, source, *, directory=None, required=REQUIRED):
        files = sorted((source / (directory or self.directory)).rglob('TEST-*.xml'))
        if not files:
            self.issues.append('조합 누락: TEST-*.xml 없음')
            return
        for path in files:
            try:
                root = ET.parse(path).getroot()
            except (OSError, ET.ParseError, LookupError, ValueError):
                self.issues.append('JUnit XML 읽기 또는 구문 오류')
                continue
            self.read_suite(root)
        for suite in sorted(required - self.suites):
            self.issues.append(f'{suite}: 클래스 누락')
        if len(self.versions) > 1:
            self.issues.append('클래스별 java.version 불일치')

    def compare(self, baseline):
        if not (REQUIRED <= self.suites and REQUIRED <= baseline.suites):
            return
        for label, names in [('누락', baseline.tests - self.tests), ('추가', self.tests - baseline.tests)]:
            if names:
                self.issues.append(f'{baseline.directory} 대비 {label}: ' + ', '.join(sorted(names)))

    def row(self):
        prefix = f'| {self.line} | {self.test_jdk} | {SCOPES[self.scope]} |'
        if self.scope == 'excluded':
            return f'{prefix} — | — | — | — | — | — | — | — | 목표 {self.target} 미만 |'
        versions = ', '.join(sorted(self.versions)) or '미확인'
        seconds = f'{self.seconds:.3f}' if self.suites and self.seconds is not None else '—'
        counts = ' | '.join(str(self.counts[key]) if self.suites else '—'
                            for key in ('tests', 'failures', 'errors', 'skipped'))
        status = '통과' if not self.issues else '미통과'
        return f'{prefix} {self.tool} | {versions} | {len(self.suites)} | {counts} | {seconds} | {status} |'


def collect(source):
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        plan = [Run(**row) for row in csv.DictReader(stream)]
    runs = [run for run in plan if run.scope != 'excluded']
    baselines = {run.profile: run for run in runs if run.scope == 'baseline'}
    for run in runs:
        run.collect(source)
    for run in runs:
        if run.scope == 'exploratory':
            run.compare(baselines[run.profile])
    first, second = baselines.values()
    second.compare(first)
    return plan


def report(source):
    plan = collect(source)
    runs = [run for run in plan if run.scope != 'excluded']
    baselines = [run for run in runs if run.scope == 'baseline']
    passed = sum(not run.issues for run in runs)
    lines = ['# 공통 회귀 시험 · JDK 조합별 결과', '',
             f'대상 {len(runs)}개 조합 중 **{passed}개 통과** · 제외 {len(plan) - len(runs)}개', '']
    for run in baselines:
        lines.append(f'- `{run.profile}`: {run.line} · 컴파일 목표 {run.target} · `{run.servlet_api}`')
    lines.extend(['', '| 실행환경 | 요청 JDK | 구분 | 도구 | 관측 java.version | 클래스 | 시험 | 실패 | 오류 | 건너뜀 | 초 | 판정 |',
                  '| --- | ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |'])
    lines.extend(run.row() for run in plan)
    lines.extend(['', '요청 JDK는 계획값이다. 관측값은 Maven의 XML 속성 또는 Gradle의 FrameworkTest 출력에서 읽었다.',
                  '시험 수는 건너뜀을 포함한 testcase 수다. 시간은 클래스별 XML 시간의 합이며 빌드 시간이나 성능 비교값이 아니다.',
                  '', '## 시험 목록과 판정 근거', '',
                  '탐색 조합은 같은 계열의 기준과, 두 기준은 서로 클래스·메서드 이름을 대조한다. 필수 클래스가 빠진 쌍은 비교하지 않는다.', ''])
    for run in baselines:
        by_suite = Counter(name.partition('.')[0] for name in run.tests)
        details = ', '.join(f'{suite} {by_suite[suite]}개' for suite in sorted(run.suites))
        lines.append(f'- `{run.directory}` 기준: {len(run.tests)}개 고유 시험' + (f' ({details})' if details else ''))
    if passed == len(runs):
        lines.extend(['', '모든 조합에서 시험 목록이 같고 실패·오류·건너뜀이 없다.'])
    else:
        lines.extend(['', '### 미통과 사유', ''])
        for run in runs:
            for issue in sorted(run.issues):
                lines.append(f'- `{run.directory}`: {issue}')
    lines.extend(['', '탐색 결과는 공식 지원 범위, 운영 환경 호환성 또는 보안 조치 효과를 증명하지 않는다.', ''])
    return '\n'.join(lines), passed == len(runs)


def main(argv=None):
    parser = argparse.ArgumentParser(description='한 실행의 JUnit XML을 JDK 검증 표와 대조합니다.')
    parser.add_argument('--input', type=Path, required=True, help='조합별 디렉터리의 상위 경로')
    parser.add_argument('--output', type=Path, required=True, help='Markdown 보고서')
    args = parser.parse_args(argv)
    try:
        text, ok = report(args.input)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding='utf-8', newline='\n')
    except OSError as exc:
        print(f'조합 보고서 입출력 실패: {exc.strerror}', file=sys.stderr)
        return 1
    if not ok:
        print('미통과 조합이 있습니다. 보고서의 미통과 사유를 확인하세요.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
