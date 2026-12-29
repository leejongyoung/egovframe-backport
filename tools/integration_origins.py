"""Spring Integration 공개판과 센터판의 관리 목록·소스 파일·클래스를 대조한다."""

import argparse
import csv
import hashlib
import os
from collections import Counter
from http.client import HTTPException
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from . import cache, pairs, phase2, provenance, reproducibility, sources
from . import classpath_parity, matrix, sbom, sbom_diff, verification_summary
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


def check_paths(folder, run, versions):
    paths = (folder / classpath_parity.CLASSPATH).read_text(encoding='utf-8').splitlines()
    paths = [entry for line in paths for entry in line.split(os.pathsep)]
    xml = ET.parse(folder / f'TEST-{matrix.PACKAGE}IntegrationTest.xml').getroot()
    if xml.get('name') != matrix.PACKAGE + 'IntegrationTest':
        raise ValueError(f'{run.directory}: IntegrationTest XML 불일치')
    if any((Path(entry).parts[-6:-5] == ('files-2.1',)) != (run.tool == 'Gradle') for entry in paths):
        raise ValueError(f'{run.directory}: {run.tool} 캐시 경로 불일치')
    if run.tool == 'Gradle':
        return
    for key in (*versions, 'java.class.path', 'surefire.test.class.path'):
        props = xml.findall(f"properties/property[@name='{key}']")
        if len(props) != 1 or not (value := props[0].get('value')):
            raise ValueError(f'{run.directory}: {key} 누락 또는 중복')
        if key in versions:
            if value != versions[key]:
                raise ValueError(f'{run.directory}: {key} 버전 불일치')
        else:
            entries = [entry for entry in value.split(os.pathsep) if entry]
            classes = [Path(entry) for entry in entries[:2]]
            if (len(classes) != 2 or classes[0].parts[-2:] != ('target', 'test-classes')
                    or classes[1] != classes[0].with_name('classes')
                    or (classes[0].parent.parent != verification_summary.PROJECT
                        and classes[0].parent.parent.parent.resolve() != folder.parent.resolve())
                    or sorted(entries[2:]) != sorted(paths)):
                raise ValueError(f'{run.directory}: {key} 시험 경로 불일치')


def selected_files(source, runs, suites):
    expected = {run.directory: {classpath_parity.CLASSPATH, *(f'TEST-{matrix.PACKAGE}{s}.xml' for s in suites)}
                for run in runs}
    expected['sbom'] = {name for line in phase2.CURRENT
                        for name in (f'receipt-{line}.json', f'verification-resolved-{line}.cdx.json')}
    ancillary = {'settings.xml', 'summary.md', 'matrix.md'}
    ancillary.update(f'{kind}-{run.profile}' for run in runs for kind in ('tomcat', 'database', 'sample'))
    if source.is_symlink() or any(p.is_symlink() or p.name not in expected and p.name not in ancillary
                                 for p in source.iterdir()):
        raise ValueError('시험 실행 루트에 다른 입력 또는 링크')
    hashes = {}
    for directory, names in expected.items():
        folder = source / directory
        if folder.is_symlink() or {p.name for p in folder.iterdir()} != names:
            raise ValueError(f'{directory}: 시험 입력 누락·추가 또는 링크')
        for name in names:
            path = folder / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f'{directory}/{name}: 원본 파일 필요')
            hashes[f'{directory}/{name}'] = sbom.sha256(path)
    return hashes


