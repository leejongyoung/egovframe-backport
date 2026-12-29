"""Summarize one verification run without copying untrusted XML text to Actions."""

import argparse
import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from . import jdks, matrix, phase2, provenance

PROJECT = phase2.ROOT / 'verification'
TEST_METHOD = re.compile(r'^\s*@Test(?:\([^)]*\))?\s+public\s+void\s+(\w+)\s*\(\s*\)', re.MULTILINE)


def inventory(project, source_set='test'):
    # The local JUnit 4 suites use plain @Test methods, not parameterized runners.
    package = project / 'src' / source_set / 'java' / matrix.PACKAGE.replace('.', '/')
    return {path.stem: TEST_METHOD.findall(path.read_text(encoding='utf-8'))
            for path in package.glob('*Test.java')}


def test_row(run, expected):
    prefix = f'| {run.line} | {run.test_jdk} | {matrix.SCOPES[run.scope]} |'
    if run.scope == 'excluded':
        return f'{prefix} — | — | — | — | — | — | — | 목표 {run.target} 미만 |', True
    # Never render run.issues: it contains identifiers and values from the input.
    methods = {f'{suite}.{method}' for suite, names in expected.items() for method in names}
    reasons = []
    if not run.suites:
        reasons.append('XML 누락 또는 형식 오류')
    else:
        if run.suites != expected.keys() or not all(expected.values()) or run.tests != methods:
            reasons.append('소스와 시험 목록 불일치')
        if len(run.versions) != 1 or any(jdks.major(v) != int(run.test_jdk) for v in run.versions):
            reasons.append('JVM 정보 누락 또는 불일치')
        if any(run.counts[key] for key, _ in matrix.OUTCOMES.values()):
            reasons.append('실패·오류·건너뜀 발생')
        if run.issues and not reasons:
            reasons.append('실행환경·XML 집계·중복·조합 간 목록 확인 필요')
    majors = sorted({jdks.major(version) for version in run.versions})
    observed = ', '.join(map(str, majors)) or '—'
    counts = ' | '.join(str(run.counts[key]) if run.suites else '—'
                        for key in ('tests', 'failures', 'errors', 'skipped'))
    status = '미통과: ' + ', '.join(reasons) if reasons else '통과'
    return f'{prefix} {run.tool} | {observed} | {len(run.suites)} | {counts} | {status} |', not reasons


def receipt_row(folder, line):
    source = folder / f'verification-resolved-{line}.cdx.json'
    receipt = folder / f'receipt-{line}.json'
    try:
        data = provenance.receipt(phase2.ROOT, line, source)
        provenance.verify(receipt, data)
    except FileNotFoundError:
        reason = 'SBOM·영수증 또는 근거 파일 누락'
    except (OSError, ValueError, KeyError, TypeError, csv.Error, ET.ParseError, RecursionError):
        reason = 'SBOM·배포 근거·영수증 대조 실패'
    else:
        return (f"| {line} | {len(data['matched'])} | {len(data['out_of_scope'])} | "
                f"`{data['verification_resolved']['sha256']}` | 통과 |"), True
    return f'| {line} | — | — | — | 미통과: {reason} |', False


def report(source):
    plan = matrix.collect(source)
    baselines = [run for run in plan if run.scope == 'baseline']
    common = inventory(PROJECT)
    tomcat = inventory(PROJECT / 'tomcat')
    database = inventory(PROJECT / 'database')
    rows = []
    for run in plan:
        row, ok = test_row(run, common)
        rows.append(('공통', row, ok, run.scope != 'excluded'))
    for baseline in baselines:
        sample = inventory(PROJECT / 'sample', baseline.profile)
        for module, label, suites in [('tomcat', 'Tomcat', tomcat), ('database', 'H2·HSQLDB', database),
                                      ('sample', '공식 예제 일부', sample)]:
            run = matrix.Run(baseline.line, baseline.profile, baseline.test_jdk, baseline.target,
                             baseline.servlet_api, baseline.scope)
            run.collect(source, directory=f'{module}-{run.profile}', required=suites.keys())
            row, ok = test_row(run, suites)
            rows.append((label, row, ok, True))
    receipts = [receipt_row(source / 'sbom', run.line) for run in baselines]
    results = [ok for _, _, ok, included in rows if included]
    matched = sum(ok for _, ok in receipts)
    passed = all(results) and matched == len(receipts)
    lines = ['# 실행환경 검증 결과 · 비공식 검증용 · 배포 금지', '',
             f"**{'통과' if passed else '미통과'}** · 시험 조합 {sum(results)}/{len(results)} 통과 · "
             f'빌드 영수증 {matched}/{len(receipts)} 일치', '',
             '## 공통 회귀 시험과 기준 JDK 연동 시험', '',
             '| 대상 | 실행환경 | 요청 JDK | 구분 | 도구 | 관측 JDK | 클래스 | 시험 | 실패 | 오류 | 건너뜀 | 판정 |',
             '| --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    lines.extend(f'| {label} {row}' for label, row, _, _ in rows)
    lines.extend(['', '시험 수는 건너뜀을 포함한 XML의 testcase 수다. 제외 조합은 통과율에 넣지 않는다.',
                  '관측 JDK는 시험 JVM의 주 버전이다. 탐색 결과는 공식 지원 범위를 뜻하지 않는다.', '',
                  '## 기준 Maven 빌드 · SBOM과 영수증', '',
                  '| 실행환경 | 배포 JAR 일치 | 대조 범위 밖 | SBOM SHA-256 | 판정 |',
                  '| --- | ---: | ---: | --- | --- |'])
    lines.extend(row for row, _ in receipts)
    lines.extend(['', '대조 범위 밖의 구성 요소는 배포 JAR과 비교하지 않았다.',
                  '예제 전체 빌드, 운영 환경 호환성, 보안 조치의 효과 또는 배포 승인을 판정하지 않는다.', ''])
    return '\n'.join(lines), passed


def main(argv=None):
    parser = argparse.ArgumentParser(description='한 실행의 JUnit XML과 빌드 영수증을 대조합니다.')
    parser.add_argument('--input', type=Path, required=True, help='검증 결과 루트')
    parser.add_argument('--output', type=Path, required=True, help='Markdown 보고서')
    args = parser.parse_args(argv)
    try:
        text, ok = report(args.input)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding='utf-8', newline='\n')
    except OSError:
        print('검증 보고서 입출력 실패', file=sys.stderr)
        return 1
    if not ok:
        print('미통과 항목이 있습니다. 검증 보고서를 확인하세요.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
