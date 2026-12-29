"""공식 Maven 배포 근거와 로컬 캐시를 대조하고 요청 시 누락분만 채운다."""

import argparse
import csv
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import time
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from . import phase2
from .inventory import declarations
from .sources import SOURCE
from .sync import NoRedirect

SOURCE_JAR = '-sources.jar'
MAX_JAR = 64 * 1024 * 1024
MAX_POM = 2 * 1024 * 1024
CHUNK = 128 * 1024


@dataclass(frozen=True)
class Pin:
    gav: tuple[str, str, str]
    suffix: str
    sha256: str
    size: int | None = None
    metadata_only: bool = False

    @property
    def relative(self):
        group, name, version = self.gav
        return Path(*group.split('.'), name, version, f'{name}-{version}{self.suffix}')


def runtime_pins(root):
    """실행환경 비교 원장. 관리 대상인 센터 포크 좌표와 합치지 않는다."""
    data = json.loads((root / 'artifacts/build-inputs.json').read_text(encoding='utf-8'))
    rows = data.get('runtime_comparisons') if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError('빈 실행환경 비교 원장')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('url'), str):
            raise ValueError('실행환경 URL 누락')
        match = re.fullmatch(
            re.escape(phase2.MAVEN) + r'org/egovframe/(rte|boot|web)/([a-zA-Z0-9][\w.-]*)/'
            r'(\d+(?:\.\d+)+)/\2-\3(\.pom|(?:-sources|-javadoc)?\.jar)', row['url'], re.ASCII)
        if not match:
            raise ValueError(f"실행환경 URL 좌표 오류: {row['url']}")
        group, name, version, suffix = match.groups()
        digest, size = row.get('sha256'), row.get('bytes')
        metadata_only = row.get('metadata_only', False)
        if (not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)
                or type(size) is not int or not 0 < size <= (MAX_POM if suffix == '.pom' else MAX_JAR)
                or not isinstance(metadata_only, bool) or (metadata_only and suffix != '.jar')):
            raise ValueError(f"실행환경 관측값 오류: {name}-{version}{suffix}")
        pin = Pin((f'org.egovframe.{group}', name, version), suffix, digest, size, metadata_only)
        if pin.relative in result:
            raise ValueError(f'중복 실행환경 관측: {pin.relative}')
        result[pin.relative] = pin
    return list(result.values())


def pins(root, gav, include_all):
    tags = phase2.releases(root / 'artifacts/releases.csv')
    coordinates = phase2.coordinates(root / 'artifacts/coordinates.csv', tags)
    if gav is not None and tuple(gav.split(':')) not in coordinates:
        raise ValueError(f'목록에 없는 좌표: {gav}')
    result = []
    for suffix in phase2.EVIDENCE if include_all else (SOURCE_JAR,):
        for key, row in phase2.evidence(root, suffix, coordinates).items():
            if row['status'] == 'not-applicable' or (gav is not None and ':'.join(key) != gav):
                continue
            if row['status'] != 'found':
                raise ValueError(f"{':'.join(key)} {suffix}: 대조 기준 없음 ({row['status']})")
            size = int(row['bytes']) if suffix == '.jar' else None
            result.append(Pin(key, suffix, row['sha256'], size))
    if not result:
        raise ValueError('소스 JAR 대상이 없습니다. POM 전용 BOM은 --all로 검사하세요.')
    return result


