"""지정 실행과 교차 OS 보관본, 현재 검토 근거를 대조해 비공개 인계서를 만든다."""

import argparse
import csv
import json
import re
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import candidate, catalog, phase7_report, platform_results, provenance, review_packet, weekly_health


def platform_status(directory):
    plan = platform_results.baselines()
    expected = len(platform_results.methods())
    snapshot = json.loads(platform_results.SNAPSHOT.read_bytes(), object_pairs_hook=provenance.unique_object)
    holds = platform_results.assess(snapshot, plan, expected)
    evidence = snapshot['evidence']
    run = evidence['run']
    number, attempt = run['run_id'], run['run_attempt']
    link = f'{weekly_health.ACTIONS}/runs/{number}/attempts/{attempt}'
    artifacts = evidence['artifacts']
    planned = len(platform_results.SYSTEMS) * len(plan)
    status = '미통과' if holds else f'통과 {len(artifacts)}/{planned} · 총 {planned * expected}건'
    lines = [f'## 교차 OS · 비공개 Actions 보관본 · {status}', '',
             f"[실행 {number} · 시도 {attempt}]({link}) · 커밋 `{run['head_sha']}`",
             f"- 보관 근거 SHA-256: `{snapshot['sha256']}`",
             f"- 공통 시험 입력 SHA-256: `{evidence['inputs_sha256']}`",
             '- `verification/platform-results.json`을 현재 시험 입력과 대조했다. 해시는 서명이 아니며 '
             '이 커밋 이후의 변경이나 다른 작업의 성공을 증명하지 않는다.']
    lines.extend(f'- {plan[profile]["line"]}: {reason}' for profile, reason in holds.items())
    if directory is None:
        return lines, not holds

    # 최초 반입분에는 run 필드가 없다. 표의 통과 여부와 보관한 영수증과의 일치는 별개다.
    tagged = any('run' in item['receipt'] for item in artifacts.values())
    table, passed = platform_results.report(directory, plan, expected, run if tagged else None)
    names = platform_results.artifact_names(attempt, plan)
    matches = passed and all(
        json.loads((directory / f'{system}-{profile}.json').read_bytes(), object_pairs_hook=provenance.unique_object)
        == artifacts[name]['receipt'] for name, (system, profile) in names.items())
    verdict = '보관본과 일치' if matches else '보관본과 불일치' if passed else '재집계 미통과'
    lines.extend(['', f'### 별도 입력 재집계 · {verdict}', '',
                  '입력 파일의 출처는 판정하지 않는다. 위 실행의 근거는 보관본이다.', '', table.removeprefix('# ')])
    return lines, not holds and matches


def report(source, platform=None, *, repository=None, reviews_file=None, rebuild=None):
    hosted, compared = platform_status(platform)
    documents = phase7_report.document_status(catalog.ROOT)
    # 후보 검토에서 같은 실행의 XML·SBOM·클래스 경로와 권고별 결정·독립 검토 이력까지 대조한다.
    assessment, complete, verified = candidate.evaluate(
        source, repository=repository, reviews_file=reviews_file, rebuild=rebuild)
    lines = ['# Phase 8 · 기여 준비도 인계서 · 비공개', '',
             f'- 지정 실행: **{"통과" if verified else "미통과"}** · JUnit·검증 SBOM·영수증·시험 JAR',
             f'- 교차 OS 대조: **{"통과" if compared else "미통과"}**',
             f'- 내부 후보: **{"근거 충족" if complete else "보류"}** · 외부 제출·배포 승인 아님', '',
             '지정 실행은 한 디렉터리에서 다시 집계했다. 경로로 출처를 추정하거나 교차 OS 결과와 합산하지 않는다. '
             '권고별 결정·독립 승인과 문안 동의는 인계서 생성 시점 기준이다. '
             '기여 경로와 별도 시험 범위는 `contribution/phase8.md`에서 확인한다.', '',
             *hosted, '', *documents, '', re.sub(r'(?m)^#', '##', assessment)]
    return '\n'.join(lines), verified and compared


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='한 실행의 검증 디렉터리')
    parser.add_argument('--platform', type=Path, help='교차 OS 보관본과 대조할 조합별 JSON 디렉터리')
    parser.add_argument('--repository', type=Path, help='관리 모듈의 로컬 Maven 캐시')
    parser.add_argument('--reviews', type=Path, help='파일별 권리 검토 기록')
    parser.add_argument('--rebuild', type=Path, help='실행환경 원본 재빌드 대조 JSON')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .md')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(catalog.ROOT, args.output, '.md')
        inputs = (args.input, args.platform, args.repository, args.reviews, args.rebuild)
        if any(target.is_relative_to(path.resolve()) for path in inputs if path is not None):
            raise ValueError('인계서는 입력 밖에 저장하세요.')
        text, passed = report(args.input, args.platform, repository=args.repository,
                              reviews_file=args.reviews, rebuild=args.rebuild)
        review_packet.save(target, text.encode('utf-8'))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, ParseError) as exc:
        parser.exit(2, f'기여 준비도 인계서 생성 실패: {exc}\n')
    print(f'지정 실행·교차 OS 대조 {"통과" if passed else "미통과"} · 외부 제출·배포 승인 아님')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
