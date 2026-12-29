"""한 실행의 검증 결과와 현재 두 검토 원장을 비공개 인계용 Markdown으로 정리한다."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import catalog, document_reviews, review_coverage, review_packet, verification_summary


def review_status(root):
    counts = {line: Counter() for line in catalog.LINES}
    distinct = {row[0] for row in review_coverage.coverage_rows(root, counts)}
    total = sum(counts.values(), Counter())
    lines = [f'## 공개 권고 {len(distinct)}건 · 계열별 문서 검토 {total["reviewed"]}/{total.total()}건 완료', '',
             '| 실행환경 | 검토 단위 | 대기 | 검토 중 | 공급자 확인 필요 | 보류 | 완료 |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for line, group in counts.items():
        lines.append(f'| {line} | {group.total()} | {group["pending"]} | {group["reviewing"]} | '
                     f'{group["needs-confirmation"]} | {group["deferred"]} | {group["reviewed"]} |')
    lines.extend(['', '`reviews/decisions.csv`에서 같은 권고도 계열별로 센다. Boot·이전 권고는 별도다. '
                  '`reviewed`는 문서 대조 완료이며 독립 승인이나 조치 확인이 아니다.',
                  '미완료 건은 `reviews/coverage.md`에 따라 사용 조건·공개 근거·남은 질문을 대조한다.'])
    return lines


def document_status(root):
    documents = list(document_reviews.check(root))
    approved = sum(state == 'approved' for _, _, state, _ in documents)
    lines = [f'## 제출 초안 · 내부 문안 동의 {approved}/{len(documents)}건', '',
             '| 문서 | 최신 상태 | 현재 SHA-256 |', '| --- | --- | --- |']
    for name, digest, state, stale in documents:
        note = ' · 원문 변경, 재검토' if stale else ''
        lines.append(f'| `{name}` | {state}{note} | `{digest}` |')
    lines.extend(['', '`contribution/document-reviews.csv`의 마지막 결정과 현재 원문을 대조했다. '
                  'README 패치와 PR 문안은 각각 동의가 필요하다.',
                  '모두 `approved`여도 외부 제출은 보류한다. `contribution/approval.md`에 따라 '
                  '최종 파일·수신처·공개 범위별 명시적 허가를 따로 확인한다.'])
    return lines


def report(source, root=catalog.ROOT):
    if not source.is_dir():
        raise ValueError('한 실행의 검증 디렉터리가 필요합니다.')
    verification, passed = verification_summary.report(source)
    action = ('지정 실행의 정상 기능·영수증 대조 통과. 결과를 내부 검토에 사용한다.' if passed else
              '지정 실행 미통과. 아래 실패 조합·영수증을 확인하고 통과 근거로 인용하지 않는다.')
    lines = ['# Phase 7 · 기여 준비도 인계서 · 비공개', '', f'**{action}**', '',
             '시험은 지정한 실행, 검토 상태는 보고서 생성 시점의 저장소 기준이다. '
             '실제 게시·전달 여부와 원격 최신 상태는 조회하지 않는다.', '',
             *review_status(root), '', *document_status(root), '',
             '## 다음 판단 · 지정 실행 밖의 근거', '',
             '- 4.3.2(Java 8·javax): `artifacts/fieldchecks.md`에서 validation 0.9 조립 입력을 확인한다. '
             '센터 JAR 대조군과 Git 원본 빌드를 구분한다.',
             '- 5.1.0-Beta-2(Java 17·jakarta): `artifacts/jar-comparison.md`에서 클래스와 JAR 전체를 '
             '따로 대조한다. Maven 버전 5.1.0은 정식 릴리스 증명이 아니다.',
             '- 양쪽 모두 센터 수정 커밋·빌드 입력과 배포 해시의 연결, 파일별 라이선스·고지·재배포 허가를 '
             '`upstream/permissions.md`에서 별도 확인한다. 근거 없이는 이식·배포를 보류한다.',
             '- `contribution/phase7.md`에서 기여 경로를 고른다. 내부 후보 검토는 `tools.candidate`로 분리한다.', '',
             '## 지정 실행 · JUnit XML과 검증 SBOM 재집계', '', verification.removeprefix('# ')]
    return '\n'.join(lines), passed


def main(argv=None, root=catalog.ROOT):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='한 실행의 검증 디렉터리')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .md')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(root, args.output, '.md')
        if target.is_relative_to(args.input.resolve()):
            raise ValueError('보고서는 검증 입력 밖에 저장하세요.')
        text, passed = report(args.input, root)
        review_packet.save(target, text.encode('utf-8'))
    except (OSError, ValueError, KeyError, csv.Error, ParseError) as exc:
        parser.exit(2, f'기여 준비도 인계서 생성 실패: {exc}\n')
    print(f'내부 인계서 생성 · 지정 실행 {"통과" if passed else "미통과"} · 외부 제출·배포 승인 아님')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