@contextmanager
def directory(path, create):
    """각 디렉터리를 링크를 따르지 않고 열고, 이후 작업을 그 디렉터리에 고정한다."""
    if '..' in path.parts:
        raise ValueError('캐시 경로에 .. 사용 불가')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor or '.', flags)
    try:
        for part in path.parts[1:] if path.anchor else path.parts:
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(part, mode=0o700, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def verify_type(stream, pin):
    stream.seek(0)
    if pin.suffix == '.pom':
        declarations(stream.read(MAX_POM + 1), pin.gav)
        return
    if pin.metadata_only:
        group, name, _ = pin.gav
        prefix = f'META-INF/maven/{group}/{name}/'
        expected = {'META-INF/MANIFEST.MF', prefix + 'pom.xml', prefix + 'pom.properties'}
        with ZipFile(stream) as archive:
            for entry in archive.infolist():
                with archive.open(entry):
                    if entry.is_dir():
                        continue
                    if not entry.file_size or entry.filename not in expected:
                        raise BadZipFile('메타데이터 전용 JAR 구성 불일치')
                    expected.remove(entry.filename)
        if expected:
            raise BadZipFile('배포 메타데이터 누락')
        return
    extensions = {SOURCE_JAR: SOURCE, '-javadoc.jar': ('.html',)}.get(pin.suffix, ('.class',))
    found = False
    with ZipFile(stream) as archive:
        for entry in archive.infolist():
            with archive.open(entry):  # 로컬 헤더만 확인하고 압축 데이터는 읽지 않는다.
                if entry.file_size and entry.filename.lower().endswith(extensions):
                    found = True
    if not found:
        raise BadZipFile({SOURCE_JAR: '소스 파일 없음', '-javadoc.jar': 'Javadoc HTML 없음'}
                         .get(pin.suffix, '클래스 파일 없음'))


def verify(source, pin, output=None, length=None):
    limit = MAX_POM if pin.suffix == '.pom' else MAX_JAR
    if length is not None and (length < 0 or length > limit):
        raise ValueError(f'파일 크기 범위 초과 (상한 {limit}바이트)')
    if pin.size is not None:
        if length is not None and length != pin.size:
            raise ValueError(f'크기 불일치: 기준 {pin.size}, 실제 {length}')
        limit = min(limit, pin.size)
    digest = hashlib.sha256()
    total = 0
    while chunk := source.read(min(CHUNK, limit - total + 1)):
        total += len(chunk)
        if total > limit:
            raise ValueError(f'파일 크기 초과 (상한 {limit}바이트)')
        digest.update(chunk)
        if output is not None:
            output.write(chunk)
    if (length is not None and total != length) or (pin.size is not None and total != pin.size):
        raise ValueError(f'읽은 크기 불일치: {total}바이트')
    if digest.hexdigest() != pin.sha256:
        raise ValueError(f'SHA-256 불일치: 기준 {pin.sha256}, 실제 {digest.hexdigest()}')
    verify_type(source if output is None else output, pin)


def store(fd, name, pin, source, length):
    temporary = f'.cache-{secrets.token_hex(16)}.part'
    pending = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600, dir_fd=fd)
    try:
        with os.fdopen(pending, 'w+b') as stream:
            verify(source, pin, stream, length)
        # 검사 도중 다른 프로세스가 만든 파일도 덮어쓰지 않는다.
        os.link(temporary, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
    finally:
        os.unlink(temporary, dir_fd=fd)


def open_remote(opener, request):
    try:
        return opener.open(request, timeout=20)
    except HTTPError as exc:
        exc.close()
        if exc.code not in (502, 503, 504) or 'Retry-After' in exc.headers:
            raise
    time.sleep(1)
    return opener.open(request, timeout=20)


def check(repository, pin, opener):
    relative = pin.relative
    with directory(repository / relative.parent, opener is not None) as fd:
        try:
            local = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        except FileNotFoundError:
            if opener is None:
                raise
        else:
            with os.fdopen(local, 'rb') as stream:
                info = os.fstat(local)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('일반 파일이 아님')
                verify(stream, pin, length=info.st_size)
            return 'match'

        url = phase2.MAVEN + relative.as_posix()
        request = Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (release evidence cache)'})
        with open_remote(opener, request) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError(f'공식 URL 응답 오류: HTTP {response.status}')
            length = response.headers.get('Content-Length')
            store(fd, relative.name, pin, response, int(length) if length is not None else None)
        return 'fetched'


def retained_path(path):
    absolute = path.absolute()
    if '..' in absolute.parts or absolute != absolute.resolve(strict=True):
        raise ValueError(f'보관 경로에 링크 또는 상위 경로를 사용할 수 없습니다: {path.name}')
    return absolute


def recheck(source, inventory, cache_dir=None):
    """로컬 시험의 절대 경로를 대조한 캐시에 한정한 뒤 실제 JAR과 영수증을 다시 읽는다."""
    from . import classpath_parity, run_matrix, sbom_receipt

    source = retained_path(source)
    inventory = retained_path(inventory)
    if not inventory.is_file():
        raise ValueError('캐시 목록은 일반 파일이어야 합니다.')
    selected = run_matrix.Cache.select(retained_path(cache_dir) if cache_dir is not None else None)
    repository = retained_path(selected.repository)
    modules = retained_path(selected.gradle / 'caches/modules-2')
    if any(inventory.is_relative_to(root) for root in (repository, selected.gradle)):
        raise ValueError('캐시 밖에 보관한 목록이 필요합니다.')
    counts = selected.verify(inventory)
    runs = classpath_parity.plan()
    selected.require_dependencies(vars(run) for run in runs)
    # parity 검사는 임의의 저장소도 허용한다. 여기서는 대조한 도구별 루트만 허용한다.
    for run in runs:
        path = retained_path(source / run.directory / classpath_parity.CLASSPATH)
        if not path.is_file():
            raise ValueError(f'{run.directory}: 일반 클래스 경로 파일이 필요합니다.')
        gradle = run.scope == 'exploratory'
        root = modules / 'files-2.1' if gradle else repository
        for line in path.read_text(encoding='utf-8').splitlines():
            for entry in line.split(os.pathsep):
                jar = Path(entry)
                if not jar.is_relative_to(root) or '..' in jar.parts:
                    raise ValueError(f'{run.directory}: {run.tool} 캐시 밖의 시험 입력')
                parts = jar.relative_to(root).parts
                if (gradle and len(parts) != 5) or (not gradle and 'files-2.1' in parts):
                    raise ValueError(f'{run.directory}: {run.tool} 캐시 구조 불일치')
    evidence = sbom_receipt.manifest(source)
    return counts, len(runs) - len(evidence['lines']), evidence['sbom_snapshot']


def recheck_cli(argv):
    parser = argparse.ArgumentParser(prog='python -m tools.cache recheck', allow_abbrev=False,
                                     description='오프라인 캐시·공통 시험 JAR·SBOM 영수증을 읽기 전용으로 대조합니다.')
    parser.add_argument('--input', required=True, type=Path, help='로컬 공통 시험 실행 루트')
    parser.add_argument('--verify-cache', required=True, type=Path, help='준비 시 보관한 캐시 목록 CSV')
    parser.add_argument('--cache-dir', type=Path, help='시험에 사용한 전용 캐시 루트')
    args = parser.parse_args(argv)
    try:
        counts, pairs, snapshot = recheck(args.input, args.verify_cache, args.cache_dir)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, BadZipFile) as exc:
        parser.exit(1, f'오프라인 입력 대조 실패: {exc}\n')
    print(f'Maven {counts["maven"]}개 · Gradle {counts["gradle"]}개 · 공통 시험 JAR {pairs}쌍 일치 · SBOM {snapshot}')
    return 0


