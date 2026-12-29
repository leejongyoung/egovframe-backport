"""두 원본 반복 빌드의 설정·도구·JAR을 재대조한다. 센터 일치는 별도 집계한다."""

import argparse
import csv
import hashlib
import json
import re
import zlib
from datetime import datetime
from mmap import ACCESS_READ, mmap
from pathlib import Path
from struct import error as StructError
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import cache, jar_compare, jar_delta, jar_repro, phase2, repeat_build


# macOS arm64 원본 전체 빌드용. 시험·파생 빌드나 Linux 재포장 기록과 섞지 않는다.
JDK = {'line43': ('1.8.0_514', 'Azul Systems, Inc.'), 'line51': ('17.0.21.1', 'Eclipse Adoptium')}
COMPILER = {'line43': '3.14.0', 'line51': '3.16.0'}
VALIDATION = 'org.egovframe.rte:spring-modules-validation:0.9'
MAVEN = '3.9.16'
JAR_PLUGIN = '3.5.0'
FIXED = datetime.fromisoformat(repeat_build.TIMESTAMP)
CENTRAL_TIME = FIXED.timetuple()[:6]
FILE_MODE, DIR_MODE = 0o644, 0o755
ORDER_PREFIX = ('META-INF/', 'META-INF/MANIFEST.MF')
# APPNOTE §4.3.7: 로컬 헤더의 DOS 시각(하위 16비트)과 날짜.
LOCAL_TIME = ((FIXED.year - 1980) << 25 | FIXED.month << 21 | FIXED.day << 16 |
              FIXED.hour << 11 | FIXED.minute << 5 | FIXED.second // 2)
DOS_TIME = LOCAL_TIME.to_bytes(4, 'little')
NORMALIZATION = {'timestamp': repeat_build.TIMESTAMP, 'unix_file': f'{FILE_MODE:04o}',
                 'unix_directory': f'{DIR_MODE:04o}', 'prefix': ORDER_PREFIX, 'remaining_order': 'by-name',
                 'compression': 'preserved'}
PAIRS = (('a', 'b'), ('center', 'a'), ('center', 'b'))


def settings(line, work, receipt):
    releases = phase2.ROOT / 'artifacts/releases.csv'
    tag = repeat_build.TAGS[line]
    digest = phase2.releases(releases)[tag]
    commit = next(r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256')) if r['tag'] == tag)
    expected = {'schema_version': 1, 'comparison': 'independent-builds', 'line': line, 'module': None,
                'settings_sha256': repeat_build.sha256(repeat_build.SETTINGS), 'timezone': 'UTC',
                'outputTimestamp': repeat_build.TIMESTAMP, 'umask': '022', 'tests': 'skipped'}
    source = {'tag': tag, 'commit': commit, 'root_pom_sha256': digest,
              'archive_sha256': repeat_build.sha256(work / 'source.tar')}
    for actual, required in ((receipt, expected), (receipt['source'], source)):
        for key, value in required.items():
            if actual[key] != value:
                raise ValueError(f'{tag}: 반복 빌드 조건 불일치: {key}')
    seed = receipt['seed']['sha256']
    if not re.fullmatch(r'[0-9a-f]{64}', seed):
        raise ValueError(f'{tag}: 초기 캐시 지문 오류')
    return {**expected, **source, 'seed_sha256': seed}


def toolchain(line, log, build, rows):
    """로그의 자유 형식 값·경로는 보고서에 넣지 않는다."""
    java, vendor = JDK[line]
    if (build['exit'] not in (0, 1) or build['maven'] != MAVEN or build['java'] != java):
        raise ValueError(f'{line}: Maven·JDK 또는 종료 코드 불일치')
    outcome = 'SUCCESS' if build['exit'] == 0 else 'FAILURE'
    markers = {'Apache Maven ': rf'{re.escape(MAVEN)} \([0-9a-f]{{40}}\)',
               'Java version: ': rf'{re.escape(java)}, vendor: {re.escape(vendor)}, runtime: .+',
               'Default locale: ': 'ko_KR, platform encoding: UTF-8',
               'OS name: ': r'"mac os x", version: "[0-9.]+", arch: "aarch64", family: "mac"',
               '[INFO] BUILD ': outcome}
    for prefix, pattern in markers.items():
        values = re.findall('^' + re.escape(prefix) + '(.*)$', log, re.M)
        if len(values) != 1 or not re.fullmatch(pattern, values[0]):
            raise ValueError(f'{line}: 로그 불일치: {prefix}')
    compiler, jar = [], []
    for row in rows:
        name = row.gav.split(':')[1]
        compiler.append((name, '3.15.0' if row.gav == VALIDATION else COMPILER[line]))
        if row.target:
            jar.append((name, JAR_PLUGIN))
    for plugin, goal, expected in (('compiler', 'compile', compiler), ('jar', 'jar', jar)):
        pattern = rf'^\[INFO\] --- {plugin}:([^:\s]+):{goal} \(default-{goal}\) @ (\S+) ---$'
        if sorted((name, version) for version, name in re.findall(pattern, log, re.M)) != sorted(expected):
            raise ValueError(f'{line}: {goal} 플러그인 실행 모듈 또는 버전 불일치')
    return {'java': java, 'vendor': vendor, 'maven': MAVEN, 'compiler_plugins': sorted({v for _, v in compiler}),
            'jar_plugin': JAR_PLUGIN, 'locale': 'ko_KR', 'encoding': 'UTF-8', 'os': 'macOS arm64', 'exit': build['exit']}


def permissions(entry):
    # APPNOTE §4.3.12: 외부 속성 해석은 생성 호스트에 종속된다.
    return (entry.external_attr >> 16) & 0o7777 if entry.create_system == 3 else None


def normalized_sha256(path, jar):
    """세 속성과 이동한 로컬 헤더의 위치만 교체한 ZIP 바이트를 파일 생성 없이 해시한다."""
    # 단일 디스크·연속 레코드·데이터 기술자 검증. 서명 관련 항목이 있으면 중단한다.
    records, _ = jar_repro.layout(path, jar)
    if any(entry.create_system != 3 for entry in jar.entries.values()):
        raise ValueError('UNIX 권한을 알 수 없는 JAR은 표준화할 수 없습니다.')
    order = [name for name in ORDER_PREFIX if name in records]
    order.extend(sorted(records.keys() - ORDER_PREFIX))
    digest = hashlib.sha256()
    with path.open('rb') as stream, mmap(stream.fileno(), 0, access=ACCESS_READ) as data, memoryview(data) as raw:
        if hashlib.sha256(raw).hexdigest() != jar.summary['sha256']:
            raise ValueError('표준화 전 JAR 변경')
        end = len(raw) - jar_repro.END.size - len(jar.comment)
        central = jar_repro.END.unpack_from(raw, end)[6]
        # layout의 삽입 순서는 로컬 위치순이며 중앙 나열과 다를 수 있다.
        stops = {}
        stop = central
        for name in reversed(records):
            stops[name] = stop
            stop = jar.entries[name].header_offset
        offsets = {}
        offset = 0
        for name in order:
            start = jar.entries[name].header_offset
            offsets[name] = offset
            digest.update(raw[start:start + 10])
            digest.update(DOS_TIME)
            digest.update(raw[start + 14:stops[name]])
            offset += stops[name] - start
        spans = {}
        pos = central
        for name in jar.entries:
            stop = pos + jar_delta.CENTRAL.size + sum(jar_delta.CENTRAL.unpack_from(raw, pos))
            spans[name] = pos, stop
            pos = stop
        for name in order:
            start, stop = spans[name]
            entry = jar.entries[name]
            mode = DIR_MODE if entry.is_dir() else FILE_MODE
            unix = ((entry.external_attr >> 16) & ~0o7777) | mode
            digest.update(raw[start:start + 12])
            digest.update(DOS_TIME)
            digest.update(raw[start + 16:start + 40])
            digest.update(unix.to_bytes(2, 'little'))
            digest.update(offsets[name].to_bytes(4, 'little'))
            digest.update(raw[start + 46:stop])
        # 재압축하거나 항목을 추가·삭제하지 않으므로 중앙 디렉터리 위치와 길이는 불변이다.
        digest.update(raw[end:])
    return digest.hexdigest()


def normalized_pair(paths, jars):
    raw = {key: jar.summary['sha256'] if jar else None for key, jar in jars.items()}
    normalized = {key: normalized_sha256(paths[key], jar) if jar else None for key, jar in jars.items()}
    result = {'raw_sha256': raw, 'normalized_sha256': normalized}
    for left, right in PAIRS:
        result[f'{left}_{right}'] = (
            None if not jars[left] or not jars[right] else
            {'raw_identical': raw[left] == raw[right], 'normalized_identical': normalized[left] == normalized[right]})
    return result


def normalized_summary(modules):
    result = {}
    for left, right in PAIRS:
        key = f'{left}_{right}'
        rows = [pair['normalized'][key] for pair in modules.values() if pair['normalized'][key] is not None]
        result[key] = {'compared': len(rows), 'raw_identical': sum(row['raw_identical'] for row in rows),
                       'normalized_identical': sum(row['normalized_identical'] for row in rows)}
    return result


def zip_delta(left, right):
    """공통 경로의 상대 순서와 속성만 대조한다. 경로 증감은 별도 집계한다."""
    if left is None or right is None:
        return None
    changes = jar_compare.zip_changes(left, right)
    counts = changes['changed_counts']
    common = changes['common_entries']
    unknown = changed = 0
    for name, entry in left.entries.items():
        if name in right.entries:
            a, b = permissions(entry), permissions(right.entries[name])
            if a is None or b is None:
                unknown += 1
            elif a != b:
                changed += 1
    return {'common': common, 'left_only': len(left.entries) - common, 'right_only': len(right.entries) - common,
            'central_time_changed': counts['date_time'], 'local_time_changed': counts['local_date_time'],
            'permission_changed': changed, 'permission_unknown': unknown,
            'central_order_changed': changes['central_order_changed'], 'local_order_changed': changes['local_order_changed']}


def observation(line, gav, jar, pin):
    if jar is None:
        return None
    spec, release = (b'1.8', b'8') if line == 'line43' else (b'17', b'17')
    manifest_ok = (jar.main.get('created-by') == f'Maven JAR Plugin {JAR_PLUGIN}'.encode() and
                   jar.main.get('build-jdk-spec') == spec and
                   jar.main.get('java-version') == (None if gav == VALIDATION else release))
    central = sum(entry.date_time != CENTRAL_TIME for entry in jar.entries.values())
    local = sum(entry.local_date_time != LOCAL_TIME for entry in jar.local.values())
    unknown = mismatch = 0
    order_ok = True
    previous = -1
    for entry in jar.entries.values():
        mode = permissions(entry)
        if mode is None:
            unknown += 1
        elif mode != (DIR_MODE if entry.is_dir() else FILE_MODE):
            mismatch += 1
        if entry.header_offset <= previous:
            order_ok = False
        previous = entry.header_offset
    names = iter(jar.entries)
    order_ok = order_ok and all(next(names, None) == expected for expected in ORDER_PREFIX)
    return {'sha256': jar.summary['sha256'], 'entries': len(jar.entries), 'manifest_match': manifest_ok,
            'central_time_mismatch': central, 'local_time_mismatch': local,
            'permission_mismatch': mismatch, 'permission_unknown': unknown, 'order_match': order_ok,
            'zip_defaults_match': order_ok and not (central or local or mismatch or unknown),
            'center_match': (jar.summary['sha256'], jar.summary['bytes']) == (pin.sha256, pin.size)}


def summarize(builds, modules):
    pairs = modules.values()
    same = sum(pair['a'] is not None and pair['b'] is not None and pair['a']['sha256'] == pair['b']['sha256']
               for pair in pairs)
    summary = {'expected': len(pairs), 'identical': same}
    for key in ('a', 'b'):
        present = [pair[key] for pair in pairs if pair[key] is not None]
        summary[key] = {'generated': len(present), 'manifest_match': sum(r['manifest_match'] for r in present),
                        'center_match': sum(r['center_match'] for r in present),
                        **{k: sum(r[k] for r in present) for k in
                           ('entries', 'central_time_mismatch', 'local_time_mismatch', 'permission_mismatch',
                            'permission_unknown', 'order_match', 'zip_defaults_match')}}
    summary['local_pass'] = (bool(pairs) and same == len(pairs) and all(b['exit'] == 0 for b in builds) and
                             all(summary[k]['manifest_match'] == len(pairs) and
                                 not summary[k]['central_time_mismatch'] and not summary[k]['local_time_mismatch']
                                 for k in ('a', 'b')))
    summary['standard_pass'] = summary['local_pass'] and all(
        summary[k]['zip_defaults_match'] == len(pairs) for k in ('a', 'b'))
    return summary


def profile(line, work, repository, pins, *, paths=None, normalize=False):
    """원본 전체 빌드를 검사하고 요청한 경우 좌표별 검증된 파일 경로도 돌려준다."""
    receipt = json.loads((work / 'result.json').read_text(encoding='utf-8'))
    config = settings(line, work, receipt)
    config['zip_defaults'] = {'timestamp': repeat_build.TIMESTAMP, 'unix_file': f'{FILE_MODE:04o}',
                              'unix_directory': f'{DIR_MODE:04o}', 'prefix': ORDER_PREFIX,
                              'order': 'central-equals-local-and-repeat'}
    rows, builds = [], []
    for arm, build in zip(('a', 'b'), receipt['builds'], strict=True):
        source = work / arm / 'source'
        projects = repeat_build.projects(source, config['root_pom_sha256'])
        selected = repeat_build.selected(projects, None)
        if {row.gav for row in selected} != pins.keys():
            raise ValueError(f'{line}: 원장과 기본 JAR 대상 불일치')
        log = (work / arm / 'package.log').read_text(encoding='utf-8')
        builds.append(toolchain(line, log, build, selected))
        rows.append(selected)
    modules = {}
    seen = set()
    for left, right, saved in zip(*rows, receipt['jars'], strict=True):
        gav = left.gav
        pin = pins[gav]
        if not (gav == right.gav == saved['gav'] and left.pom_sha256 == right.pom_sha256 == saved['pom_sha256']):
            raise ValueError(f'{line}: 모듈 좌표 또는 POM 기록 불일치')
        cache.check(repository, pin, None)
        center = repository / pin.relative
        official = jar_compare.inventory(center)
        pair = {'center_sha256': pin.sha256}
        jars = {'center': official}
        files = {'center': center}
        for arm, key, row in (('a', 'left', left), ('b', 'right', right)):
            source = work / arm / 'source'
            files[arm] = source / row.path / row.target['path'] if row.target else None
            if row.target and center.samefile(files[arm]):
                raise ValueError(f'{gav}: 센터 파일 재사용')
            jar = repeat_build.observe(source, row, seen)
            if (jar.summary if jar else None) != saved[key]:
                raise ValueError(f'{gav}: {arm} JAR과 반복 기록 불일치')
            pair[arm] = observation(line, gav, jar, pin)
            jars[arm] = jar
        pair['zip_delta'] = {'a_b': zip_delta(jars['a'], jars['b']), 'center_a': zip_delta(official, jars['a'])}
        pair['zip_delta']['center_b'] = (pair['zip_delta']['center_a']
                                         if jars['a'] and jars['b'] and pair['a']['sha256'] == pair['b']['sha256']
                                         else zip_delta(official, jars['b']))
        if paths is not None:
            paths[gav] = files
        if normalize:
            pair['normalized'] = normalized_pair(files, jars)
        modules[gav] = pair
    summary = summarize(builds, modules)
    if normalize:
        config['normalization'] = NORMALIZATION
        summary['normalized'] = normalized_summary(modules)
    return {'settings': config, 'builds': builds, 'modules': modules, 'summary': summary}


def comparison_profile(comparison, pairs):
    """원본 전체 package가 아닌 대조군에서는 두 벌의 원시 바이트 반복 여부만 판정한다."""
    modules = {}
    for gav, paths in pairs.items():
        jars = {key: jar_compare.inventory(path) for key, path in paths.items()}
        modules[gav] = {'normalized': normalized_pair(paths, jars)}
    totals = normalized_summary(modules)
    same = totals['a_b']['raw_identical']
    return {'settings': {'comparison': comparison, 'normalization': NORMALIZATION},
            'modules': modules, 'summary': {'expected': len(modules), 'normalized': totals,
                                           'local_pass': bool(modules) and same == len(modules)}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ('line43', 'repository', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--overlay43', type=Path, help='Validation 보충 반복 빌드를 별도 대조')
    beta = parser.add_mutually_exclusive_group(required=True)
    beta.add_argument('--line51', type=Path, help='macOS 원본 전체 반복 빌드')
    beta.add_argument('--linux51', type=Path, help='Linux 원본 독립 컴파일·포장 두 벌')
    parser.add_argument('--strict', action='store_true', help='로컬 전체 반복 조건을 충족하지 못하면 종료 1')
    args = parser.parse_args(argv)
    try:
        output = args.output.resolve()
        roots = [path.resolve() for path in (args.line43, args.line51, args.linux51, args.repository,
                                              args.overlay43) if path]
        if (output.suffix != '.json' or args.output.is_symlink() or output.exists() or
                not output.is_relative_to(phase2.ROOT / 'build') or any(output.is_relative_to(p) for p in roots)):
            parser.error('입력과 분리된 build/ 아래 새 JSON 파일이 필요합니다.')
        from . import jar_metadata

        pins = cache.runtime_pins(phase2.ROOT)
        repository = args.repository.resolve()
        original = args.line43.resolve()
        paths = {} if args.overlay43 else None
        selected = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] in ('4.3.2', '0.9')}
        report = {'line43': profile('line43', original, repository, selected, paths=paths, normalize=True)}
        if args.overlay43:
            pairs = jar_metadata.overlay_pairs(args.overlay43.resolve(), original, paths)
            report['overlay43'] = comparison_profile('derived-validation-builds', pairs)
        if args.linux51:
            pairs = jar_metadata.linux_pairs(args.linux51.resolve(), repository)
            report['linux51'] = comparison_profile('linux-compile', pairs)
        else:
            selected = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] == '5.1.0'}
            report['line51'] = profile('line51', args.line51.resolve(), repository, selected, normalize=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write('\n')
    except (OSError, ValueError, csv.Error, KeyError, TypeError, ET.ParseError, BadZipFile, RuntimeError,
            EOFError, StructError, zlib.error) as exc:
        parser.exit(2, f'반복 빌드 근거 대조 실패: {exc}\n')
    for line, row in report.items():
        print(line, json.dumps(row['summary'], sort_keys=True))
    return int(args.strict and not all(row['summary']['local_pass'] for row in report.values()))


if __name__ == '__main__':
    raise SystemExit(main())
