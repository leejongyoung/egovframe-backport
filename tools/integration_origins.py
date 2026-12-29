"""Spring Integration 공개판과 센터판의 관리 목록·소스 파일·클래스를 대조한다."""

import argparse
import csv
import hashlib
from collections import Counter
from http.client import HTTPException
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from . import cache, pairs, phase2, provenance, reproducibility, sources
from .checksums import jar_path
from .jar_compare import check_entry
from .sync import NoRedirect

GROUP = 'org.springframework.integration'
BOM = 'spring-integration-bom'
CENTRAL = 'https://repo.maven.apache.org/maven2/'
# 공개판별 BOM과 각 모듈의 소스·기본 JAR에 대한 sha256sum 형식 목록의 SHA-256.
PUBLIC = {
    '5.5.20': '06ec56c4aa08139f8b7468aa2c1b9f06fffd941e3dac313f52cd868a2b8ace16',
    '6.5.10': 'e2f2687c7caee6a09372abb7e30aba55a88e46e8e9d6c66f1f0b8aeee32a5e16',
}
SUFFIXES = {'sources': '-sources.jar', 'classes': '.jar'}


def relative(name, version, suffix):
    jar = jar_path(GROUP, name, version)
    return jar.with_name(jar.stem + suffix)


def public_files(central, version, names, opener):
    paths = [relative(BOM, version, '.pom')]
    paths.extend(relative(name, version, suffix) for name in names for suffix in SUFFIXES.values())
    hashes = {}
    digest = hashlib.sha256()
    for path in sorted(paths, key=Path.as_posix):
        target = central / path
        if opener:
            target.parent.mkdir(parents=True, exist_ok=True)
            url = CENTRAL + path.as_posix()
            limit = cache.MAX_POM if path.suffix == '.pom' else cache.MAX_JAR
            with cache.open_remote(opener, Request(url)) as response, target.open('xb') as out:
                if response.status != 200 or response.url != url:
                    raise ValueError(f'{path}: Maven Central 응답 오류')
                while block := response.read(cache.CHUNK):
                    if out.tell() + len(block) > limit:
                        raise ValueError(f'{path}: 크기 제한 초과')
                    out.write(block)
        with target.open('rb') as stream:
            hashes[path] = hashlib.file_digest(stream, 'sha256').hexdigest()
        digest.update(f'{hashes[path]}  {path.as_posix()}\n'.encode())
    if digest.hexdigest() != PUBLIC[version]:
        raise ValueError(f'{version}: 공개판 파일 목록 SHA-256 불일치')
    return hashes


def check_bom(project, version, names):
    fields = ('groupId', 'artifactId', 'version')
    if (tuple(project.findtext(k, '', phase2.NS) for k in (*fields, 'packaging'))
            != (GROUP, BOM, version, 'pom')):
        raise ValueError(f'{version}: BOM 식별자 불일치')
    managed = project.findall('dependencyManagement/dependencies/dependency', phase2.NS)
    actual = [tuple(dep.findtext(k, '', phase2.NS) for k in fields) for dep in managed]
    if not actual or sorted(actual) != sorted((GROUP, name, version) for name in names):
        raise ValueError(f'{version}: BOM 관리 좌표 누락·중복 또는 버전 불일치')


def contents(path, expected, version, kind, summary):
    files = {}
    extensions = sources.SOURCE if kind == 'sources' else ('.class',)
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError(f'{path.name}: SHA-256 불일치')
        stream.seek(0)
        with ZipFile(stream) as archive:
            if kind == 'classes':
                manifest = reproducibility.manifest(archive)
                if manifest.get('implementation-version') != version:
                    raise ValueError(f'{path.name}: JAR 버전 불일치')
                summary['created_by'][manifest.get('created-by', 'not-declared')] += 1
            for entry in archive.infolist():
                name = entry.filename
                if not name.endswith(extensions):
                    continue
                check_entry(entry)
                if name in files:
                    raise ValueError(f'{path.name}: 중복 항목 {name}')
                with archive.open(entry) as member:
                    head = member.read(8)
                    if kind == 'classes':
                        if len(head) != 8 or head[:4] != b'\xca\xfe\xba\xbe':
                            raise ValueError(f'{path.name}: 클래스 헤더 오류')
                        summary['class_major'][str(int.from_bytes(head[6:]))] += 1
                    digest = hashlib.sha256(head)
                    files[name] = hashlib.file_digest(member, lambda: digest).digest()
    if not files:
        raise ValueError(f'{path.name}: {kind} 항목 누락')
    return files


