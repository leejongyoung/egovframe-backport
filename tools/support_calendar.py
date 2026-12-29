"""검토한 Spring 지원 일정을 기준일별로 표시하거나 공개 지원표에서 갱신안을 만든다."""

import argparse
import csv
import json
import re
from contextlib import contextmanager
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory

from . import catalog
from .catalog import require
from .provenance import unique_object
from .release_history import fetch
from .triage import iso_date

REVIEWED = '2026-12-30'
PROJECTS = ('Spring Boot', 'Spring Framework', 'Spring Security', 'Spring Integration')
FIELDS = 'project generation initial oss_end enterprise_end oss_date notice enterprise_example'.split()
MONTHS = {'initial': 'initialRelease', 'oss_end': 'ossSupportEnd', 'enterprise_end': 'enterpriseSupportEnd'}
# 공개 spring-boot-dependencies POM의 관리값을 PROJECTS[1:] 순으로 기록한다.
BOMS = {
    '2.7.18': ('5.3.31', '5.7.11', '5.5.20'),
    '3.5.16': ('6.2.19', '6.5.11', '6.5.10'),
    '4.0.11': ('7.0.12', '7.0.10', '7.0.9'),
    '4.1.4': ('7.0.12', '7.1.4', '7.1.4'),
    '4.2.1': ('7.1.1', '7.2.1', '7.2.1'),
}
CENTER = {'4.3.2': ('4.x', '2029-06'), '5.1.0-Beta-2': ('5.x', '2032-06')}
CENTER_NOTICE = 'https://open.egovframe.org/oc/support/noticeItem.do?nttId=21217'
ENTERPRISE_POLICY = ('https://techdocs.broadcom.com/us/en/truesource-software/platform/'
                     'truesource-spring-enterprise/commercial/tse/support-lifecycle.html')


def generation(version):
    match = re.fullmatch(r'([1-9][0-9]*\.(?:0|[1-9][0-9]*))\.[0-9]+(?:-egov\.[1-9][0-9]*)?', version)
    require(match, version, '정식 버전 또는 센터 백포팅 버전 필요')
    return match[1] + '.x'


def source(project):
    return f"https://spring.io/page-data/projects/{project.lower().replace(' ', '-')}/page-data.json"


def notice_date(at, notice):
    match = re.fullmatch(r'https://spring\.io/blog/([0-9]{4}/[0-9]{2}/[0-9]{2})/[a-z0-9-]+/?', notice)
    require(match, at, '게시일이 있는 Spring 블로그 공지 필요')
    return iso_date(match[1].replace('/', '-'))


def validate_period(at, row):
    initial, oss, enterprise = row['initial'], row['oss_end'], row['enterprise_end']
    for month in (initial, oss, enterprise):
        require(isinstance(month, str), at, '지원 월 누락')
        iso_date(month + '-01')
    require(initial <= oss <= enterprise, at, '지원 기간 순서 오류')
    day, notice = row['oss_date'], row['notice']
    if day == '-':
        require(notice == '-', at, '종료 공지의 날짜 누락')
    else:
        iso_date(day)
        notice_date(at, notice)
        require(initial <= day[:7] <= enterprise, at, '종료 공지 날짜 오류')


def schedules(root):
    rows = {}
    for at, row in catalog.table(root, 'compatibility/support.csv', FIELDS):
        project, series = key = row['project'], row['generation']
        require(project in PROJECTS and re.fullmatch(r'[1-9][0-9]*\.(0|[1-9][0-9]*)\.x', series),
                at, '제품 또는 계열 오류')
        require(key not in rows, at, '제품·계열 중복')
        validate_period(at, row)
        example = row['enterprise_example']
        require(example == '-' or re.fullmatch(re.escape(series[:-1]) + r'[0-9]+(?:\.[0-9]+)?', example),
                at, 'Enterprise 예시 계열 불일치')
        rows[key] = row
    return rows


def status(as_of, end, initial=None):
    today = as_of.isoformat()
    if initial and today[:7] <= initial:
        return '공개 전' if today[:7] < initial else '최초 공개 월'
    point = today[:len(end)]
    if point == end:
        return '종료 월' if len(end) == 7 else '종료일'
    return '종료 전' if point < end else '종료'


