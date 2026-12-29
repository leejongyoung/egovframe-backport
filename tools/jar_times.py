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


def source_mtimes(archive, module, zone=KST):
    """로컬 파일 mtime을 지정 시간대, 2초 내림으로 표시한다. 센터 시간대 추정이 아니다."""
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
        wall = datetime.fromtimestamp(seconds - seconds % 2, zone).replace(tzinfo=None)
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


def offsets(left, right):
    """동일 경로의 오른쪽 − 왼쪽 표시값. 시간대나 실제 경과 시간으로 해석하지 않는다."""
    if not left or left.keys() != right.keys():
        raise ValueError('시각 대조 대상 경로 불일치 또는 빈 JAR')
    return Counter(int((right[name] - stamp).total_seconds()) for name, stamp in left.items())


def clocks(archives):
    """모든 경로를 시각 조합별로 보존한다. 헤더가 다르면 하나의 시계로 합치지 않는다."""
    profiles, stamps = {}, {}
    for label, jar in archives.items():
        data = profile(jar, jar.entries)
        if data['header_disagreements']:
            raise ValueError(f'{label}: 중앙·로컬 시각 불일치')
        times = stamps[label] = {name: datetime(*entry.date_time) for name, entry in jar.entries.items()}
        values = times.values()
        data['spread_seconds'] = int((max(values) - min(values)).total_seconds())
        profiles[label] = data
    shifts = {f'{a}_to_{b}': offsets(stamps[a], stamps[b])
              for a, b in (('mac', 'linux'), ('mac', 'center'), ('linux', 'center'))}
    groups = defaultdict(list)
    for name in sorted(stamps['center']):
        groups[tuple(times[name] for times in stamps.values())].append(name)
    return {'profiles': profiles, 'offset_seconds': shifts,
            'entries': [{'times': dict(zip(stamps, (t.isoformat() for t in key))), 'paths': names}
                        for key, names in groups.items()]}


def zone_control(root, center):
    """기존 미고정 재포장 두 벌. 포장 중 새로 생긴 META-INF와 나머지 입력을 구별한다."""
    stamps, records = {}, {}
    for label, zone in (('utc', timezone.utc), ('seoul', KST)):
        module = root / f'default-{label}' / 'Foundation/org.egovframe.rte.fdl.logging'
        path = module / 'target/egovframe-rte-fdl-logging-5.1.0.jar'
        jar = jar_compare.inventory(path)
        if path.resolve() != path or jar.files != center.files or jar.entries.keys() != center.entries.keys():
            raise ValueError(f'{label}: 시간대 대조군 내용·경로 불일치')
        data = records[label] = profile(jar, jar.entries)
        data['mtimes'] = source_mtimes(jar, module, zone)
        if data['header_disagreements'] or any(c.keys() != {'matched'} for c in data['mtimes'].values()):
            raise ValueError(f'{label}: 시간대 대조군 헤더·작업 트리 시각 불일치')
        stamps[label] = {name: datetime(*entry.date_time) for name, entry in jar.entries.items()}
    for group, generated in (('packaging', True), ('inputs', False)):
        names = [name for name in stamps['utc']
                 if (name.startswith('META-INF/') and category(name) != 'pom.xml') == generated]
        records[group] = {'paths': sorted(names), 'offset_seconds': offsets(
            {n: stamps['utc'][n] for n in names}, {n: stamps['seoul'][n] for n in names})}
    return records