def main():
    if sys.argv[1:2] == ['recheck']:
        return recheck_cli(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     epilog='공통 시험 오프라인 입력 대조: python -m tools.cache recheck --help')
    parser.add_argument('--repository', type=Path, required=True, help='로컬 Maven 캐시 루트')
    parser.add_argument('gav', nargs='?', help='group:artifact:version (생략 시 전체 좌표)')
    parser.add_argument('--all', action='store_true', help='소스 JAR 외에 POM·바이너리 JAR 포함')
    parser.add_argument('--runtime', action='store_true', help='센터 포크 대신 실행환경 비교 원장 전체 선택')
    parser.add_argument('--fetch', action='store_true', help='공식 HTTPS 주소에서 누락 파일만 받기')
    args = parser.parse_args()
    try:
        if args.runtime and (args.gav or args.all):
            parser.error('--runtime은 좌표·--all과 함께 쓸 수 없습니다.')
        selected = runtime_pins(phase2.ROOT) if args.runtime else pins(phase2.ROOT, args.gav, args.all)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))

    opener = build_opener(NoRedirect) if args.fetch else None
    counts = Counter()
    for pin in selected:
        try:
            result = check(args.repository, pin, opener)
        except FileNotFoundError as exc:
            result = 'failed' if args.fetch else 'missing'
            print(f'{pin.relative}: {exc if args.fetch else "캐시 누락 (--fetch)"}', file=sys.stderr)
        except (OSError, HTTPException, ValueError, BadZipFile, RuntimeError, EOFError,
                ParseError, LookupError) as exc:
            result = 'failed'
            print(f'{pin.relative}: {exc}', file=sys.stderr)
        counts[result] += 1
    print(f'total={len(selected)} match={counts["match"]} fetched={counts["fetched"]} '
          f'missing={counts["missing"]} failed={counts["failed"]}')
    return int(bool(counts['missing'] or counts['failed']))


if __name__ == '__main__':
    raise SystemExit(main())
