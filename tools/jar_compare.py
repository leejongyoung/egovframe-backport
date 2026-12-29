"""공식 배포 JAR과 재빌드 JAR의 파일별 바이트와 ZIP 구성을 오프라인에서 대조한다."""

import argparse
import hashlib
import json
import re
import stat
import zlib
from dataclasses import dataclass
from pathlib import Path
from struct import Struct
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from .cache import CHUNK, MAX_JAR

KINDS = ('classes', 'resources', 'metadata', 'signatures')
MANIFEST = 'META-INF/MANIFEST.MF'
MAVEN = re.compile(r'META-INF/maven/[^/]+/[^/]+/pom\.(?:xml|properties)')
SIGNATURE = re.compile(r'META-INF/(?:[^/]*\.(?:SF|DSA|RSA|EC)|SIG-[^/]*)', re.ASCII | re.I)
MAX_ENTRIES = 16384
MAX_ENTRY = 32 << 20
MAX_TOTAL = 256 << 20
MAX_MANIFEST = 1 << 20
# ZIP APPNOTE §4.3.7: 방식, DOS 시각·날짜, 로컬 파일명·추가 필드의 바이트 수
LOCAL_HEADER = Struct('<8xHI12xHH')


@dataclass
class LocalEntry:
    local_compress_type: int
    local_date_time: int
    local_extra: bytes
    compressed_sha256: str


@dataclass
class Inventory:
    summary: dict
    files: dict[str, dict[str, str]]
    entries: dict[str, ZipInfo]
    local: dict[str, LocalEntry]
    comment: bytes
    main: dict[str, bytes]
    manifest_sha256: str | None


def kind(name):
    if name.endswith('.class'):
        return 'classes'
    if name.upper() == MANIFEST or MAVEN.fullmatch(name) or name == 'META-INF/build-info.properties':
        return 'metadata'
    if SIGNATURE.fullmatch(name):
        return 'signatures'
    return 'resources'


def main_attributes(raw):
    # 값은 출력하지 않는다. UTF-8 문자의 중간에서도 줄이 접힐 수 있다.
    main = raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n').partition(b'\n\n')[0]
    fields = {}
    for line in main.replace(b'\n ', b'').split(b'\n'):
        key, sep, value = line.partition(b': ')
        if sep and re.fullmatch(rb'[a-zA-Z0-9][a-zA-Z0-9_-]{0,69}', key):
            fields[key.decode('ascii').lower()] = value
    return fields


def check_entry(entry):
    name = entry.filename
    if (entry.orig_filename != name or not name.isprintable() or '\\' in name or ':' in name
            or any(part in ('', '.', '..') for part in name.removesuffix('/').split('/'))):
        raise ValueError('JAR 내부 경로 오류')
    if entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
        raise ValueError('암호화 또는 지원하지 않는 압축 방식')
    if entry.create_system == 3 and stat.S_ISLNK(entry.external_attr >> 16):
        raise ValueError('JAR 내부 심볼릭 링크')
    if entry.is_dir() and entry.file_size or name.endswith('.class') and not entry.file_size:
        raise ValueError('내용이 있는 디렉터리 또는 빈 클래스')
    limit = MAX_MANIFEST if name.upper() == MANIFEST else MAX_ENTRY
    if entry.file_size > limit:
        raise ValueError('JAR 항목 크기 제한 초과')


def local_entry(stream, entry, payload_sha256):
    # archive.open이 검사한 항목이다. 로컬 추가 필드 길이는 중앙 디렉터리와 다를 수 있다.
    stream.seek(entry.header_offset)
    header = stream.read(LOCAL_HEADER.size)
    if len(header) != LOCAL_HEADER.size:
        raise BadZipFile('잘린 로컬 헤더')
    method, timestamp, name_size, extra_size = LOCAL_HEADER.unpack(header)
    stream.seek(name_size, 1)
    extra = stream.read(extra_size)
    if len(extra) != extra_size:
        raise BadZipFile('잘린 로컬 추가 필드')
    if entry.compress_type == ZIP_STORED and entry.compress_size == entry.file_size and payload_sha256:
        digest = payload_sha256
    else:
        sha = hashlib.sha256()
        remaining = entry.compress_size  # 뒤따르는 데이터 기술자는 제외한다.
        while remaining:
            block = stream.read(min(remaining, CHUNK))
            if not block:
                raise BadZipFile('잘린 ZIP 항목')
            sha.update(block)
            remaining -= len(block)
        digest = sha.hexdigest()
    return LocalEntry(method, timestamp, extra, digest)


