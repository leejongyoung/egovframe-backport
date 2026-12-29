"""Git 모듈의 src/main/java·resources와 소스 JAR을 경로별로 대조한다."""

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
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
    git = {}
    for name, path in git_files(module).items():
        with path.open('rb') as stream:
            git[name] = (path.relative_to(module).as_posix(), sha256(stream))
    digest, jar, metadata = read_jar(sources, git)
    return {'module': module.name, 'sources': sources.name, 'sources_sha256': digest,
            'metadata': metadata, **compare_files(git, jar)}


def read_jar(sources, git):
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

    return digest, jar, sorted(metadata)


def compare_files(git, jar):
    counts = dict.fromkeys(('equal', 'changed', 'missing', 'extra'), 0)
    files = {}
    for name in sorted(git.keys() | jar.keys()):
        source_hash = jar.get(name)
        path, git_hash = git.get(name, (None, None))
        if path is None:
            status = 'extra'
        elif source_hash is None:
            status = 'missing'
        else:
            status = 'equal' if git_hash == source_hash else 'changed'
        counts[status] += 1
        files[name] = {'status': status, 'git_path': path,
                       'git_sha256': git_hash, 'sources_sha256': source_hash}
    return {'counts': counts, 'files': files}


BETAS = ('v5.1.0-Beta', 'v5.1.0-Beta-2')


def beta_tree(objects, tag, commit, pom_digest, hashes):
    """작업 사본이나 Git 내보내기 필터를 거치지 않고 원장 커밋의 blob을 읽는다."""
    from . import phase2, rebuild_report

    git = ['git', '--no-lazy-fetch', '--no-replace-objects', '-C', objects]
    actual, tree = subprocess.check_output(
        [*git, 'rev-parse', f'refs/tags/{tag}^{{commit}}', commit + '^{tree}'], text=True).splitlines()
    if actual != commit:
        raise ValueError(f'{tag}: 원장과 다른 커밋')
    listing = subprocess.check_output([*git, 'ls-tree', '-rz', commit])
    poms, files = {}, {}
    with subprocess.Popen([*git, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for record in listing.rstrip(b'\0').split(b'\0'):
            header, raw_path = record.split(b'\t', 1)
            path = raw_path.decode()
            match = re.fullmatch(r'(.+)/(src/main/(?:java|resources)/(.+))', path)
            if not match and path != 'pom.xml' and not path.endswith('/pom.xml'):
                continue
            mode, kind, oid = header.split()
            if kind != b'blob' or mode not in (b'100644', b'100755'):
                raise ValueError(f'{tag}: 일반 파일 아님: {path}')
            if not match or oid not in hashes:
                proc.stdin.write(oid + b'\n')
                proc.stdin.flush()
                found, kind, size = proc.stdout.readline().split()
                raw = proc.stdout.read(int(size))
                if found != oid or kind != b'blob' or proc.stdout.read(1) != b'\n':
                    raise ValueError(f'{tag}: Git blob 오류: {path}')
                if not match:
                    poms[path] = raw
                    continue
                hashes[oid] = hashlib.sha256(raw).hexdigest()
            module, relative, name = match.groups()
            sources = files.setdefault(module, {})
            if name in sources:
                raise ValueError(f'{tag}: Git java·resources 경로 중복: {path}')
            sources[name] = (relative, hashes[oid])
        proc.stdin.close()
        if proc.wait():
            raise ValueError(f'{tag}: Git blob 읽기 실패')

    if hashlib.sha256(poms['pom.xml']).hexdigest() != pom_digest:
        raise ValueError(f'{tag}: 루트 POM 불일치')
    modules = {}
    for item in ET.fromstring(poms['pom.xml']).findall('modules/module', phase2.NS):
        module = item.text.strip()
        gav, packaging = rebuild_report.coordinates(ET.fromstring(poms[module + '/pom.xml']))
        if packaging == 'jar':
            if gav in modules or module not in files:
                raise ValueError(f'{tag}: 좌표 중복 또는 소스 누락: {module}')
            modules[gav] = (module, files[module])
    return {'commit': commit, 'tree': tree, 'root_pom_sha256': pom_digest}, modules


def beta_module(sources, pin, trees):
    left, right = (trees[tag][pin.gav][1] for tag in BETAS)
    digest, jar, metadata = read_jar(sources, left.keys() | right.keys())
    if digest != pin.sha256 or sources.stat().st_size != pin.size:
        raise ValueError(f'{pin.relative}: 소스 JAR 원장 불일치')
    reports, matches = {}, []
    for tag in BETAS:
        module, files = trees[tag][pin.gav]
        reports[tag] = {'module': module, **compare_files(files, jar)}
        if reports[tag]['counts']['equal'] == len(files) == len(jar):
            matches.append(tag)
    return {'sources': pin.relative.as_posix(), 'sources_sha256': digest,
            'metadata': metadata, 'tags': reports, 'matches': matches}


def beta_sources(objects, repository):
    from . import cache, phase2

    releases = phase2.ROOT / 'artifacts/releases.csv'
    digests = phase2.releases(releases)
    commits = {r['tag']: r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256'))}
    tags, trees, hashes = {}, {}, {}
    for tag in BETAS:
        tags[tag], trees[tag] = beta_tree(objects, tag, commits[tag], digests[tag], hashes)
    pins = {p.gav: p for p in cache.runtime_pins(phase2.ROOT)
            if p.suffix == cache.SOURCE_JAR and p.gav[2] == '5.1.0'}
    if not pins or any(tree.keys() != pins.keys() for tree in trees.values()):
        raise ValueError('두 Beta의 JAR 모듈과 5.1.0 소스 원장 좌표 불일치')
    totals = {tag: Counter() for tag in BETAS}
    modules = {}
    for gav, pin in sorted(pins.items()):
        report = beta_module(repository / pin.relative, pin, trees)
        modules[':'.join(gav)] = report
        for tag in BETAS:
            totals[tag].update(report['tags'][tag]['counts'])
    return {'tags': tags, 'counts': totals, 'modules': modules}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--module', type=Path, help='Git의 Maven 모듈 디렉터리')
    mode.add_argument('--beta-objects', type=Path, help='두 5.1 Beta 태그를 보관한 로컬 Git 저장소')
    parser.add_argument('--sources', type=Path, required=True, help='로컬 소스 JAR 또는 두 Beta 대조용 Maven 저장소')
    parser.add_argument('--output', type=Path, required=True, help='경로별 대조 결과 JSON')
    args = parser.parse_args(argv)
    try:
        output = args.output.resolve()
        if (output.is_relative_to((args.module or args.beta_objects).resolve())
                or output.is_relative_to(args.sources.resolve())
                or (args.output.exists() and args.output.samefile(args.sources))):
            raise ValueError('입력과 별개의 출력 경로를 지정하세요.')
        if args.beta_objects:
            if args.output.exists():
                raise ValueError('두 Beta 대조에는 새 출력 경로를 지정하세요.')
            result = beta_sources(args.beta_objects, args.sources)
        else:
            result = compare(args.module, args.sources)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x' if args.beta_objects else 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    except (OSError, ValueError, BadZipFile, RuntimeError, EOFError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'소스 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