def compare(left, right):
    common = left.keys() & right.keys()
    equal = sum(left[name] == right[name] for name in common)
    return {'equal': equal, 'changed': len(common) - equal,
            'reference_only': len(left) - len(common), 'center_only': len(right) - len(common),
            'equal_module': int(equal == len(left) == len(right))}


def report(repository, central, opener=None):
    _, pins, tables = provenance.checked_tables(phase2.ROOT)
    releases, comparisons = {}, []
    managed = {}
    for (group, name, version), tags in pins.items():
        if group == GROUP and name != BOM:
            if tags != pins[GROUP, BOM, version]:
                raise ValueError(f'{name}: BOM과 관리 태그 불일치')
            managed.setdefault(version, set()).add(name)
    if managed.keys() != {f'{v}-egov.{n}' for v in PUBLIC for n in (1, 2)}:
        raise ValueError('공개판 대조 대상 버전 불일치')
    for public in PUBLIC:
        versions = (public, f'{public}-egov.1', f'{public}-egov.2')
        if managed[versions[1]] != managed[versions[2]]:
            raise ValueError(f'{public}: 센터판 간 관리 모듈 불일치')
        names = sorted(managed[versions[1]])
        hashes = public_files(central, public, names, opener)
        for version in versions:
            if version == public:
                root, base, tags = central, CENTRAL, []
            else:
                root, base = repository, phase2.MAVEN
                tags = sorted(pins[GROUP, BOM, version])
                hashes[relative(BOM, version, '.pom')] = tables['.pom'][GROUP, BOM, version]['sha256']
                for name in names:
                    for suffix in SUFFIXES.values():
                        hashes[relative(name, version, suffix)] = tables[suffix][GROUP, name, version]['sha256']
            bom = relative(BOM, version, '.pom')
            check_bom(phase2.checked_xml(root / bom, hashes[bom]), version, names)
            releases[version] = {'tags': tags, 'created_by': Counter(), 'class_major': Counter(),
                                 'sha256': {base + p.as_posix(): h for p, h in hashes.items()
                                            if p.parent.name == version}}
        pairs_by_version = {}
        for left, right in combinations(versions, 2):
            result = {'reference': left, 'center': right, 'modules': {},
                      'sources': Counter(), 'classes': Counter(), 'same_sources_different_classes': []}
            comparisons.append(result)
            pairs_by_version[left, right] = result
        for name in names:
            for kind, suffix in SUFFIXES.items():
                files, jars = {}, {}
                for version in versions:
                    path = relative(name, version, suffix)
                    jars[version] = hashes[path]
                    root = central if version == public else repository
                    files[version] = contents(root / path, hashes[path], version, kind, releases[version])
                for (left, right), result in pairs_by_version.items():
                    diff = compare(files[left], files[right])
                    diff['equal_jar'] = int(jars[left] == jars[right])
                    result[kind].update(diff)
                    result['modules'].setdefault(name, {})[kind] = diff
            for result in pairs_by_version.values():
                module = result['modules'][name]
                if module['sources']['equal_module'] and not module['classes']['equal_module']:
                    result['same_sources_different_classes'].append(name)
    return {'group': GROUP, 'releases': releases, 'comparisons': comparisons}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True, help='센터 Maven 캐시')
    parser.add_argument('--central', type=Path, required=True, help='Maven Central 비교 캐시')
    parser.add_argument('--fetch-central', action='store_true', help='새 build/ 하위 폴더에 공개판 받기')
    parser.add_argument('--output', type=Path, required=True, help='build/ 아래 대조 결과 JSON')
    args = parser.parse_args(argv)
    try:
        central, repository = args.central.resolve(), args.repository.resolve()
        if any(args.output.resolve().is_relative_to(root) for root in (central, repository)):
            raise ValueError('입력 캐시 밖에 출력하세요.')
        if args.fetch_central:
            if (central.exists() or not central.is_relative_to(phase2.ROOT / 'build')
                    or central.is_relative_to(repository)):
                raise ValueError('공개판을 받을 별도의 새 build/ 하위 폴더를 지정하세요.')
            central.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=central.parent) as tmp:
                stage = Path(tmp) / 'central'
                data = report(repository, stage, build_opener(NoRedirect))
                stage.rename(central)
        else:
            data = report(repository, central)
        provenance.save(args.output, data)
    except (ValueError, OSError, HTTPException, ET.ParseError, KeyError, csv.Error, *pairs.ZIP_ERRORS) as exc:
        parser.exit(1, f'Integration 대조 실패: {exc}\n')
    for item in data['comparisons']:
        print(f"{item['reference']} → {item['center']}: {len(item['modules'])}개 중 "
              f"소스 일치 {item['sources']['equal_module']}개 · 클래스 일치 {item['classes']['equal_module']}개")


if __name__ == '__main__':
    main()
