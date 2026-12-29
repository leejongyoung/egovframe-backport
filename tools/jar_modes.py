"""재빌드 대조군의 ZIP 외부 속성·항목 순서와 파일 내용 차이를 분리한다."""

import argparse
import csv
import hashlib
import json
import stat
import zlib
from collections import Counter
from mmap import ACCESS_READ, mmap
from pathlib import Path
from struct import error as StructError
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import artifact_pairs, cache, jar_compare, jar_delta, jar_metadata, jar_repro, phase2, rebuild_report, repro_profile


VARIANTS = ('raw', 'order_only', 'mode_only', 'order_and_mode')


def location(data, jar, offset):
    """두 JAR의 같은 위치가 서로 다른 항목일 수 있다. 디렉터리 순서와 로컬 순서도 독립이다."""
    if offset == len(data):
        return {'region': 'eof'}
    with ZipFile(data) as archive:
        central = archive.start_dir
    if offset < central:
        start, name = max(((e.header_offset, n) for n, e in jar.entries.items() if e.header_offset <= offset),
                          default=(None, None))
        if name is not None:
            _, _, n, extra = jar_compare.LOCAL_HEADER.unpack_from(data, start)
            payload = start + jar_compare.LOCAL_HEADER.size + n + extra
            if offset < payload:
                return {'region': 'local_header', 'entry': name}
            if offset < payload + jar.entries[name].compress_size:
                return {'region': 'compressed_data', 'entry': name}
    else:
        for name in jar.entries:
            central += jar_delta.CENTRAL.size + sum(jar_delta.CENTRAL.unpack_from(data, central))
            if offset < central:
                return {'region': 'central_header', 'entry': name}
    return {'region': 'other'}


def byte_delta(left_path, right_path, left, right, changed):
    """원시 위치 차이와 비압축 파일 차이를 따로 기록한다. 긴 쪽 꼬리도 한 번만 센다."""
    if left.summary['sha256'] == right.summary['sha256']:
        return {'different_positions': 0, 'first_difference': None, 'payload_example': None}
    example = None
    if changed:
        kind = next(iter(changed))
        a, b = left.files[kind], right.files[kind]
        name = next((n for n in a if a[n] != b.get(n)), None)
        if name is None:
            name = next(n for n in b if n not in a)
        change = 'right_only' if name not in a else 'left_only' if name not in b else 'changed'
        example = {'kind': kind, 'entry': name, 'change': change}
    with left_path.open('rb') as f, right_path.open('rb') as g, \
            mmap(f.fileno(), 0, access=ACCESS_READ) as x, mmap(g.fileno(), 0, access=ACCESS_READ) as y:
        for data, jar in ((x, left), (y, right)):
            if hashlib.sha256(data).hexdigest() != jar.summary['sha256']:
                raise ValueError('위치 대조 전 JAR 변경')
        common = min(len(x), len(y))
        with memoryview(x) as u, memoryview(y) as v:
            pairs = zip(u, v)
            first = next((i for i, (p, q) in enumerate(pairs) if p != q), common)
            different = abs(len(x) - len(y)) + (first < common) + sum(p != q for p, q in pairs)
        return {'different_positions': different,
                'first_difference': {'offset': first, 'left': location(x, left, first),
                                     'right': location(y, right, first)},
                'payload_example': example}


def classification(identical, changed):
    return 'identical' if identical else 'content' if changed else 'archive_only'


def compare_variants(left_path, right_path, left, right, a, b):
    pair = artifact_pairs.compare(left, right)
    pair['equal'] = {v: a[v] == b[v] for v in VARIANTS}
    changed = pair['changed_payloads']
    pair['classification'] = classification(pair['identical'], changed)
    pair['bytes_delta'] = byte_delta(left_path, right_path, left, right, changed)
    return pair


def partition(pairs):
    groups = {k: {'pairs': 0, 'different_positions': 0} for k in ('identical', 'archive_only', 'content')}
    for pair in pairs:
        if pair is not None:
            group = groups[pair['classification']]
            group['pairs'] += 1
            group['different_positions'] += pair['bytes_delta']['different_positions']
    return groups


