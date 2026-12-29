"""센터와 재빌드 JAR의 전체 바이트 차이 중 ZIP 시각·권한으로 설명되는 부분을 센다."""

import argparse
import csv
import hashlib
import json
import zlib
from collections import Counter
from mmap import ACCESS_READ, mmap
from pathlib import Path
from struct import Struct
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, jar_compare, phase2, rebuild_report


# APPNOTE §4.3.12: 중앙 헤더 46바이트 중 파일명·추가 필드·주석 길이.
CENTRAL = Struct('<28xHHH12x')


def header_bytes(a, b):
    """항목별 헤더 위치가 대응할 때만 같은 오프셋의 바이트를 필드에 귀속한다."""
    if len(a) != len(b):
        return None
    with ZipFile(a) as left, ZipFile(b) as right:
        pos = left.start_dir
        if pos != right.start_dir or len(left.infolist()) != len(right.infolist()):
            return None
        counts = dict(local_dos=0, central_dos=0, unix_rwx=0)
        for x, y in zip(left.infolist(), right.infolist()):
            sizes = CENTRAL.unpack_from(a, pos)
            if (x.filename != y.filename or x.header_offset != y.header_offset
                    or sizes != CENTRAL.unpack_from(b, pos)):
                return None
            for field, start in (('local_dos', x.header_offset + 10), ('central_dos', pos + 12)):
                counts[field] += sum(a[i] != b[i] for i in range(start, start + 4))
            if x.create_system == y.create_system == 3:
                # 외부 속성 상위 16비트 중 하위 9비트만 rwx다. 유형 등과 섞인 바이트는 잔차다.
                counts['unix_rwx'] += (a[pos + 40] != b[pos + 40]) + ((a[pos + 41] ^ b[pos + 41]) == 1)
            pos += CENTRAL.size + sum(sizes)
    return counts


def byte_delta(official, rebuilt, pair):
    """두 원본을 읽기만 한다. 길이가 다르면 긴 쪽의 꼬리도 위치 차이에 포함한다."""
    with official.open('rb') as left, rebuilt.open('rb') as right, \
            mmap(left.fileno(), 0, access=ACCESS_READ) as a, mmap(right.fileno(), 0, access=ACCESS_READ) as b:
        for data, side in ((a, 'official'), (b, 'rebuilt')):
            if hashlib.sha256(data).hexdigest() != pair[side]['sha256']:
                raise ValueError('파일 내용 대조 후 JAR 변경')
        fields = header_bytes(a, b)
        with memoryview(a) as x, memoryview(b) as y:
            different = abs(len(x) - len(y)) + sum(i != j for i, j in zip(x, y))
        if fields is not None:
            fields['other'] = different - sum(fields.values())
        return {'different_positions': different, 'aligned': fields}


def compare(official, rebuilt):
    if official.samefile(rebuilt):
        raise ValueError('센터와 재빌드 JAR이 같은 파일')
    pair = jar_compare.compare(official, rebuilt)
    content = any(not pair[k + '_equal'] for k in jar_compare.KINDS)
    pair['classification'] = 'content' if content else 'identical' if pair['identical'] else 'archive_only'
    pair['bytes_delta'] = byte_delta(official, rebuilt, pair)
    return pair


def summarize(pairs):
    fields, entries, content = Counter(), Counter(), Counter()
    aligned = 0
    for pair in pairs:
        entries.update(pair['zip']['changed_counts'])
        delta = pair['bytes_delta']
        if delta['aligned'] is not None:
            aligned += 1
            fields.update(delta['aligned'])
            fields['different_positions'] += delta['different_positions']
        for diff in pair['differences'].values():
            content.update({key: len(paths) for key, paths in diff.items()})
    return {'pairs': len(pairs), 'classification': Counter(p['classification'] for p in pairs),
            'files': content, 'zip_changed_entries': entries, 'aligned_pairs': aligned,
            'aligned_bytes': fields}


def report(line43, line51, repository):
    repository = repository.resolve()
    releases = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = cache.runtime_pins(phase2.ROOT)
    result = {}
    for label, tree in (('4.3.2', line43), ('5.1.0-Beta-2', line51)):
        tag = phase2.CURRENT[label]
        selected = {':'.join(p.gav): p for p in pins
                    if p.suffix == '.jar' and p.gav[2] == label.partition('-')[0]}
        modules = {}
        # 루트 POM·모듈 좌표와 target을 먼저 검사한다. validation 0.9는 이 집계에 넣지 않는다.
        for row in rebuild_report.reactor(tree, releases[tag], repository, {}, False):
            if row.gav not in selected:
                continue
            pin = selected.pop(row.gav)
            if not row.target:
                raise ValueError(f'{row.gav}: 재빌드 기본 JAR 누락')
            official = repository / pin.relative
            if official.resolve() != official or official.stat().st_size != pin.size:
                raise ValueError(f'{row.gav}: 센터 경로 또는 크기 오류')
            pair = compare(official, tree / row.path / row.target['path'])
            if pair['official']['sha256'] != pin.sha256:
                raise ValueError(f'{row.gav}: 센터 SHA-256 불일치')
            modules[row.gav] = pair
        if selected or not modules:
            raise ValueError(f'{tag}: 센터 원장의 기본 JAR 대조 누락')
        result[tag] = {'summary': summarize(modules.values()), 'modules': modules}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for flag in ('line43', 'line51', 'repository', 'output'):
        parser.add_argument('--' + flag, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        roots = (args.line43.resolve(), args.line51.resolve(), args.repository.resolve())
        output = args.output.resolve()
        if (output.suffix != '.json' or args.output.is_symlink()
                or any(output.is_relative_to(root) for root in (*roots, phase2.ROOT / 'artifacts'))):
            parser.error('입력 밖에 새 JSON 파일을 지정하세요.')
        if output.exists():
            parser.error('기존 결과 파일을 덮어쓸 수 없습니다.')
        result = report(*roots)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write('\n')
    except (OSError, ValueError, csv.Error, ET.ParseError, BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        parser.exit(2, f'JAR 바이트 차이 대조 실패: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
