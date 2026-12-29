"""같은 실행환경 계열의 두 검증 실행에서 의존성과 시험 결과를 대조합니다."""

import argparse
import csv
from pathlib import Path

from . import classpath_parity, matrix, phase2, review_packet, sbom_diff, verification_summary


def dependencies(source, label, plan, baseline):
    folder = source / 'sbom'
    row, verified = verification_summary.receipt_row(folder, baseline.line)
    if not verified:
        raise ValueError(f'{label}: 해당 계열의 검증 SBOM·배포 근거·빌드 영수증 대조 실패')
    _, matched, inventories = classpath_parity.report(source, plan)
    if not matched:
        raise ValueError(f'{label}: 공통 시험의 Maven·Gradle 의존성 대조 실패 (tools.classpath_parity 확인)')
    bom = sbom_diff.load(folder / f'verification-resolved-{baseline.line}.cdx.json')
    if not classpath_parity.baseline_matches(inventories[baseline.directory], baseline.line, bom):
        raise ValueError(f'{label}: 기준 Maven과 검증 SBOM의 좌표·SHA-256 불일치')
    return bom, f'| {label} {row}'


def jobs(plan, baseline):
    project = verification_summary.PROJECT
    common = verification_summary.inventory(project)
    for run in plan:
        if run.line == baseline.line:
            yield run, run.directory, '공통', common
    for module, label in [('tomcat', 'Tomcat'), ('database', 'H2·HSQLDB'), ('sample', '공식 예제 일부')]:
        source_set = baseline.profile if module == 'sample' else 'test'
        yield (baseline, f'{module}-{baseline.profile}', label,
               verification_summary.inventory(project / module, source_set))


def observe(source, label, job, directory, suites):
    run = matrix.Run(job.line, job.profile, job.test_jdk, job.target, job.servlet_api, job.scope)
    run.collect(source, directory=directory, required=suites.keys())
    outcomes = [run.counts[key] for key, _ in matrix.OUTCOMES.values()]
    expected = {f'{suite}.{method}' for suite, methods in suites.items() for method in methods}
    # matrix records one issue per failed/errored/skipped case. Additional issues
    # mean the XML, runtime or accounting is invalid, not an observed regression.
    if (not suites or not all(suites.values()) or run.suites != suites.keys() or run.tests != expected
            or len(run.issues) != sum(outcomes) or len(run.versions) != 1):
        raise ValueError(f'{label}: {directory}의 XML·실행환경·JVM·시험 목록 또는 집계 불일치')
    counts = ' / '.join(map(str, (run.counts['tests'], *outcomes)))
    return counts, not any(outcomes), next(iter(run.versions))


def report(before, after, line):
    before, after = before.resolve(strict=True), after.resolve(strict=True)
    if (not before.is_dir() or not after.is_dir() or before.is_relative_to(after) or after.is_relative_to(before)):
        raise ValueError('서로 분리된 두 실행 디렉터리가 필요합니다.')
    if any(path.is_symlink() for source in (before, after) for path in source.rglob('*')):
        raise ValueError('검증 실행 안에 다른 자료를 가리키는 심볼릭 링크가 있습니다.')
    plan = classpath_parity.plan()
    baseline = next(run for run in plan if run.line == line and run.scope == 'baseline')
    left, old_receipt = dependencies(before, '변경 전', plan, baseline)
    right, new_receipt = dependencies(after, '변경 후', plan, baseline)
    rows = []
    passed = True
    for job, directory, label, suites in jobs(plan, baseline):
        old, ok_before, jvm_before = observe(before, '변경 전', job, directory, suites)
        new, ok_after, jvm_after = observe(after, '변경 후', job, directory, suites)
        passed &= ok_before and ok_after
        transition = f'{"통과" if ok_before else "미통과"} → {"통과" if ok_after else "미통과"}'
        rows.append(f'| {label} | {job.tool} {job.test_jdk} | {old} | {new} | {transition} | '
                    f'{"같음" if jvm_before == jvm_after else "다름"} |')

    detail, changed = sbom_diff.report(left, right)
    drift = any(component.hashes != right.modules[module][version].hashes
                for module, versions in left.modules.items() for version, component in versions.items()
                if version in right.modules.get(module, {}))
    summary = '좌표·SHA-256 차이 있음' if changed else '좌표·SHA-256 차이 없음 — 의존성 교체를 시험한 근거가 아니다.'
    lines = [f'# {line} 의존성 변경 전후 검토 · 비공식', '', f'**{summary}**', '']
    if drift:
        lines.extend(['> 같은 좌표의 SHA-256 불일치: 두 입력을 보존하고 JAR 출처를 확인한다.', ''])
    lines.extend(['## 시험 관측값', '',
                  '| 대상 | 도구·JDK | 변경 전 | 변경 후 | 시험 결과 | JVM 버전 문자열 |',
                  '| --- | --- | --- | --- | --- | --- |', *rows, '',
                  '수치는 전체 / 실패 / 오류 / 건너뜀 순이다. JDK는 주 버전이며 Gradle은 탐색 조합이다.',
                  '시험 결과의 차이를 의존성 변경 탓으로 단정하거나 운영 호환성·보안 조치 효과·배포 승인을 판정하지 않는다.', '',
                  '## 공통 시험의 JAR과 빌드 영수증', '',
                  '두 실행 모두 Maven·Gradle 대조 통과. 선택 계열의 기준 Maven과 검증 SBOM은 각 실행 안에서 일치한다.', '',
                  '| 입력 | 계열 | 배포 JAR 일치 | 대조 범위 밖 | SBOM SHA-256 | 영수증 |',
                  '| --- | --- | ---: | ---: | --- | --- |', old_receipt, new_receipt, '',
                  '별도 연동 시험의 전체 클래스 경로는 비교하지 않았다. 아래 기준은 변경 전, 비교는 변경 후다.', '',
                  detail.replace('# ', '## ')])
    return '\n'.join(lines), passed and not drift


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--before', required=True, type=Path, help='변경 전 검증 실행 루트')
    parser.add_argument('--after', required=True, type=Path, help='변경 후 검증 실행 루트')
    parser.add_argument('--line', required=True, choices=phase2.CURRENT)
    parser.add_argument('--output', required=True, type=Path, help='두 실행 밖의 저장소 build/ 아래 .md')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(phase2.ROOT, args.output, '.md')
        if any(target.is_relative_to(source.resolve()) for source in (args.before, args.after)):
            raise ValueError('두 검증 실행 밖에 보고서를 저장하세요.')
        text, ok = report(args.before, args.after, args.line)
        review_packet.save(target, text.encode('utf-8'))
    except ValueError as exc:
        parser.exit(2, f'비교 불가: {exc}\n')
    except (OSError, RuntimeError, csv.Error):
        parser.exit(2, '검증 입력을 읽거나 보고서를 기록할 수 없습니다.\n')
    print(f'{args.line} 전후 대조: {"시험 미통과 또는 동일 좌표 해시 차이" if not ok else "보고서 생성"} · 호환성 판정 아님')
    return int(not ok)


if __name__ == '__main__':
    raise SystemExit(main())
