"""기존 계열별 검토 단위에 센터·구독 유지와 공개 Boot 전환 근거를 붙인다 (오프라인)."""

import argparse
import csv
from collections import Counter
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

from . import catalog, provenance, review_coverage, review_queue, support_calendar, upgrade_compatibility as upgrade

AS_OF = date.fromisoformat(support_calendar.REVIEWED)
ORIGIN = ('cve', 'line', 'project', 'severity', 'coordinates', 'bom_source', 'advisory', 'fix_evidence',
          'input_sha256', 'state', 'independent_review', 'history_problem', 'fixes', 'oss_fixes')
TARGET_FIELDS = ('version', 'comparison', 'missing_modules', 'boot_oss', 'project_oss')
FIELDS = (*ORIGIN, 'as_of', 'center_family_end', 'center_calendar', 'upstream_oss', 'enterprise_end', 'enterprise_calendar',
          'enterprise_source_access', *(f'boot_{boot}_{field}' for boot in upgrade.TARGETS for field in TARGET_FIELDS),
          'public_exact_routes', 'remediation')


def load_boms(repositories, versions):
    read = upgrade.reader(repositories, online=False)

    def managed(gav):
        return upgrade.managed(read(gav, '.pom'), gav)

    def product(project, version):
        entries = managed((*upgrade.BOMS[project], version))
        return version, {f'{group}:{name}' for group, name in entries}

    center = {(line, project): product(project, versions[line, project])
              for line in catalog.LINES for project in upgrade.BOMS}
    public = {}
    for boot in upgrade.TARGETS:
        imports = managed((upgrade.BOOT, 'spring-boot-dependencies', boot))
        if boot in support_calendar.BOMS:
            actual = tuple(imports[upgrade.BOMS[p]] for p in support_calendar.PROJECTS[1:])
            catalog.require(actual == support_calendar.BOMS[boot], boot, '지원표와 공개 BOM 관리 버전 불일치')
        for project, key in upgrade.BOMS.items():
            public[boot, project] = product(project, imports[key])
    return center, public


def oss_status(schedules, project, version):
    row = schedules[project, support_calendar.generation(version)]
    end = row['oss_date'] if row['oss_date'] != '-' else row['oss_end']
    return support_calendar.status(AS_OF, end, row['initial'])


def compare_public(version, fixes):
    # 공개판의 패치 번호만 비교한다. 센터 접미사를 떼거나 다른 마이너를 정렬하지 않는다.
    series = support_calendar.generation(version)
    same = [fix for fix in fixes if support_calendar.generation(fix) == series]
    if not same:
        return 'unlisted-series'
    if version in same:
        return 'exact'
    if len(same) != 1:
        return 'other-patch'
    return 'earlier' if int(version.split('.')[2]) < int(same[0].split('.')[2]) else 'later'


def classify(row, center, public, schedules):
    line, project = row['line'], row['project']
    at = f"{row['cve']} {line}"
    catalog.require(row['comparison'] == 'same', at, 'Spring 공개 목록 재대조 필요')
    version, managed = center[line, project]
    modules = set()
    for gav in row['coordinates'].split(', '):
        ga, _, pin = gav.rpartition(':')
        catalog.require(pin == version and ga in managed, at, f'센터 BOM과 관리 좌표 불일치: {gav}')
        modules.add(ga)
    series = support_calendar.generation(version)
    fix, marker, kind = row['fixes'].partition(' ')
    catalog.require(marker and kind == '(enterprise)' and '-' not in fix and support_calendar.generation(fix) == series,
                    at, '동일 계열 구독 수정판 확인 필요')
    enterprise = schedules[project, series]
    center_end = support_calendar.CENTER[line][1]
    maintenance = (AS_OF, center_end, support_calendar.status(AS_OF, center_end),
                   oss_status(schedules, project, version), enterprise['enterprise_end'],
                   support_calendar.status(AS_OF, enterprise['enterprise_end'], enterprise['initial']),
                   'restricted-unverified')
    fixes = row['oss_fixes'].split(' / ')
    catalog.require(all('-' not in release and support_calendar.generation(release) != series for release in fixes),
                    at, '다른 계열 공개 수정판 확인 필요')
    comparisons, routes = [], []
    for boot in upgrade.TARGETS:
        target, available = public[boot, project]
        relation = compare_public(target, fixes)
        missing = ', '.join(sorted(modules - available))
        boot_status = oss_status(schedules, 'Spring Boot', boot)
        product_status = oss_status(schedules, project, target)
        comparisons.extend((target, relation, missing, boot_status, product_status))
        if relation == 'exact' and not missing and boot_status == product_status == '종료 전':
            routes.append(boot)
    return ', '.join(routes), (*maintenance, *comparisons)


def export(output, source, repositories):
    root = catalog.ROOT
    catalog.require(output.resolve() != source.resolve(), output, '입력과 출력 경로는 달라야 합니다.')
    provenance.check(root)
    versions, schedules = support_calendar.managed(root)
    center, public = load_boms(repositories, versions)
    states = {line: Counter() for line in catalog.LINES}
    counts = {line: Counter() for line in catalog.LINES}

    def rows():
        fields = review_coverage.FIELDS + review_coverage.REFRESH_FIELDS
        for values in review_coverage.coverage_rows(root, states, source=source, detailed=True):
            row = dict(zip(fields, values, strict=True))
            routes, details = classify(row, center, public, schedules)
            counts[row['line']][routes] += 1
            yield (*(row[name] for name in ORIGIN), *details, routes, 'unverified')

    with support_calendar.pending_output(output, '.csv', root) as pending:
        review_queue.write_csv(pending, FIELDS, rows())
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='보관한 tools.sync 정규화 JSON')
    parser.add_argument('--repository', type=Path, action='append', required=True, help='읽기 전용 Maven 저장소 (반복 가능)')
    parser.add_argument('--output', type=Path, required=True, help='저장소 build/ 아래의 경로 비교 CSV')
    args = parser.parse_args()
    try:
        counts = export(args.output, args.input, args.repository)
    except (OSError, ValueError, KeyError, ET.ParseError, csv.Error) as exc:
        parser.exit(1, f'검토 경로 대조 중단: {exc}\n')
    for line, totals in counts.items():
        matches = ' · '.join(f'{boots or "없음"}={count}' for boots, count in sorted(totals.items()))
        print(f'{line} · {totals.total()}건 · 공개 전환 대조 일치 {matches} · 조치 미확인 · HOLD')


if __name__ == '__main__':
    main()