def counterfactuals(path, jar):
    """같은 원본에서 독립적으로 출발한다. 시각·압축 데이터·주석은 그대로 해시한다."""
    records, _ = jar_repro.layout(path, jar)
    if any(entry.create_system != 3 for entry in jar.entries.values()):
        raise ValueError('Unix 권한이 확인되지 않은 JAR')
    prefix = repro_profile.ORDER_PREFIX
    order = [name for name in prefix if name in records]
    order.extend(sorted(records.keys() - prefix))
    with path.open('rb') as stream, mmap(stream.fileno(), 0, access=ACCESS_READ) as data, memoryview(data) as raw:
        original = hashlib.sha256(raw).hexdigest()
        if original != jar.summary['sha256']:
            raise ValueError('비교 전 JAR 변경')
        end = len(raw) - jar_repro.END.size - len(jar.comment)
        central = jar_repro.END.unpack_from(raw, end)[6]
        # 로컬 레코드는 데이터 기술자까지 통째로 옮긴다.
        stops = {}
        stop = central
        for name in reversed(records):
            stops[name] = stop
            stop = jar.entries[name].header_offset
        ordered = hashlib.sha256()
        offsets = {}
        offset = 0
        for name in order:
            start = jar.entries[name].header_offset
            offsets[name] = offset.to_bytes(4, 'little')
            ordered.update(raw[start:stops[name]])
            offset += stops[name] - start
        both = ordered.copy()
        modes = hashlib.sha256(raw[:central])
        spans = {}
        pos = central
        for name, entry in jar.entries.items():
            stop = pos + jar_delta.CENTRAL.size + sum(jar_delta.CENTRAL.unpack_from(raw, pos))
            mode = repro_profile.DIR_MODE if entry.is_dir() else repro_profile.FILE_MODE
            upper = ((entry.external_attr >> 16 & ~0o7777) | mode).to_bytes(2, 'little')
            spans[name] = pos, stop, upper
            modes.update(raw[pos:pos + 40])
            modes.update(upper)
            modes.update(raw[pos + 42:stop])
            pos = stop
        for name in order:
            start, stop, upper = spans[name]
            ordered.update(raw[start:start + 42])
            both.update(raw[start:start + 40])
            both.update(upper)
            for digest in (ordered, both):
                digest.update(offsets[name])
                digest.update(raw[start + 46:stop])
        for digest in (ordered, modes, both):
            digest.update(raw[end:])
    return {'raw': original, 'order_only': ordered.hexdigest(), 'mode_only': modes.hexdigest(),
            'order_and_mode': both.hexdigest()}


def independent_report(line, mac_work, linux_work, repository, pins):
    mac_paths = {}
    mac = repro_profile.profile(line, mac_work, repository, pins, paths=mac_paths)
    record = jar_metadata.record(mac_work / 'result.json')
    linux_paths, rows, linux = artifact_pairs.linux_full(line, linux_work, mac['settings'], record['jars'])
    pairs = [('mac_a', 'mac_b'), ('linux_a', 'linux_b')]
    for arm in artifact_pairs.ARMS:
        pairs.extend([('center', f'mac_{arm}'), ('center', f'linux_{arm}'), (f'mac_{arm}', f'linux_{arm}')])
    modules = {}
    seen = set()
    totals = {f'{x}_vs_{y}': dict.fromkeys(('compared', *VARIANTS), 0) for x, y in pairs}
    for original, saved in zip(record['jars'], rows, strict=True):
        gav = original['gav']
        files = {'center': (mac_paths[gav]['center'], None)}
        for arm, side in artifact_pairs.SIDES.items():
            files[f'mac_{arm}'] = mac_paths[gav][arm], original[side]
            files[f'linux_{arm}'] = linux_paths[gav][arm], saved[side]
        known, hashes, jars, outputs = {}, {}, {}, {}
        for key, (path, expected) in files.items():
            jar = jars[key] = artifact_pairs.observe(path, expected, seen, known)
            if jar is None:
                outputs[key] = None
                continue
            digest = jar.summary['sha256']
            if key == 'center' and digest != pins[gav].sha256:
                raise ValueError(f'{gav}: 센터 원장 불일치')
            if digest not in hashes:
                hashes[digest] = counterfactuals(path, jar)
            outputs[key] = hashes[digest]
        comparisons, deltas = {}, {}
        for x, y in pairs:
            key = f'{x}_vs_{y}'
            a, b = outputs[x], outputs[y]
            if a is None or b is None:
                comparisons[key] = None
                continue
            raw = a['raw'], b['raw']
            if raw not in deltas:
                deltas[raw] = compare_variants(files[x][0], files[y][0], jars[x], jars[y], a, b)
            comparisons[key] = deltas[raw]
            totals[key]['compared'] += 1
            for variant, match in comparisons[key]['equal'].items():
                totals[key][variant] += match
        modules[gav] = {'sha256': outputs, 'comparisons': comparisons}
    for key, total in totals.items():
        total['missing'] = len(pins) - total['compared']
        total['partition'] = partition(module['comparisons'][key] for module in modules.values())
    return {'tag': record['source']['tag'], 'mac': mac['builds'], 'linux': linux, 'modules': modules,
            'summary': {'expected': len(pins), 'comparisons': totals}}


