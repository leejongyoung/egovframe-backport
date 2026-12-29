"""원본 JAR 해시는 보존하고 시각·권한·순서·생성 정보별 잔차를 오프라인에서 센다."""

import argparse
import csv
import hashlib
import json
import re
import zlib
from collections import Counter
from mmap import ACCESS_READ, mmap
from pathlib import Path
from struct import Struct, error as StructError
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, jar_compare, jar_delta, phase2, repeat_build


STAGES = ('dos_time', 'unix_rwx', 'order', 'manifest_builder')
BUILDERS = {'created-by', 'build-jdk-spec'}
# APPNOTE §4.3.7–16. 위치·길이·CRC를 비교에서 직접 빼기 전에 실제 레코드와 대조한다.
END = Struct('<4s4H2IH')
SIZES = Struct('<III')


def manifest_projection(raw):
    """주 절 생성자 두 필드의 값과 배치만 분리한다. 나머지 바이트와 이름별 절은 그대로 둔다."""
    seen = set()
    builders = []
    retained = bytearray()
    generated = False
    position = 0
    for line in raw.splitlines(keepends=True):
        body = line.rstrip(b'\r\n')
        if not body:
            break
        if not body.startswith(b' '):
            key, sep, _ = body.partition(b': ')
            if not sep or not re.fullmatch(rb'[a-zA-Z0-9][a-zA-Z0-9_-]{0,69}', key):
                raise ValueError('매니페스트 주 속성 형식 오류')
            name = key.decode('ascii').lower()
            if name in seen:
                raise ValueError('중복 매니페스트 주 속성')
            seen.add(name)
            generated = name in BUILDERS
            if generated:
                builders.append((key, line[len(body):]))
        elif not seen:
            raise ValueError('매니페스트 첫 줄이 연속행')
        if not generated:
            retained.extend(line)
        position += len(line)
    retained.extend(raw[position:])
    return sorted(builders), retained


def layout(path, jar):
    """일반 단일 디스크 ZIP의 위치 독립 헤더를 대조한다. 알 수 없는 틈이나 꼬리를 버리지 않는다."""
    if jar.files['signatures']:
        raise ValueError('서명 관련 항목이 있어 표준화 대조 불가')
    records = {}
    manifest = None
    with path.open('rb') as stream, mmap(stream.fileno(), 0, access=ACCESS_READ) as data, ZipFile(stream) as archive:
        if hashlib.sha256(data).hexdigest() != jar.summary['sha256']:
            raise ValueError('내용 대조 후 JAR 변경')
        count = len(jar.entries)
        end = len(data) - END.size - len(jar.comment)
        pos = archive.start_dir
        if END.unpack_from(data, end) != (b'PK\x05\x06', 0, 0, count, count, end - pos, pos, len(jar.comment)):
            raise ValueError('일반 단일 디스크 JAR 필요')
        order = sorted(jar.entries, key=lambda n: jar.entries[n].header_offset)
        next_offset = 0
        for name in order:
            entry = jar.entries[name]
            start = entry.header_offset
            if start != next_offset:
                raise ValueError('로컬 레코드 사이에 미분류 바이트')
            _, _, n, extra = jar_compare.LOCAL_HEADER.unpack_from(data, start)
            payload = start + jar_compare.LOCAL_HEADER.size + n + extra
            next_offset = payload + entry.compress_size
            sizes = (entry.CRC, entry.compress_size, entry.file_size)
            local = SIZES.unpack_from(data, start + 14)
            descriptor = b''
            if entry.flag_bits & 8:
                if data[next_offset:next_offset + 4] == b'PK\x07\x08':
                    descriptor = b'PK\x07\x08'
                    next_offset += 4
                if local != (0, 0, 0) or SIZES.unpack_from(data, next_offset) != sizes:
                    raise ValueError('ZIP 데이터 기술자 불일치')
                next_offset += SIZES.size
            elif local != sizes:
                raise ValueError('로컬 헤더 크기 또는 CRC 불일치')
            # 이름·추가 필드 등은 길이까지 포함한다. 시각은 두 헤더에서 따로 남긴다.
            records[name] = [data[start:start + 10], data[start + 26:payload], descriptor]
            if name.upper() == jar_compare.MANIFEST:
                manifest = manifest_projection(archive.read(name))
        if next_offset != pos:
            raise ValueError('중앙 디렉터리 앞에 미분류 바이트')
        for name, entry in jar.entries.items():
            stop = pos + jar_delta.CENTRAL.size + sum(jar_delta.CENTRAL.unpack_from(data, pos))
            if int.from_bytes(data[pos + 42:pos + 46], 'little') != entry.header_offset:
                raise ValueError('중앙 헤더 위치 불일치')
            mask = 0o777 << 16 if entry.create_system == 3 else 0
            records[name].extend((data[pos:pos + 12], data[pos + 28:pos + 38], entry.external_attr & ~mask,
                                  data[pos + 46:stop]))
            pos = stop
        if pos != end:
            raise ValueError('중앙 레코드 길이 불일치')
    return records, manifest