def managed(root):
    versions, _ = catalog.compatibility(root)
    rows = schedules(root)
    linked = set()
    for line in catalog.LINES:
        for project in PROJECTS:
            version = versions.get((line, project))
            require(version, line, f'{project} 관리 버전 누락')
            if project == 'Spring Boot':
                require(version in BOMS, version, '공개 Boot BOM 재대조 필요')
            linked.add((project, generation(version)))
    for boot, deps in BOMS.items():
        for project, version in zip(PROJECTS, (boot, *deps), strict=True):
            linked.add((project, generation(version)))
    require(linked == rows.keys(), 'support.csv', f'관리 버전·Boot BOM과 지원표 불일치: {sorted(linked ^ rows.keys())}')
    return versions, rows


def render(as_of, root=catalog.ROOT):
    versions, rows = managed(root)
    report = [
        '# Spring 계열별 지원 일정', '',
        f'기준일 {as_of} · 공개 자료 확인일 {REVIEWED}. 기준일은 일정 비교에만 쓰며 과거 배포 상태를 복원하지 않는다.', '',
        '## 센터 서비스와 실행환경 관리 버전', '',
        '| 실행환경 | 센터 서비스 종료 | 제품 | 관리 버전 | Spring 계열 | Enterprise 문서 예시 |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for line in catalog.LINES:
        family, end = CENTER[line]
        for project in PROJECTS:
            version = versions[line, project]
            key = project, generation(version)
            slug = project.lower().replace(' ', '-')
            example = rows[key]['enterprise_example']
            ref = f'[{example}](https://enterprise.spring.io/page-data/projects/{slug}/page-data.json)' \
                if example != '-' else '미확인'
            report.append(f'| {line} | {family} {end} ({status(as_of, end)}) | {project} | `{version}` | {key[1]} | {ref} |')
    report.extend([
        '', f'[2026-11-13 사무국 공지]({CENTER_NOTICE})는 계열 단위다. 개별 태그·베타의 보장 기한과 다음 백포팅 일정은 미확인이다. '
        'Enterprise 종료 월과 문서 예시는 계약 기간·사용 자격·센터 조합 지원을 뜻하지 않는다. '
        '4.3.2·5.1.0-Beta-2와 `egov.3` 모두 HOLD다.', '',
        '## 공개 Boot BOM 비교', '',
        '| Boot 원본 POM | Framework | Security | Integration |', '| --- | --- | --- | --- |',
    ])
    for boot, deps in BOMS.items():
        url = f'https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/{boot}/spring-boot-dependencies-{boot}.pom'
        report.append(f'| [{boot}]({url}) | ' + ' | '.join(deps) + ' |')
    report.extend([
        '', '## Spring 공개 지원표와 종료 공지', '',
        '| 제품 | 계열 | 최초 공개 | OSS 종료 월 | 표 기준 | 공지 게시일 | 공지 기준일 | 공지 기준 | Enterprise 종료 월 | Enterprise 비교 |',
        '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |',
    ])
    for (project, series), row in rows.items():
        initial, oss, enterprise = row['initial'], row['oss_end'], row['enterprise_end']
        day = row['oss_date']
        event = '미확인 | - | -'
        if day != '-':
            posted = notice_date((project, series), row['notice'])
            if day == posted.isoformat():
                comparison = '종료 발표 전' if as_of < posted else '종료 발표일' if as_of == posted else '종료 발표 후'
                event = f"[{posted}]({row['notice']}) | 게시일 | {comparison}"
            else:
                event = f"[{posted}]({row['notice']}) | {day} | {status(as_of, day, initial)}"
        report.append(f'| [{project}]({source(project)}) | {series} | {initial} | {oss} | '
                      f'{status(as_of, oss, initial)} | {event} | {enterprise} | {status(as_of, enterprise, initial)} |')
    report.extend([
        '', 'OSS는 명시한 종료일 또는 종료 발표일을 우선하고, 없으면 월만 비교한다. 종료 월 안에서는 일자를 추정하지 않는다. '
        f'[Broadcom의 Boot 2.7.0 예시]({ENTERPRISE_POLICY})는 2023-06-30이지만 2.7.18 종료 발표는 2023-11-23이다. '
        '발표 전까지 지원을 보장했다는 뜻은 아니다. '
        '[Integration 5.5.20 최종 OSS 발표](https://spring.io/blog/2023/11/22/spring-integration-6-2-goes-ga)는 '
        '지원표의 종료 월보다 늦지만 별도 종료일은 명시하지 않았다.', '',
        '[Spring 지원 정책](https://spring.io/support-policy/)과 센터 지원은 별개다. '
        '공개 지원 종료 후에는 센터 반영 공지, 상용 계약 범위, OSS 지원 계열 전환 시험을 구분해 검토한다. '
        '특정 패치 적용·호환성·권고 판정은 이 표로 바꾸지 않는다.', '',
    ])
    return '\n'.join(report)


@contextmanager
def pending_output(output, suffix, root):
    target = output.resolve()
    require(target.is_relative_to(root.resolve() / 'build') and target.suffix == suffix and not output.is_symlink(),
            output, f'저장소 build/ 아래의 {suffix} 파일 필요')
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        yield pending
        pending.replace(target)


def export(output, as_of, root=catalog.ROOT):
    with pending_output(output, '.md', root) as pending:
        pending.write_text(render(as_of, root), encoding='utf-8', newline='\n')


def published(project, raw):
    try:
        fields = json.loads(raw, object_pairs_hook=unique_object)['result']['data']['page']['fields']
        slug = fields['slug']
        generations = fields['support']['generations']
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f'{project}: 공개 지원표 형식 오류') from exc
    require(slug == project.lower().replace(' ', '-'), project, '공개 지원표 제품 불일치')
    require(isinstance(generations, list) and generations, project, '공개 지원 계열 누락')
    result = {}
    for item in generations:
        series = item.get('generation') if isinstance(item, dict) else None
        require(isinstance(series, str) and series and series not in result, project, '공개 지원 계열 누락 또는 중복')
        result[series] = item
    return result


