"""센터와 JDK 17 대조군의 공통 JAR 항목 시각을 헤더별로 집계한다."""

import argparse
import csv
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from struct import Struct
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import cache, jar_compare, phase2, rebuild_report


EXTRA_HEADER = Struct('<HH')
KST = timezone(timedelta(hours=9))


def local_time(raw):
    # APPNOTE §4.3.7: little-endian 시각 2바이트 뒤에 날짜 2바이트가 온다.
    return datetime(1980 + (raw >> 25), (raw >> 21) & 15, (raw >> 16) & 31,
                    (raw >> 11) & 31, (raw >> 5) & 63, (raw & 31) * 2)


def extra_ids(data):
    # 식별자만 센다. 예컨대 0x5455에도 수정 시각이 없을 수 있다.
    offset = 0
    ids = set()
    while offset < len(data):
        if len(data) - offset < EXTRA_HEADER.size:
            raise BadZipFile('잘린 ZIP 추가 필드 헤더')
        field, length = EXTRA_HEADER.unpack_from(data, offset)
        offset += EXTRA_HEADER.size + length
        if offset > len(data):
            raise BadZipFile('잘린 ZIP 추가 필드 값')
        ids.add(f'0x{field:04x}')
    return ids


def category(name):
    if name.endswith('/'):
        return 'directories'
    if name.upper() == jar_compare.MANIFEST:
        return 'manifest'
    if jar_compare.MAVEN.fullmatch(name):
        return name.rsplit('/', 1)[1]
    return jar_compare.kind(name)


def profile(archive, common):
    times = defaultdict(Counter)
    inconsistent = {}
    central_ids, local_ids = Counter(), Counter()
    with_extra = 0
    for name in common:
        entry, local = archive.entries[name], archive.local[name]
        central = datetime(*entry.date_time)
        header = local_time(local.local_date_time)
        times[central.isoformat()][category(name)] += 1
        if header != central:
            inconsistent[name] = {'central': central.isoformat(), 'local': header.isoformat()}
        if entry.extra or local.local_extra:
            with_extra += 1
        if entry.extra:
            central_ids.update(extra_ids(entry.extra))
        if local.local_extra:
            local_ids.update(extra_ids(local.local_extra))
    return {'sha256': archive.summary['sha256'], 'central_times': times,
            'header_disagreements': inconsistent, 'central_extra_ids': central_ids,
            'local_extra_ids': local_ids, 'with_extra': with_extra}


def source_mtimes(archive, module):
    """로컬 파일 mtime을 +09:00, 2초 내림으로 표시했을 때의 대조다. 센터 시간대 추정이 아니다."""
    counts = defaultdict(Counter)
    for name, entry in archive.entries.items():
        group = category(name)
        if group == 'pom.xml':
            path = module / 'pom.xml'
        elif group == 'pom.properties':
            path = module / 'target/maven-archiver/pom.properties'
        elif group in ('classes', 'resources'):
            path = module / 'target/classes' / name
        else:
            continue
        if not path.is_file() or path.resolve() != path:
            counts[group]['unavailable'] += 1
            continue
        seconds = path.stat().st_mtime_ns // 1_000_000_000
        wall = datetime.fromtimestamp(seconds - seconds % 2, KST).replace(tzinfo=None)
        counts[group]['matched' if wall == datetime(*entry.date_time) else 'different'] += 1
    return counts


