"""잠금 원장과 한 실행의 검증 자료로 계열별 내부 후보 검토서를 만든다. 배포 승인 기능은 없다."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import catalog, classpath_parity, phase2, provenance, review_packet, reviews, sbom_diff, verification_summary

# 아래는 지정 실행의 시험 결과가 아니라 해당 잠금 기준에서 사람이 확인한 미해결 사항이다.
# 디렉터리 존재, 문안 동의, 자동 검사 결과로 이 목록에서 항목을 제거하지 않는다.
RUNTIME_HOLDS = {
    '4.3.2': 'Git 원본 30/31: validation 0.9에 FieldChecks가 없어 MVC 컴파일 실패. '
             '센터 JAR로 대체한 Maven 대조군 30/30은 원본 성공이 아니다. '
             '원본 JAR 전체 SHA-256 일치 0/27. validation 조립 입력을 확인하고 대체 없이 다시 비교한다.',
    '5.1.0-Beta-2': 'Git 원본 패키징 34/34(시험 생략), 별도 MVC 4건 통과. 클래스 일치 31/31이나 '
                   'JAR 전체 SHA-256 일치 0/31. Beta-2 커밋과 센터 5.1.0의 빌드·ZIP 설정을 대조한다.',
}
COMMON_HOLDS = {
    '수정 소스': '센터 포크별 기준 커밋·수정 순서·생성 입력과 배포 해시를 연결하는 빌드 기록 미확인. '
             '소스 JAR만으로 대체하지 않는다. `upstream/origins.csv`와 공급자 기록을 대조한다.',
    '권리': '수정·재배포 승인 근거 없음. 대상 파일별 라이선스, 변경 표시, 저작권·NOTICE, '
          '제3자 조건과 허용 범위를 확인한다(`upstream/rights.md`).',
    '패치': '이식 패치와 독립 검토 승인 없음. 권리 확인 후 원본·수정 커밋, 이식 차이, '
          '변경 전후 회귀 결과 및 후보 산출물 해시와 SBOM을 연결한다(`CONTRIBUTING.md`).',
    '교차 OS': '별도 Linux·Windows 2/4만 관측. Windows 실제 JVM 결과가 필요하다(`verification/platform.md`).',
    '최종 결정': '후보 채택·외부 전달·배포 승인 근거 없음. 검토 범위와 파일별 해시를 고정해 '
             '각 결정을 별도로 확인한다. README 문안 동의로 대신할 수 없다.',
}


def review_counts(current, decisions, line):
    counts = {name: Counter() for name in reviews.PRODUCTS}
    for row in catalog.select(current, 'core', line):
        decision = decisions.get((row['cve'], line))
        counts[row['project']][decision['state'] if decision else 'pending'] += 1
    return counts


def baseline_matches(source, run):
    # Maven과 Gradle이 함께 바뀌면 두 도구 간 대조만으로는 이전 SBOM을 구분할 수 없다.
    directory = source / run.directory
    receipt = directory / classpath_parity.RECEIPT
    if receipt.exists():
        data = json.loads(receipt.read_text(encoding='utf-8'), object_pairs_hook=sbom_diff.unique_object)
    else:
        data = classpath_parity.snapshot(directory / classpath_parity.CLASSPATH, [run])
    modules = classpath_parity.modules(data)
    bom = sbom_diff.load(source / 'sbom' / f'verification-resolved-{run.line}.cdx.json')
    if bom.line != run.line or bom.kind != 'verification-resolved' or len(modules) != len(bom.modules):
        return False
    for key, (version, digest) in modules.items():
        versions = bom.modules.get(':'.join(key))
        if not versions or versions.keys() != {version} or versions[version].hashes != {'SHA-256': digest}:
            return False
    return True


def line_review(line, lock, pins, jars, sources, counts, bound):
    tag = phase2.CURRENT[line]
    release = lock['releases'][tag]
    keys = [key for key, tags in pins.items() if tag in tags and not key[1].endswith('-bom')]
    pairs = sum(jars[k]['status'] == sources[k]['status'] == 'found' for k in keys)
    total = sum(counts.values(), Counter())
    holds = []
    if bound is None:
        holds.append('공통 필수 검사 미통과: 아래 조합별 결과를 확인하고 같은 실행 자료로 다시 대조한다.')
    elif not bound:
        holds.append('기준 Maven과 검증 SBOM의 JAR 좌표·SHA-256 불일치. 다른 실행 자료가 섞였는지 확인한다.')
    if not keys or pairs != len(keys):
        holds.append('배포 근거: 해당 태그의 기본 JAR·소스 JAR 누락을 확인한다.')
    if not total or total['reviewed'] != total.total():
        holds.append('공개 권고: `reviews/decisions.csv`에서 같은 CVE와 계열의 근거를 검토한다. '
                     '대기·검토 중·확인 필요·보류는 완료가 아니다.')
    if line in RUNTIME_HOLDS:
        holds.append('실행환경: ' + RUNTIME_HOLDS[line])
    holds.extend(f'{name}: {detail}' for name, detail in COMMON_HOLDS.items())
    rows = [f'## {line} · {"보류" if holds else "내부 근거 충족"}', '',
            f'- 기준: [{tag}]({release["url"]}) · 실행환경 커밋 `{release["commit"]}`',
            f'- 관리 모듈 중 바이너리·소스 JAR 원장 쌍: {pairs}/{len(keys)} (POM 전용 BOM 제외)',
            f'- 기준 Maven ↔ 검증 SBOM: {"미대조" if bound is None else "일치" if bound else "불일치"}',
            f'- 핵심 공개 권고 검토 완료: {total["reviewed"]}/{total.total()} (Boot 별도)', '',
            '| 제품 | pending | reviewing | needs-confirmation | deferred | reviewed |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for product, group in counts.items():
        rows.append(f'| {product} | {group["pending"]} | {group["reviewing"]} | '
                    f'{group["needs-confirmation"]} | {group["deferred"]} | {group["reviewed"]} |')
    rows.extend(['', *(f'- {hold}' for hold in holds), ''])
    return rows, not holds


def report(source):
    root = catalog.ROOT
    if not source.is_dir():
        raise ValueError('한 실행의 검증 결과 디렉터리가 필요합니다.')
    lock, pins, jars = provenance.check(root)
    if lock['snapshot_sha256'] != review_packet.SNAPSHOT:
        raise ValueError('잠금 기준이 변경됐습니다. 재빌드 관측값과 보류 사유를 다시 검토하세요.')
    sources = phase2.evidence(root, '-sources.jar', pins)
    _, current, previous = catalog.load(root)
    notes = reviews.load_reviews(current, root)
    decisions = reviews.load_decisions(notes, root)
    reviews.check_boot(current, previous, root)
    # 저장된 summary.md나 다른 실행의 통과 표시를 신뢰하지 않는다.
    verification, verified = verification_summary.report(source)
    runs = classpath_parity.plan()
    parity, matched = classpath_parity.report(source, runs)
    bindings = {}
    if verified and matched:
        bindings = {run.line: baseline_matches(source, run) for run in runs if run.scope == 'baseline'}
    complete = True
    lines = ['# 내부 릴리스 후보 검토 · 비공식 · 배포 금지', '',
             f'원장 {len(lock["files"])}개 잠금 대조 · 스냅샷 `{lock["snapshot_sha256"]}`', '',
             '## 지정 실행의 공통 필수 조건', '',
             f'- JUnit·검증 SBOM·빌드 영수증: {"통과" if verified else "미통과 — 아래 실패 조합과 영수증 확인"}',
             f'- Maven·Gradle 시험 JAR: {"일치" if matched else "미통과 — 아래 누락·버전·해시 차이 확인"}', '',
             '세부 결과는 아래 계열별 표를 따른다. 두 검사 모두 필요하며 성공해도 보안 조치나 배포를 승인하지 않는다. '
             '실행환경 재빌드·권리·패치·교차 OS 근거는 지정 실행과 별도인 2026-12-29 검토 기록이다.', '']
    for line in catalog.LINES:
        rows, ready = line_review(line, lock, pins, jars, sources, review_counts(current, decisions, line),
                                  bindings.get(line))
        lines.extend(rows)
        complete &= ready
    lines.extend(['## 지정 실행 재집계', '', verification.removeprefix('# '), parity])
    return '\n'.join(lines), complete


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='한 실행의 검증 결과 디렉터리')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .md')
    parser.add_argument('--strict', action='store_true', help='검토 미완료 시 보고서를 남기고 1로 종료')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(catalog.ROOT, args.output, '.md')
        if target.is_relative_to(args.input.resolve()):
            raise ValueError('검증 입력 밖에 검토서를 저장하세요.')
        text, complete = report(args.input)
        review_packet.save(target, text.encode('utf-8'))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, ParseError) as exc:
        parser.exit(2, f'후보 검토서 생성 실패: {exc}\n')
    print(f'내부 검토 {"근거 충족" if complete else "보류"} · 배포 승인 아님')
    return int(args.strict and not complete)


if __name__ == '__main__':
    raise SystemExit(main())