def attributes(entry):
    raw = entry.external_attr
    result = {'create_system': entry.create_system, 'external_attr': f'{raw:08x}',
              'low_word': f'{raw & 0xffff:04x}'}
    if entry.create_system == 3:
        mode = raw >> 16
        result.update(file_type=f'{stat.S_IFMT(mode):06o}', permissions=f'{stat.S_IMODE(mode):04o}')
    return result


def section(entry):
    if entry.is_dir():
        return 'directories'
    name = entry.filename
    group = jar_compare.kind(name)
    return name.rsplit('/', 1)[-1] if group == 'metadata' else group


def classify(left, right):
    layout = jar_compare.zip_changes(left, right)
    counts = layout['changed_counts']
    del counts['date_time'], counts['local_date_time']
    counts.update(create_version=0, extract_version=0)
    content = {}
    for group in jar_compare.KINDS:
        diff = jar_compare.differences(left.files[group], right.files[group])
        if any(diff.values()):
            content[group] = diff
    same_paths = left.entries.keys() == right.entries.keys()
    identical = left.summary['sha256'] == right.summary['sha256']
    groups = {}
    for name, a in left.entries.items():
        b = right.entries.get(name)
        if b is None:
            continue
        key = section(a), a.create_system, a.external_attr, b.create_system, b.external_attr
        if key not in groups:
            groups[key] = {'section': key[0], 'official': attributes(a), 'rebuilt': attributes(b), 'paths': []}
        groups[key]['paths'].append(name)
        for field in ('create_version', 'extract_version'):
            counts[field] += getattr(a, field) != getattr(b, field)
    return {
        'official': left.summary, 'rebuilt': right.summary,
        'classification': classification(identical, content),
        'content': content, 'same_paths': same_paths,
        'official_only': {n: attributes(left.entries[n]) for n in sorted(left.entries.keys() - right.entries.keys())},
        'rebuilt_only': {n: attributes(right.entries[n]) for n in sorted(right.entries.keys() - left.entries.keys())},
        'common_entries': layout['common_entries'], 'attributes': list(groups.values()),
        'changed_counts': counts, 'archive_comment_changed': layout['comment_changed'],
        'recompressed': layout['recompressed'],
        **{f'{order}_order': {'common_equal': not layout[f'{order}_order_changed'],
                             'full_equal': same_paths and not layout[f'{order}_order_changed']}
           for order in ('central', 'local')},
    }


def summarize(pairs):
    counts = Counter()
    modes = Counter()
    for pair in pairs:
        counts.update(pair['changed_counts'])
        for group in pair['attributes']:
            a, b = group['official'], group['rebuilt']
            modes[group['section'], a.get('permissions'), b.get('permissions')] += len(group['paths'])
    return {
        'pairs': len(pairs), 'classification': Counter(p['classification'] for p in pairs),
        'common_entries': sum(p['common_entries'] for p in pairs), 'changed_counts': counts,
        'same_paths': sum(p['same_paths'] for p in pairs),
        'archive_comment_changed': sum(p['archive_comment_changed'] for p in pairs),
        **{order: {scope: sum(p[order][scope] for p in pairs) for scope in ('common_equal', 'full_equal')}
           for order in ('central_order', 'local_order')},
        'permissions': [{'section': section, 'official': a, 'rebuilt': b, 'count': count}
                        for (section, a, b), count in modes.items()],
    }


