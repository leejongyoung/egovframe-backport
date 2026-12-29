"""기존 계열별 검토 단위에 센터·구독 유지와 공개 Boot 전환 근거를 붙인다."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import date
from http.client import HTTPException
from pathlib import Path
from xml.etree import ElementTree as ET

from . import catalog, notice_drift, phase2, provenance, review_coverage, review_queue, support_calendar
from . import upgrade_compatibility as upgrade
from .release_history import MAX_BYTES, fetch

AS_OF = date.fromisoformat(support_calendar.REVIEWED)
ORIGIN = ('cve', 'line', 'project', 'severity', 'coordinates', 'bom_source', 'advisory', 'fix_evidence',
          'input_sha256', 'state', 'independent_review', 'history_problem', 'fixes', 'oss_fixes',
          'role', 'check', 'remaining')
BOOTS = tuple(dict.fromkeys((*upgrade.TARGETS, *support_calendar.BOMS)))
TARGET_FIELDS = ('version', 'comparison', 'missing_modules', 'boot_oss', 'project_oss', 'route', 'needs')
FIELDS = (*ORIGIN, 'as_of', 'center_family_end', 'center_calendar', 'upstream_oss', 'enterprise_end', 'enterprise_calendar',
          'enterprise_source_access', 'maintenance_needs',
          *(f'boot_{boot}_{field}' for boot in BOOTS for field in TARGET_FIELDS),
          'public_exact_routes', 'remediation')
VENDOR_FIELDS = ('vendor_source', 'vendor_schedule', 'enterprise_documentation', 'center_release', 'center_mention',
                 'oss_mentions', 'oss_not_mentioned', 'oss_mention_scope',
                 *(f'boot_{boot}_product_mention' for boot in upgrade.TARGETS))
CENTER_FIELDS = ('notice_sha256', 'notice_action', 'faq_sha256', 'faq_action', 'decision_source', 'source_relation')


def release_url(project, version):
    slug = project.lower().replace(' ', '-')
    tag = version if project == 'Spring Security' else f'v{version}'
    return f'https://github.com/spring-projects/{slug}/releases/tag/{tag}'


def release_record(url, raw, scope):
    data = json.loads(raw, object_pairs_hook=provenance.unique_object)
    catalog.require(isinstance(data, dict) and data.get('html_url') == url and data.get('draft') is False
                    and data.get('tag_name') == url.rsplit('/', 1)[1]
                    and isinstance(data.get('body'), str) and data['body'].strip(),
                    url, '공개 릴리스 태그 또는 본문 확인 필요')
    # 링크의 소문자 ID도 포함하되 다른 번호의 일부나 원장 밖 번호는 보관하지 않는다.
    mentioned = {m[0].upper() for m in re.finditer(r'\bCVE-[0-9]{4}-[0-9]{4,}\b', data['body'], re.I)}
    return {'published_at': data['published_at'], 'mentions': sorted(scope & mentioned)}


def project_record(project, raw):
    generations = support_calendar.published(project, raw)
    docs = json.loads(raw)['result']['data']['page']['fields'].get('documentation')
    catalog.require(isinstance(docs, list) and docs and all(
        isinstance(doc, dict) and isinstance(doc.get('version'), str) and doc['version'] for doc in docs),
        project, 'Enterprise 문서 버전 목록 확인 필요')
    return {'generations': generations, 'versions': [doc['version'] for doc in docs]}


def vendor_sources(rows, public, path, online):
    scope = {row['cve'] for row, _ in rows}
    if not online:
        data = json.loads(path.read_bytes(), object_pairs_hook=provenance.unique_object)
        catalog.require(data['scope'] == sorted(scope) and isinstance(data['sources'], dict),
                        path, '릴리스 대조 대상 번호 또는 자료 형식 불일치')
        for link, record in data['sources'].items():
            if link.startswith('https://github.com/'):
                ids = record['mentions']
                catalog.require(isinstance(ids, list) and all(i in scope for i in ids),
                                link, '릴리스 언급 목록 확인 필요')
            else:
                versions = record['versions']
                catalog.require(isinstance(versions, list) and versions and all(isinstance(v, str) and v for v in versions),
                                link, 'Enterprise 문서 버전 목록 확인 필요')
        return data['sources']

    sources = {}
    releases = set()
    for row, _ in rows:
        project = row['project']
        url = vendor_url(project)
        if url not in sources:
            sources[url] = project_record(project, fetch(url, 'application/json'))
        releases.add(center_url(row['line']))
        releases.update(release_url(project, fix) for fix in row['oss_fixes'].split(' / '))
    releases.update(release_url(project, version) for (_, project), (version, _) in public.items())
    for url in sorted(releases):
        api = url.replace('github.com/', 'api.github.com/repos/').replace('/releases/tag/', '/releases/tags/')
        sources[url] = release_record(url, fetch(api, 'application/json'), scope)
    provenance.save(path, {'scope': sorted(scope), 'sources': sources})
    return sources


def vendor_url(project):
    return support_calendar.source(project).replace('https://spring.io/', 'https://enterprise.spring.io/')


def center_url(line):
    return f'https://github.com/eGovFramework/egovframe-runtime/releases/tag/{phase2.CURRENT[line]}'


def vendor_evidence(row, public, schedules, sources):
    cve, project = row['cve'], row['project']
    url = vendor_url(project)
    record = sources[url]
    fix = row['fixes'].split(' ')[0]
    series = support_calendar.generation(fix)
    schedule = schedules[project, series]
    observed = record['generations'][series]
    same = all(schedule[field] == observed[key] for field, key in support_calendar.MONTHS.items())

    def mention(link):
        return 'mentioned' if cve in sources[link]['mentions'] else 'not-mentioned'

    center = center_url(row['line'])
    notes = [release_url(project, v) for v in row['oss_fixes'].split(' / ')]
    present, absent = [], []
    for link in notes:
        (present if mention(link) == 'mentioned' else absent).append(link)
    return (url, 'same' if same else 'changed', 'listed' if fix in record['versions'] else 'not-listed',
            center, mention(center), ', '.join(present), ', '.join(absent),
            'none' if not present else 'some' if absent else 'all',
            *(mention(release_url(project, public[boot, project][0])) for boot in upgrade.TARGETS))


def center_documents(paths):
    documents = []
    for name, path in zip(('notice', 'faq'), paths, strict=True):
        with path.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        catalog.require(len(raw) <= MAX_BYTES, path, '센터 자료 크기 제한 초과')
        documents.append((provenance.fingerprint(raw)['sha256'], notice_drift.extract(name, raw.decode('utf-8'))))
    return documents


def center_evidence(row, documents):
    key = row['line'], row['cve']
    for digest, actions in documents:
        detail = actions.get(key)
        if detail:
            catalog.require(detail.project == row['project'], key, '센터 조치 목록의 제품 불일치')
        yield digest
        yield detail.stage if detail else 'not-listed'
    yield row['decision_source']
    yield row['source_relation']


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
        return 'different-lineage'
    if version in same:
        return 'exact'
    if len(same) != 1:
        return 'other-patch'
    return 'earlier' if int(version.split('.')[2]) < int(same[0].split('.')[2]) else 'later'


def public_route(boot, project, modules, fixes, public, schedules):
    if boot in upgrade.TARGETS:
        target, available = public[boot, project]
        missing = ', '.join(sorted(modules - available))
    else:
        target = support_calendar.BOMS[boot][support_calendar.PROJECTS[1:].index(project)]
        missing = None  # 지원표에는 제품 관리 버전만 있다.
    relation = compare_public(target, fixes)
    boot_status = oss_status(schedules, 'Spring Boot', boot)
    product_status = oss_status(schedules, project, target)
    needs = []
    if relation != 'exact':
        needs.append({
            'later': '후속판의 해당 수정 포함 근거',
            'earlier': '명시된 수정판을 관리하는 BOM',
            'other-patch': '해당 패치 번호의 공급자 근거',
            'different-lineage': '대상 계열에 대한 공급자 명시',
        }[relation])
    if missing is None:
        needs.append('제품 BOM의 모듈 대조')
    elif missing:
        needs.append('누락 모듈의 대체 좌표·호환성')
    statuses = (boot_status, product_status)
    if '종료' in statuses:
        route = 'unsupported'
        needs.append('OSS 지원 중인 조합')
    elif statuses != ('종료 전', '종료 전'):
        route = 'unavailable'
        needs.append('공개·지원 기간 확인')
    elif missing or (missing is None and relation == 'exact'):
        route = 'unavailable'
    else:
        route = relation
    needs.append('실제 배포 좌표·사용 조건·전환 회귀')
    return target, relation, missing, boot_status, product_status, route, '; '.join(needs)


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
                   'restricted-unverified', '센터판 반영 근거·구독 권한·해당 계열 제공 여부')
    fixes = row['oss_fixes'].split(' / ')
    catalog.require(all('-' not in release and support_calendar.generation(release) != series for release in fixes),
                    at, '다른 계열 공개 수정판 확인 필요')
    comparisons, routes = [], []
    for boot in BOOTS:
        details = public_route(boot, project, modules, fixes, public, schedules)
        comparisons.extend(details)
        if details[TARGET_FIELDS.index('route')] == 'exact':
            routes.append(boot)
    return ', '.join(routes), (*maintenance, *comparisons)


def export(output, source, repositories, *, vendor_data=None, online=False, center_html=None):
    root = catalog.ROOT
    catalog.require(output.resolve() != source.resolve(), output, '입력과 출력 경로는 달라야 합니다.')
    if center_html:
        catalog.require(vendor_data and not online, output, '--center-html은 보관한 --vendor-data와 함께 사용합니다.')
        catalog.require(all(output.resolve() != path.resolve() for path in center_html),
                        output, '센터 자료와 출력 경로는 달라야 합니다.')
    provenance.check(root)
    versions, schedules = support_calendar.managed(root)
    center, public = load_boms(repositories, versions)
    states = {line: Counter() for line in catalog.LINES}
    counts = {line: Counter() for line in catalog.LINES}

    def classified():
        fields = review_coverage.FIELDS + review_coverage.REFRESH_FIELDS
        for values in review_coverage.coverage_rows(root, states, source=source, detailed=True):
            row = dict(zip(fields, values, strict=True))
            routes, details = classify(row, center, public, schedules)
            counts[row['line']][routes] += 1
            yield row, (*(row[name] for name in ORIGIN), *details, routes, 'unverified')

    with support_calendar.pending_output(output, '.csv', root) as pending:
        if vendor_data is None:
            review_queue.write_csv(pending, FIELDS, (values for _, values in classified()))
        else:
            catalog.require(vendor_data.resolve() not in {source.resolve(), output.resolve()},
                            vendor_data, '공급자 자료와 입출력 경로는 달라야 합니다.')
            rows = list(classified())
            sources = vendor_sources(rows, public, vendor_data, online)
            documents = center_documents(center_html) if center_html else None
            fields = FIELDS + VENDOR_FIELDS + (CENTER_FIELDS if documents else ())

            def evidence():
                for row, values in rows:
                    vendor = vendor_evidence(row, public, schedules, sources)
                    actions = center_evidence(row, documents) if documents else ()
                    yield (*values, *vendor, *actions)

            review_queue.write_csv(pending, fields, evidence())
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--input', type=Path, required=True, help='보관한 tools.sync 정규화 JSON')
    parser.add_argument('--repository', type=Path, action='append', required=True, help='읽기 전용 Maven 저장소 (반복 가능)')
    parser.add_argument('--output', type=Path, required=True, help='저장소 build/ 아래의 경로 비교 CSV')
    parser.add_argument('--vendor-data', type=Path, help='공급자 공개 문서 대조용 JSON (기본: 저장본 읽기)')
    parser.add_argument('--center-html', type=Path, nargs=2, metavar=('NOTICE', 'FAQ'),
                        help='보관한 센터 공지·FAQ의 조치 목록과 같은 계열의 검토 근거 대조 (오프라인)')
    parser.add_argument('--online', action='store_true', help='공개 지원표·릴리스 자료를 조회해 --vendor-data에 저장')
    args = parser.parse_args()
    if args.online and not args.vendor_data:
        parser.error('--online에는 --vendor-data가 필요합니다.')
    try:
        counts = export(args.output, args.input, args.repository, vendor_data=args.vendor_data, online=args.online,
                        center_html=args.center_html)
    except (OSError, HTTPException, ValueError, KeyError, TypeError, ET.ParseError, csv.Error) as exc:
        parser.exit(1, f'검토 경로 대조 중단: {exc}\n')
    for line, totals in counts.items():
        matches = ' · '.join(f'{boots or "없음"}={count}' for boots, count in sorted(totals.items()))
        print(f'{line} · {totals.total()}건 · 공개 전환 대조 일치 {matches} · 조치 미확인 · HOLD')


if __name__ == '__main__':
    main()