def coverage(source, rebuild, lock, pins, tables):
    from . import candidate

    suites = verification_summary.inventory(verification_summary.PROJECT)
    runs = classpath_parity.plan()
    evidence = selected_files(source, runs, suites)
    _, matched, inventories = classpath_parity.report(source, runs)
    if not matched:
        raise ValueError('Maven·Gradle 시험 경로 불일치')
    runtime = candidate.rebuilds(rebuild, lock, phase2.ROOT)
    lines = {}
    for line, tag in phase2.CURRENT.items():
        bom = source / 'sbom' / f'verification-resolved-{line}.cdx.json'
        receipt = provenance.receipt(phase2.ROOT, line, bom)
        provenance.verify(source / 'sbom' / f'receipt-{line}.json', receipt)
        expected = {(group, name): (version, tables['.jar'][group, name, version]['sha256'])
                    for (group, name, version), tags in pins.items() if tag in tags
                    and (group, name) in ((GROUP, 'spring-integration-core'), ('org.springframework', 'spring-messaging'))}
        versions = {'egov.integration': expected[GROUP, 'spring-integration-core'][0],
                    'egov.framework': expected['org.springframework', 'spring-messaging'][0]}
        observed = {}
        for run in runs:
            if run.line != line:
                continue
            inventory = inventories[run.directory]
            selected = {key: item for key, item in inventory.items()
                        if key[0] == GROUP or key[:2] in expected or key[0].startswith('org.egovframe.')}
            if selected != expected:
                raise ValueError(f'{run.directory}: 센터 Integration·Messaging 외 시험 모듈 또는 해시 불일치')
            if run.scope == 'baseline' and not classpath_parity.baseline_matches(inventory, line, sbom_diff.load(bom)):
                raise ValueError(f'{run.directory}: 시험 경로와 SBOM 불일치')
            run.collect(source)
            if not verification_summary.test_row(run, suites)[1]:
                raise ValueError(f'{run.directory}: 공통 시험 목록·결과·JVM 불일치')
            check_paths(source / run.directory, run, versions)
            observed[run.directory] = {'java': next(iter(run.versions)), 'jars': len(inventory),
                                       'integration_tests': len(suites['IntegrationTest'])}
        totals, blocked = runtime[tag]
        lines[line] = {'tag': tag, 'test_classpath': observed,
                       'center_jars': {':'.join((*key, version)): digest for key, (version, digest) in expected.items()},
                       'integration_managed': sum(group == GROUP and name != BOM and tag in tags
                                                  for (group, name, _), tags in pins.items()),
                       'runtime_rebuild': {'summary': totals, 'blocked': blocked}}
    return {'run': source.resolve().name, 'input_sha256': evidence, 'rebuild_sha256': sbom.sha256(rebuild),
            'snapshot_sha256': lock['snapshot_sha256'], 'lines': lines, 'release': 'HOLD'}


def report(repository, central, opener=None, *, source=None, rebuild=None):
    lock, pins, tables = provenance.checked_tables(phase2.ROOT)
    if (source is None) != (rebuild is None):
        raise ValueError('--input과 --rebuild를 함께 지정하세요.')
    data = {} if source is None else {'coverage': coverage(source, rebuild, lock, pins, tables)}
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
    return {'group': GROUP, 'releases': releases, 'comparisons': comparisons, **data}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True, help='센터 Maven 캐시')
    parser.add_argument('--central', type=Path, required=True, help='Maven Central 비교 캐시')
    parser.add_argument('--fetch-central', action='store_true', help='새 build/ 하위 폴더에 공개판 받기')
    parser.add_argument('--input', type=Path, help='보관한 공통 시험 한 실행')
    parser.add_argument('--rebuild', type=Path, help='두 실행환경의 원본 재빌드 대조 JSON')
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--output', type=Path, help='build/ 아래 대조 결과 JSON')
    target.add_argument('--verify', type=Path, help='기존 대조 결과 JSON 재검증')
    args = parser.parse_args(argv)
    try:
        central, repository = args.central.resolve(), args.repository.resolve()
        if args.output and (any(args.output.resolve().is_relative_to(root) for root in (central, repository))
                            or args.input and args.output.resolve().is_relative_to(args.input.resolve())
                            or args.rebuild and args.output.resolve() == args.rebuild.resolve()):
            raise ValueError('입력과 다른 경로에 출력하세요.')
        if args.fetch_central and (args.input or args.rebuild or args.verify):
            raise ValueError('시험 대조·재검증은 오프라인에서만 가능합니다.')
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
            data = report(repository, central, source=args.input, rebuild=args.rebuild)
        if args.verify:
            provenance.verify(args.verify, data)
        else:
            provenance.save(args.output, data)
        if 'coverage' in data:
            for line, row in data['coverage']['lines'].items():
                print(f"{line}: 공통 시험 {len(row['test_classpath'])}개 조합 · "
                      f"실행환경 재빌드 차단 {len(row['runtime_rebuild']['blocked'])}개 · 배포 HOLD")
    except (ValueError, OSError, HTTPException, ET.ParseError, KeyError, TypeError, csv.Error, *pairs.ZIP_ERRORS) as exc:
        parser.exit(1, f'Integration 대조 실패: {exc}\n')
    for item in data['comparisons']:
        print(f"{item['reference']} → {item['center']}: {len(item['modules'])}개 중 "
              f"소스 일치 {item['sources']['equal_module']}개 · 클래스 일치 {item['classes']['equal_module']}개")


if __name__ == '__main__':
    main()
