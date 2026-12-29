"""공개 JAR 관측값과 로컬 Maven 저장소 파일을 오프라인으로 대조한다."""

import argparse
import csv
import hashlib
import re
import stat
from collections import Counter
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / 'artifacts' / 'checksums.csv'
FIELDS = ['group', 'artifact', 'version', 'status', 'url', 'sha256', 'bytes']
BASE = 'https://maven.egovframe.go.kr/maven/'


def jar_path(group: str, artifact: str, version: str) -> Path:
    parts = (*group.split('.'), artifact, version)
    if not all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', part) for part in parts):
        raise ValueError('잘못된 Maven 좌표')
    return Path(*parts, f'{artifact}-{version}.jar')


def entries(manifest: Path):
    with manifest.open(encoding='utf-8', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != FIELDS:
            raise ValueError('체크섬 CSV 헤더 오류')
        seen = set()
        for group, artifact, version, status, url, digest, size in reader:
            gav = f'{group}:{artifact}:{version}'
            if gav in seen:
                raise ValueError(f'{gav}: 중복 좌표')
            seen.add(gav)
            relative = jar_path(group, artifact, version)
            if artifact.endswith('-bom'):
                valid = status == 'not-applicable' and not (url or digest or size)
            elif status == 'found':
                valid = (url == BASE + relative.as_posix()
                         and re.fullmatch(r'[0-9a-f]{64}', digest)
                         and re.fullmatch(r'[1-9][0-9]*', size))
            else:
                valid = (status in {'missing', 'unknown'} and not (digest or size)
                         and url == BASE + relative.as_posix())
            if not valid:
                raise ValueError(f'{gav}: 체크섬 근거 오류')
            yield gav, relative, status, digest, int(size) if size else None
        if not seen:
            raise ValueError('빈 체크섬 목록')


def compare(repository: Path, relative: Path, digest: str, size: int) -> str:
    try:
        path = (repository / relative).resolve(strict=True)
        if not path.is_relative_to(repository):
            return 'outside-cache'
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            return 'unreadable'
        if info.st_size != size:
            return 'size-mismatch'
        with path.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        return 'match' if actual == digest else 'sha256-mismatch'
    except FileNotFoundError:
        return 'local-missing'
    except (OSError, RuntimeError):  # Python 3.12의 심볼릭 링크 순환 포함
        return 'unreadable'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gav', nargs='?', help='group:artifact:version (생략 시 전체)')
    parser.add_argument('--repository', type=Path, default=Path.home() / '.m2/repository',
                        help='로컬 Maven 저장소 루트 (기본값: ~/.m2/repository)')
    args = parser.parse_args()
    counts = Counter()
    try:
        repository = args.repository.expanduser().resolve()
        for gav, relative, status, digest, size in entries(MANIFEST):
            if args.gav is not None and args.gav != gav:
                continue
            if status == 'found':
                result = compare(repository, relative, digest, size)
            elif status == 'not-applicable':
                result = status
            else:
                result = f'reference-{status}'
            print(gav, result, sep='\t')
            counts[result] += 1
    except (OSError, RuntimeError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    if not counts:
        parser.error('체크섬 목록에 없는 좌표')
    print(' '.join(f'{key}={value}' for key, value in sorted(counts.items())))
    return int(bool(counts.keys() - {'match', 'not-applicable'}))


if __name__ == '__main__':
    raise SystemExit(main())
