"""Git 모듈의 src/main/java·resources와 소스 JAR을 경로별로 대조한다."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import BadZipFile, ZipFile


METADATA = re.compile(r'META-INF/(?:MANIFEST\.MF|maven/[^/]+/[^/]+/pom\.(?:xml|properties))')


def sha256(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def regular_files(directory):
    for path in directory.iterdir():
        if path.is_symlink():
            raise ValueError(f'Git 소스의 심볼릭 링크: {path.name}')
        if path.is_dir():
            yield from regular_files(path)
        elif path.is_file():
            yield path
        else:
            raise ValueError(f'Git 소스의 일반 파일 아님: {path.name}')


def git_files(module):
    main = module / 'src/main'
    if main.parent.is_symlink() or main.is_symlink():
        raise ValueError('Git 소스 루트의 심볼릭 링크')
    files = {}
    for root in (main / 'java', main / 'resources'):
        if root.is_symlink():
            raise ValueError(f'Git 소스 루트의 심볼릭 링크: {root.name}')
        if not root.exists():
            continue
        for path in regular_files(root):
            name = path.relative_to(root).as_posix()
            if name in files:
                raise ValueError(f'Git java·resources 경로 중복: {name}')
            files[name] = path
    if not files:
        raise ValueError('src/main/java 또는 src/main/resources에 비교할 파일이 없습니다.')
    return files


def compare(module: Path, sources: Path) -> dict:
    """Git을 기준으로 JAR에 없으면 missing, JAR에만 있으면 extra로 기록한다."""
    git = git_files(module)
    jar = {}
    metadata = []
    seen = set()
    with sources.open('rb') as stream:
        digest = sha256(stream)
        stream.seek(0)
        with ZipFile(stream) as archive:
            for entry in archive.infolist():
                name = entry.filename
                if (name != entry.orig_filename or '\\' in name
                        or any(part in ('', '.', '..') for part in name.removesuffix('/').split('/'))):
                    raise ValueError(f'잘못된 JAR 상대 경로: {name!r}')
                if name in seen:
                    raise ValueError(f'JAR 경로 중복: {name}')
                seen.add(name)
                if entry.is_dir():
                    continue
                if name not in git and METADATA.fullmatch(name):
                    metadata.append(name)
                    continue
                with archive.open(entry) as member:
                    jar[name] = sha256(member)

    counts = dict.fromkeys(('equal', 'changed', 'missing', 'extra'), 0)
    files = {}
    for name in sorted(git.keys() | jar.keys()):
        source_hash = jar.get(name)
        path = git.get(name)
        git_hash = None
        if path is None:
            status = 'extra'
        else:
            with path.open('rb') as stream:
                git_hash = sha256(stream)
            if source_hash is None:
                status = 'missing'
            else:
                status = 'equal' if git_hash == source_hash else 'changed'
        counts[status] += 1
        files[name] = {'status': status, 'git_path': path.relative_to(module).as_posix() if path else None,
                       'git_sha256': git_hash, 'sources_sha256': source_hash}
    return {'module': module.name, 'sources': sources.name, 'sources_sha256': digest,
            'counts': counts, 'metadata': sorted(metadata), 'files': files}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', type=Path, required=True, help='Git의 Maven 모듈 디렉터리')
    parser.add_argument('--sources', type=Path, required=True, help='로컬 소스 JAR')
    parser.add_argument('--output', type=Path, required=True, help='경로별 대조 결과 JSON')
    args = parser.parse_args(argv)
    try:
        result = compare(args.module, args.sources)
        if (args.output.resolve().is_relative_to(args.module.resolve())
                or (args.output.exists() and args.output.samefile(args.sources))):
            raise ValueError('입력 모듈 및 JAR과 별개의 출력 경로를 지정하세요.')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf-8', newline='\n')
    except (OSError, ValueError, BadZipFile, RuntimeError, EOFError) as exc:
        parser.exit(1, f'소스 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