def compare(official, rebuilt, *, module=None):
    if official.samefile(rebuilt):
        raise ValueError('센터와 재빌드 JAR이 같은 파일')
    left, right = jar_compare.inventory(official), jar_compare.inventory(rebuilt)
    common = left.entries.keys() & right.entries.keys()
    counts = dict(common=len(common), official_only=len(left.entries) - len(common),
                  rebuilt_only=len(right.entries) - len(common), date_time=0, local_date_time=0,
                  extra=0, local_extra=0)
    for name in common:
        a, b = left.entries[name], right.entries[name]
        x, y = left.local[name], right.local[name]
        counts['date_time'] += a.date_time != b.date_time
        counts['local_date_time'] += x.local_date_time != y.local_date_time
        counts['extra'] += a.extra != b.extra
        counts['local_extra'] += x.local_extra != y.local_extra
    result = {'counts': counts}
    if module is not None:
        result['rebuilt_mtimes'] = source_mtimes(right, module.resolve())
    for side, archive in (('official', left), ('rebuilt', right)):
        data = result[side] = profile(archive, common)
        counts[side + '_header_disagreements'] = len(data['header_disagreements'])
        counts[side + '_with_extra'] = data['with_extra']
        times = data['central_times']
        counts[side + '_multiple_times'] = int(len(times) > 1)
        # JAR마다 다른 고정값을 허용해도 중앙 DOS 시각이 일치할 수 있는 공통 항목 수의 상한.
        counts[side + '_best_fixed_matches'] = max((c.total() for c in times.values()), default=0)
    return result


def line_report(directory, repository, digest, pins):
    project = phase2.checked_xml(directory / 'pom.xml', digest)
    modules = {}
    totals = Counter()
    mtimes = defaultdict(Counter)
    for declaration in project.findall('modules/module', phase2.NS):
        module = directory / declaration.text.strip()
        pom = module / 'pom.xml'
        if pom.resolve() != pom or not pom.is_relative_to(directory):
            raise ValueError('모듈 POM 경로 오류')
        gav, packaging = rebuild_report.coordinates(ET.parse(pom).getroot())
        if packaging != 'jar' or gav not in pins:
            continue
        pin = pins[gav]
        key = ':'.join(gav)
        target = module / 'target' / pin.relative.name
        if key in modules or target.parent.is_symlink():
            raise ValueError(f'{key}: 중복 좌표 또는 target 심볼릭 링크')
        official = repository / pin.relative
        if official.resolve() != official or official.stat().st_size != pin.size:
            raise ValueError(f'{key}: 센터 경로 또는 크기 오류')
        pair = compare(official, target, module=module)
        if pair['official']['sha256'] != pin.sha256:
            raise ValueError(f'{key}: 센터 SHA-256 불일치')
        modules[key] = pair
        totals.update(pair['counts'])
        for kind, counts in pair['rebuilt_mtimes'].items():
            mtimes[kind].update(counts)
    if not modules or len(modules) != len(pins):
        raise ValueError('실행환경 원장에 있는 기본 JAR 대조 누락')
    return {'pairs': len(modules), 'counts': totals, 'rebuilt_mtimes': mtimes, 'modules': modules}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line43', required=True, type=Path, help='4.3.2 validation 제외 대조군')
    parser.add_argument('--line51', required=True, type=Path, help='5.1.0-Beta-2 재빌드 루트')
    parser.add_argument('--repository', required=True, type=Path, help='센터 파일 캐시 루트')
    parser.add_argument('--output', required=True, type=Path, help='입력 밖의 별도 JSON 파일')
    args = parser.parse_args(argv)
    try:
        roots = (args.line43, args.line51, args.repository, phase2.ROOT / 'artifacts')
        output = args.output.resolve()
        if (args.output.suffix != '.json' or args.output.is_symlink()
                or any(output.is_relative_to(p.resolve()) for p in roots)):
            parser.error('입력 밖의 별도 JSON 파일을 지정하세요.')
        releases = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
        pins = cache.runtime_pins(phase2.ROOT)
        lines = {}
        for label, tree in (('4.3.2', args.line43), ('5.1.0-Beta-2', args.line51)):
            tag = phase2.CURRENT[label]
            # 0.9 validation과 4.3.1 관측값은 이 대조군에 속하지 않는다.
            selected = {p.gav: p for p in pins if p.suffix == '.jar' and p.gav[2] == label.partition('-')[0]}
            lines[tag] = line_report(tree.resolve(), args.repository.resolve(), releases[tag], selected)
        rebuild_report.save(output, lines)
    except (OSError, ValueError, ET.ParseError, csv.Error, BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        parser.exit(2, f'JAR 시각 대조 실패: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