def compare(official, rebuilt, *, pin=None, row=None):
    if official.samefile(rebuilt):
        raise ValueError('센터와 재빌드 JAR이 같은 파일')
    left = jar_compare.inventory(official)
    if pin and (left.summary['bytes'], left.summary['sha256']) != (pin.size, pin.sha256):
        raise ValueError(f'{pin.relative}: 센터 원장 불일치')
    right = jar_compare.inventory(rebuilt)
    if row:
        group, artifact, _ = row.gav.split(':')
        if right.files['metadata'].get(f'META-INF/maven/{group}/{artifact}/pom.xml') != row.pom_sha256:
            raise ValueError(f'{row.gav}: 재빌드 내장 POM 불일치')
    a, am = layout(official, left)
    b, bm = layout(rebuilt, right)
    common = a.keys() & b.keys()
    changes = {stage: [] for stage in STAGES}
    residual = {'official_only': sorted(a.keys() - b.keys()), 'rebuilt_only': sorted(b.keys() - a.keys()),
                'header': [], 'payload': [], 'recompressed': [], 'archive_comment': left.comment != right.comment}
    # inventory는 중앙 순서, layout은 로컬 헤더 위치 순서로 삽입한다.
    for key, x, y in (('central', left.entries, right.entries), ('local', a, b)):
        if [n for n in x if n in common] != [n for n in y if n in common]:
            changes['order'].append(key)
    for name in sorted(common):
        x, y = left.entries[name], right.entries[name]
        u, v = left.local[name], right.local[name]
        if x.date_time != y.date_time or u.local_date_time != v.local_date_time:
            changes['dos_time'].append(name)
        if x.create_system == y.create_system == 3 and (x.external_attr ^ y.external_attr) & (0o777 << 16):
            changes['unix_rwx'].append(name)
        if a[name] != b[name]:
            residual['header'].append(name)
        kind = jar_compare.kind(name)
        if left.files[kind].get(name) != right.files[kind].get(name):
            if name.upper() == jar_compare.MANIFEST and am == bm:
                changes['manifest_builder'].append(name)
            else:
                residual['payload'].append(name)
        elif u.compressed_sha256 != v.compressed_sha256:
            residual['recompressed'].append(name)
    identical = left.summary['sha256'] == right.summary['sha256']
    remaining = any(residual.values())
    after = {}
    for stage in reversed(STAGES):
        after[stage] = remaining
        remaining |= bool(changes[stage])
    if remaining == identical:
        raise ValueError('전체 해시와 레코드 차이 분류 불일치')
    return {'official': left.summary, 'rebuilt': right.summary, 'identical': identical,
            'manifest_sha256': {'official': left.manifest_sha256, 'rebuilt': right.manifest_sha256},
            'manifest_main_changes': sorted(k for k in left.main.keys() | right.main.keys()
                                            if left.main.get(k) != right.main.get(k)),
            'changes': changes, 'residual': residual, 'different_after': after}


def summarize(modules, missing):
    pairs = modules.values()
    return {'targets': len(modules) + len(missing), 'missing': missing, 'pairs': len(modules),
            'raw_identical': sum(p['identical'] for p in pairs),
            'different_after': {s: sum(p['different_after'][s] for p in pairs) for s in STAGES},
            'changed_pairs': {s: sum(bool(p['changes'][s]) for p in pairs) for s in STAGES},
            'manifest_main_changes': Counter(k for p in pairs for k in p['manifest_main_changes']),
            'residual_entries': {k: sum(len(p['residual'][k]) for p in pairs)
                                 for k in ('official_only', 'rebuilt_only', 'header', 'payload', 'recompressed')}}


def report(line43, line51, repository):
    releases = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = cache.runtime_pins(phase2.ROOT)
    result = {}
    for line, tree in (('line43', line43), ('line51', line51)):
        tag = repeat_build.TAGS[line]
        versions = ('4.3.2', '0.9') if line == 'line43' else ('5.1.0',)
        selected = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] in versions}
        rows = repeat_build.selected(repeat_build.projects(tree, releases[tag]), None)
        if {r.gav for r in rows} != selected.keys():
            raise ValueError(f'{tag}: 루트와 센터 원장 좌표 불일치')
        modules, missing = {}, []
        for row in rows:
            if row.target is None:
                missing.append(row.gav)
                continue
            pin = selected[row.gav]
            official = repository / pin.relative
            if official.resolve() != official:
                raise ValueError(f'{row.gav}: 센터 경로 오류')
            modules[row.gav] = compare(official, tree / row.path / row.target['path'], pin=pin, row=row)
        if not modules:
            raise ValueError(f'{tag}: 대조할 JAR 없음')
        result[tag] = {'summary': summarize(modules, missing), 'modules': modules}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for flag in ('line43', 'line51', 'repository', 'output'):
        parser.add_argument('--' + flag, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        roots = (args.line43.resolve(), args.line51.resolve(), args.repository.resolve())
        output = args.output.resolve()
        if (output.suffix != '.json' or args.output.is_symlink() or output.exists()
                or any(output.is_relative_to(root) for root in (*roots, phase2.ROOT / 'artifacts'))):
            parser.error('입력 밖에 새 JSON 파일을 지정하세요.')
        result = report(*roots)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write('\n')
    except (OSError, ValueError, csv.Error, ET.ParseError, BadZipFile, RuntimeError, EOFError, zlib.error, StructError) as exc:
        parser.exit(2, f'JAR 표준화 진단 실패: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
