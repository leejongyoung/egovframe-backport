"""공식 Maven 배포 근거와 로컬 캐시를 대조하고 요청 시 누락분만 채운다."""

import argparse
import csv
import hashlib
import os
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

    @property
    def relative(self):
        group, name, version = self.gav
        return Path(*group.split('.'), name, version, f'{name}-{version}{self.suffix}')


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
    extensions = SOURCE if pin.suffix == SOURCE_JAR else ('.class',)
    found = False
    with ZipFile(stream) as archive:
        for entry in archive.infolist():
            with archive.open(entry):  # 로컬 헤더만 확인하고 압축 데이터는 읽지 않는다.
                if entry.file_size and entry.filename.lower().endswith(extensions):
                    found = True
    if not found:
        raise BadZipFile('소스 파일 없음' if pin.suffix == SOURCE_JAR else '클래스 파일 없음')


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


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True, help='로컬 Maven 캐시 루트')
    parser.add_argument('gav', nargs='?', help='group:artifact:version (생략 시 전체 좌표)')
    parser.add_argument('--all', action='store_true', help='소스 JAR 외에 POM·바이너리 JAR 포함')
    parser.add_argument('--fetch', action='store_true', help='공식 HTTPS 주소에서 누락 파일만 받기')
    args = parser.parse_args()
    try:
        selected = pins(phase2.ROOT, args.gav, args.all)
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