def propose(output, root=catalog.ROOT, reader=fetch):
    with pending_output(output, '.csv', root) as pending:
        _, rows = managed(root)
        tables = {project: published(project, reader(source(project), 'application/json')) for project in PROJECTS}
        changes = []
        for (project, series), row in rows.items():
            at = f'{project} {series}'
            item = tables[project].get(series)
            require(item is not None, at, '공개 지원표에서 관리 계열 누락')
            for field, key in MONTHS.items():
                new = item.get(key)
                if row[field] != new:
                    changes.append(f"| {at} | `{field}` | {row[field]} | {new} | {row['oss_date']} |")
                    row[field] = new
            validate_period(at, row)
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows.values())
    report = ['## Spring 공개 지원표 대조', '',
              ' · '.join(f'[{project}]({source(project)})' for project in PROJECTS), '',
              f'원장 {len(rows)}개 계열 중 변경 제안 {len(changes)}항목. 원장과 종료 공지는 변경하지 않습니다.']
    if changes:
        report.extend(['', '| 제품·계열 | 항목 | 기존 | 공개표 | 우선 적용하는 OSS 공지일 |',
                       '| --- | --- | --- | --- | --- |', *changes])
    return '\n'.join(report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--as-of', type=iso_date, metavar='YYYY-MM-DD', help='원장 기준 오프라인 일정 생성')
    mode.add_argument('--online', action='store_true', help='Spring 공개 지원표 대조 및 원장 갱신안 생성')
    parser.add_argument('--output', required=True, type=Path, help='저장소 build/ 아래의 일정(.md) 또는 갱신안(.csv)')
    args = parser.parse_args(argv)
    try:
        if args.online:
            print(propose(args.output))
            return
        export(args.output, args.as_of)
    except (OSError, HTTPException, ValueError, csv.Error) as exc:
        parser.exit(1, f'지원 일정 생성 실패: {exc}\n')
    print(f'지원 일정 생성 완료 · {args.as_of} · {args.output}')


if __name__ == '__main__':
    main()