def beta_clocks(mac, linux, zones, repository):
    from . import jar_metadata, repro_profile

    pins = {':'.join(p.gav): p for p in cache.runtime_pins(phase2.ROOT)
            if p.suffix == '.jar' and p.gav[2] == '5.1.0'}
    mac_paths = {}
    original = repro_profile.profile('line51', mac, repository, pins, paths=mac_paths)
    linux_paths = jar_metadata.linux_pairs(linux, repository)
    receipt = jar_metadata.record(linux / 'report.json')
    if receipt['source']['archive_sha256'] != original['settings']['archive_sha256']:
        raise ValueError('macOS·Linux 소스 아카이브 불일치')
    epoch = receipt['source_date_epoch']
    if type(epoch) is not int:
        raise ValueError('Linux SOURCE_DATE_EPOCH 오류')
    fixed = {'mac': repro_profile.FIXED.replace(tzinfo=None),
             'linux': datetime.fromtimestamp(epoch - epoch % 2, timezone.utc).replace(tzinfo=None)}
    totals, spread, modules = defaultdict(Counter), defaultdict(Counter), {}
    control = None
    for gav, pin in pins.items():
        jars = {'center': jar_compare.inventory(repository / pin.relative)}
        if jars['center'].summary['sha256'] != pin.sha256:
            raise ValueError(f'{gav}: 센터 JAR 변경')
        for label, paths in (('mac', mac_paths[gav]), ('linux', linux_paths[gav])):
            pair = original['modules'][gav] if label == 'mac' else receipt['modules']['a_vs_b'][gav]
            keys = ('a', 'b') if label == 'mac' else ('official', 'rebuilt')
            jar = jars[label] = jar_compare.inventory(paths['a'])
            if (any(not pair[k] or pair[k]['sha256'] != jar.summary['sha256'] for k in keys)
                    or any(datetime(*e.date_time) != fixed[label] for e in jar.entries.values())):
                raise ValueError(f'{gav}: {label} 반복 해시 또는 고정 시각 불일치')
        result = modules[gav] = clocks(jars)
        for key, hist in result['offset_seconds'].items():
            totals[key].update(hist)
        for key, data in result['profiles'].items():
            spread[key][data['spread_seconds']] += 1
        if pin.gav[1] == 'egovframe-rte-fdl-logging':
            control = zone_control(zones, jars['center'])
    if control is None:
        raise ValueError('시간대 대조군 센터 원장 누락')
    return {'modules': modules, 'offset_seconds': totals, 'spread_seconds': spread,
            'fixed_utc': {'mac': original['settings']['outputTimestamp'], 'linux_epoch': epoch},
            'utc_to_seoul': control, 'center_timezone': None, 'center_posted_at': None, 'release': 'HOLD'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line43', type=Path, help='4.3.2 validation 제외 대조군')
    parser.add_argument('--line51', type=Path, help='5.1.0-Beta-2 재빌드 루트')
    parser.add_argument('--mac51', type=Path, help='Beta-2 macOS 전체 반복 빌드')
    parser.add_argument('--linux51', type=Path, help='Beta-2 Linux 독립 컴파일')
    parser.add_argument('--zones51', type=Path, help='fdl-logging 미고정 default-utc·default-seoul 상위 폴더')
    parser.add_argument('--repository', required=True, type=Path, help='센터 파일 캐시 루트')
    parser.add_argument('--output', required=True, type=Path, help='입력 밖의 별도 JSON 파일')
    args = parser.parse_args(argv)
    try:
        legacy = (args.line43, args.line51)
        beta = (args.mac51, args.linux51, args.zones51)
        if not ((all(legacy) and not any(beta)) or (all(beta) and not any(legacy))):
            parser.error('--line43·--line51 또는 --mac51·--linux51·--zones51 묶음을 지정하세요.')
        roots = (*(beta if args.mac51 else legacy), args.repository, phase2.ROOT / 'artifacts')
        output = args.output.resolve()
        if (args.output.suffix != '.json' or args.output.is_symlink()
                or any(output.is_relative_to(p.resolve()) for p in roots)):
            parser.error('입력 밖의 별도 JSON 파일을 지정하세요.')
        if args.mac51:
            result = beta_clocks(*(p.resolve() for p in beta), args.repository.resolve())
            rebuild_report.save(output, result)
            return 0
        releases = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
        pins = cache.runtime_pins(phase2.ROOT)
        lines = {}
        for label, tree in (('4.3.2', args.line43), ('5.1.0-Beta-2', args.line51)):
            tag = phase2.CURRENT[label]
            # 0.9 validation과 4.3.1 관측값은 이 대조군에 속하지 않는다.
            selected = {p.gav: p for p in pins if p.suffix == '.jar' and p.gav[2] == label.partition('-')[0]}
            lines[tag] = line_report(tree.resolve(), args.repository.resolve(), releases[tag], selected)
        rebuild_report.save(output, lines)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, ET.ParseError, csv.Error,
            BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        parser.exit(2, f'JAR 시각 대조 실패: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