def inventory(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('일반 파일을 지정하세요.')
    files = {key: {} for key in KINDS}
    entries = {}
    local = {}
    main = None
    manifest_sha256 = None
    total = 0
    with path.open('rb') as stream:
        size = stream.seek(0, 2)
        if size > MAX_JAR:
            raise ValueError('JAR 파일 크기 제한 초과')
        stream.seek(0)
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        stream.seek(0)
        with ZipFile(stream) as archive:
            if len(archive.infolist()) > MAX_ENTRIES:
                raise ValueError('JAR 항목 수 제한 초과')
            for entry in archive.infolist():
                check_entry(entry)
                name = entry.filename
                if name in entries or (name.upper() == MANIFEST and main is not None):
                    raise ValueError('중복 JAR 항목 또는 매니페스트')
                entries[name] = entry
                total += entry.file_size
                if total > MAX_TOTAL:
                    raise ValueError('JAR 비압축 크기 합계 제한 초과')
                with archive.open(entry) as source:
                    if entry.is_dir():
                        local[name] = local_entry(stream, entry, None)
                        continue
                    if name.upper() == MANIFEST:
                        raw = source.read(MAX_MANIFEST + 1)
                        main = main_attributes(raw)
                        sha = hashlib.sha256(raw)
                        length = len(raw)
                    else:
                        sha = hashlib.sha256()
                        length = 0
                        while block := source.read(CHUNK):
                            length += len(block)
                            sha.update(block)
                    if length != entry.file_size:
                        raise BadZipFile('JAR 항목 크기 불일치')
                payload = sha.hexdigest()
                files[kind(name)][name] = payload
                local[name] = local_entry(stream, entry, payload)
                if name.upper() == MANIFEST:
                    manifest_sha256 = payload
    if not any(files.values()):
        raise ValueError('빈 JAR')
    summary = {'bytes': size, 'sha256': digest, **{key: len(group) for key, group in files.items()}}
    return Inventory(summary, files, entries, local, archive.comment, main or {}, manifest_sha256)


def differences(left, right):
    return {'official_only': sorted(left.keys() - right.keys()),
            'rebuilt_only': sorted(right.keys() - left.keys()),
            'changed': {name: {'official': left[name], 'rebuilt': right[name]}
                        for name in sorted(left.keys() & right.keys()) if left[name] != right[name]}}


def zip_changes(left, right):
    a, b = left.entries, right.entries
    common = a.keys() & b.keys()
    fields = ('date_time', 'compress_type', 'compress_size', 'flag_bits', 'create_system',
              'external_attr', 'internal_attr', 'extra', 'comment')
    local_fields = ('local_date_time', 'local_compress_type', 'local_extra')
    counts = dict.fromkeys((*fields, *local_fields, 'compressed_bytes'), 0)
    changed = {}
    recompressed = []
    for name in sorted(common):
        x, y = left.local[name], right.local[name]
        changes = [f for f in fields if getattr(a[name], f) != getattr(b[name], f)]
        changes.extend(f for f in local_fields if getattr(x, f) != getattr(y, f))
        if x.compressed_sha256 != y.compressed_sha256:
            changes.append('compressed_bytes')
            if ('compress_type' not in changes and 'local_compress_type' not in changes
                    and not a[name].is_dir()):
                group = kind(name)
                if left.files[group][name] == right.files[group][name]:
                    recompressed.append(name)
        if changes:
            changed[name] = changes
            for field in changes:
                counts[field] += 1
    return {
        'common_entries': len(common),
        'changed_entries': changed,
        'changed_counts': counts,
        'recompressed': recompressed,
        'comment_changed': left.comment != right.comment,
        'central_order_changed': [n for n in a if n in b] != [n for n in b if n in a],
        'local_order_changed': (sorted(common, key=lambda n: a[n].header_offset)
                                != sorted(common, key=lambda n: b[n].header_offset)),
        'official_only_dirs': sorted(n for n in a.keys() - b.keys() if a[n].is_dir()),
        'rebuilt_only_dirs': sorted(n for n in b.keys() - a.keys() if b[n].is_dir()),
    }


def compare(official: Path, rebuilt: Path) -> dict:
    """같은 경로의 비압축 SHA-256을 비교한다. 클래스가 없으면 바이트코드 근거로 세지 않는다."""
    left, right = inventory(official), inventory(rebuilt)
    result = {'official': left.summary, 'rebuilt': right.summary,
              'identical': left.summary['sha256'] == right.summary['sha256'],
              'differences': {}, 'zip': zip_changes(left, right),
              'manifest_equal': left.manifest_sha256 == right.manifest_sha256,
              'manifest_sha256': {'official': left.manifest_sha256, 'rebuilt': right.manifest_sha256},
              'manifest_main_changes': sorted(k for k in left.main.keys() | right.main.keys()
                                              if left.main.get(k) != right.main.get(k))}
    for key in KINDS:
        diff = differences(left.files[key], right.files[key])
        result['differences'][key] = diff
        result[key + '_equal'] = not any(diff.values())
    result['bytecode_match'] = result['classes_equal'] and left.summary['classes'] > 0
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--official', required=True, type=Path, help='공식 배포 JAR')
    parser.add_argument('--rebuilt', required=True, type=Path, help='재빌드한 JAR')
    parser.add_argument('--output', required=True, type=Path, help='별도 결과 JSON')
    args = parser.parse_args(argv)
    output = args.output
    try:
        if (output.suffix != '.json' or output.is_symlink()
                or output.exists() and any(output.samefile(p) for p in (args.official, args.rebuilt))):
            parser.error('입력과 다른 별도 JSON 파일을 지정하세요.')
        result = compare(args.official, args.rebuilt)
        output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile('w', encoding='utf-8', dir=output.parent, delete_on_close=False) as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write('\n')
            stream.close()
            Path(stream.name).replace(output)
    except (OSError, ValueError, BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        parser.exit(2, f'JAR 대조 실패({type(exc).__name__}): 입력 JAR·크기 제한·출력 경로를 확인하세요.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