def report(matched, repository, line43, line51):
    roots = {phase2.CURRENT['4.3.2']: ('4.3.2', line43), phase2.CURRENT['5.1.0-Beta-2']: ('5.1.0', line51)}
    pins = {':'.join(p.gav): p for p in cache.runtime_pins(phase2.ROOT)
            if p.suffix == '.jar' and p.gav[2] in ('4.3.2', '5.1.0')}
    result = {}
    for line in matched['lines']:
        tag = line['tag']
        version, root = roots.pop(tag)
        root = root.resolve(strict=True)
        pairs = []
        for row in line['modules']:
            if row['binary'] is None:
                continue
            gav = row['gav']
            pin = pins.pop(gav)
            if pin.gav[2] != version or row['official']['status'] != 'verified':
                raise ValueError('대조군 좌표 또는 확인 상태 오류')
            official = repository / pin.relative
            rebuilt = root / row['path'] / 'target' / pin.relative.name
            if (not rebuilt.is_relative_to(root) or rebuilt.resolve() != rebuilt
                    or official.samefile(rebuilt)):
                raise ValueError('재빌드 경로 오류')
            a, b = jar_compare.inventory(official), jar_compare.inventory(rebuilt)
            if (a.summary['sha256'] != pin.sha256 or a.summary['bytes'] != pin.size
                    or any(inv.summary[k] != row[side][k] for k in ('sha256', 'bytes')
                           for inv, side in ((a, 'official'), (b, 'target')))):
                raise ValueError('원장 또는 재빌드 기록과 다른 JAR')
            pair = classify(a, b)
            pair['bytes_delta'] = byte_delta(official, rebuilt, a, b, pair['content'])
            pairs.append({'gav': gav, **pair})
        result[tag] = {'summary': {**summarize(pairs), 'partition': partition(pairs)}, 'pairs': pairs}
    if roots or pins:
        raise ValueError('대조군 누락')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repository', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    legacy = ('matched', 'line43', 'line51')
    trials = ('mac43', 'linux43', 'mac51', 'linux51')
    for name in (*legacy, *trials):
        parser.add_argument('--' + name, type=Path)
    args = parser.parse_args(argv)
    selected = {name for name in (*legacy, *trials) if getattr(args, name)}
    if selected not in (set(legacy), set(trials)):
        parser.error('--matched --line43 --line51 또는 --mac43 --linux43 --mac51 --linux51을 지정하세요.')
    try:
        if args.mac43:
            roots = {name: getattr(args, name).resolve(strict=True) for name in (*trials, 'repository')}
            output = args.output.resolve()
            if (args.output.is_symlink() or output.suffix != '.json' or output.exists()
                    or not output.is_relative_to(phase2.ROOT / 'build')
                    or any(output.is_relative_to(root) for root in roots.values())):
                parser.error('입력과 분리된 build/ 아래 새 JSON 파일이 필요합니다.')
            pins = cache.runtime_pins(phase2.ROOT)
            result = {}
            for n, versions in (('43', ('4.3.2', '0.9')), ('51', ('5.1.0',))):
                group = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] in versions}
                result['line' + n] = independent_report('line' + n, roots['mac' + n], roots['linux' + n],
                                                        roots['repository'], group)
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open('x', encoding='utf-8') as stream:
                json.dump(result, stream, indent=2, sort_keys=True)
                stream.write('\n')
            return 0
        if (args.output.suffix != '.json' or args.output.is_symlink()
                or args.output.exists() and args.output.samefile(args.matched)):
            parser.error('입력 기록과 다른 별도 JSON 파일을 지정하세요.')
        matched = json.loads(args.matched.read_text(encoding='utf-8'))
        result = report(matched, args.repository, args.line43, args.line51)
        rebuild_report.save(args.output, result)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, RuntimeError, EOFError, zlib.error,
            csv.Error, ET.ParseError, StructError) as exc:
        parser.exit(2, f'ZIP 속성 대조 실패({type(exc).__name__}): 원장·대조군 기록과 입력 경로를 확인하세요.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
