"""센터 클래스의 SourceFile과 소스 경로, 배포 형태별 고지·저작권 행을 대조한다."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import ZipFile

from tools import attribution, integration_origins, jar_compare, notices, pairs, phase2, provenance, sources
from tools.validation_delta import Reader

COPYRIGHT = re.compile(r'\bcopyright\s+(?:\(c\)\s*)?\[?\d{4}|©\s*\d{4}', re.I)
TITLE_VERSION = re.compile(r' ([0-9]+(?:\.[0-9]+){1,2}(?:-egov\.[0-9]+| M[0-9]+)?)(?: \([0-9.]+\))?$')
KINDS = ('license', 'notice', 'copyright', 'notice_copyright')
SUFFIXES = {'binary': '.jar', 'sources': '-sources.jar'}
VERSIONED = re.compile(r'^META-INF/versions/[0-9]+/')
# JVMS §4.4. Utf8은 가변 길이, Long·Double은 두 슬롯을 점유한다.
POOL_SIZE = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4, 12: 4,
             15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def title_evidence(text, version, sha):
    """첫 행의 실제 버전만 대조한다. 별도 비교용 해시에서도 다른 차이는 보존한다."""
    end = text.find('\n')
    match = TITLE_VERSION.search(text, 0, len(text) if end < 0 else end)
    base = version.partition('-egov.')[0]
    observed = match[1] if match else ''
    if not observed:
        check = 'unparsed'
    elif observed == version:
        check = 'exact'
        if base != version:
            sha = digest((text[:match.start(1)] + base + text[match.end(1):]).encode())
    elif observed == base:
        check = 'base'
    else:
        check = 'conflict'
    return {'title_version': observed, 'version_check': check, 'base_title_sha256': sha}


def entries(path, texts, version):
    result = {'license': [], 'notice': [], 'copyright': []}
    if not texts:
        return result
    with ZipFile(path) as jar:
        for kind, name, expected in texts:
            with jar.open(name) as stream:
                raw = stream.read(notices.MAX_TEXT + 1)
            if len(raw) > notices.MAX_TEXT or digest(raw) != expected:
                raise ValueError(f'{path.name}: {name} 본문 SHA-256 또는 크기 불일치')
            text = raw.decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')
            sha = digest(text.encode()) if raw.startswith(b'\xef\xbb\xbf') or b'\r' in raw else expected
            body = {'path': name, 'raw_sha256': expected, 'sha256': sha}
            if kind == 'notice':
                body.update(title_evidence(text, version, body['sha256']))
            result[kind].append(body)
            for number, line in enumerate(text.splitlines(), 1):
                if COPYRIGHT.search(line):
                    result['copyright'].append({'kind': kind, 'path': name, 'line': number,
                                                'sha256': digest(line.encode())})
    return result


def materials(archive, kind):
    if kind == 'notice_copyright':
        return [line for line in archive['copyright'] if line['kind'] == 'notice']
    return archive[kind]


def difference(expected, observed, key='sha256'):
    if not expected:
        return 'additional' if observed else 'absent'
    if not observed:
        return 'missing'
    left, right = (Counter(item[key] for item in side) for side in (expected, observed))
    if left == right:
        return 'equal'
    if left > right:
        return 'missing'
    if right > left:
        return 'additional'
    return 'conflict'


def compare(binary, sources):
    status = difference(binary, sources)
    if status == 'missing':
        return 'binary-extra' if sources else 'binary-only'
    if status == 'additional':
        return 'sources-extra' if binary else 'sources-only'
    return status


def compare_public(public, center):
    result = {kind: difference(materials(public, kind), materials(center, kind)) for kind in KINDS}
    if result['notice'] == 'conflict':
        aligned = difference(public['notice'], center['notice'], 'base_title_sha256')
        result['notice'] = 'title-version-only' if aligned == 'equal' else aligned
    return result


def source_file(data):
    """클래스 수준 SourceFile만 읽는다. 상수 풀의 파일명이나 클래스명에서 추측하지 않는다."""
    reader = Reader(memoryview(data))
    if reader.take(4) != b'\xca\xfe\xba\xbe':
        raise ValueError('클래스 헤더 오류')
    reader.take(4)  # minor, major
    count = reader.number()
    strings = {}
    index = 1
    while index < count:
        tag = reader.number(1)
        if tag == 1:
            strings[index] = reader.take(reader.number())
        elif tag in POOL_SIZE:
            reader.take(POOL_SIZE[tag])
        else:
            raise ValueError(f'지원하지 않는 상수 풀 태그: {tag}')
        index += 2 if tag in (5, 6) else 1
    if index != count:
        raise ValueError('상수 풀 슬롯 수 불일치')

    def utf8():
        index = reader.number()
        if index not in strings:
            raise ValueError('클래스 문자열 참조 오류')
        return strings[index]

    reader.take(6)  # flags, this_class, super_class
    reader.take(2 * reader.number())  # interfaces
    for _ in ('fields', 'methods'):
        for _ in range(reader.number()):
            reader.take(6)
            for _ in range(reader.number()):
                reader.take(2)
                reader.take(reader.number(4))
    source = None
    for _ in range(reader.number()):
        name, size = utf8(), reader.number(4)
        if name != b'SourceFile':
            reader.take(size)
            continue
        if source is not None or size != 2:
            raise ValueError('SourceFile 중복 또는 길이 오류')
        source = bytes(utf8()).decode('utf-8')
        if not source.isprintable() or source in ('', '.', '..') or '/' in source or '\\' in source:
            raise ValueError('SourceFile 파일명 오류')
    reader.end()
    return source


def code_entries(jar, suffixes):
    if len(jar.infolist()) > jar_compare.MAX_ENTRIES:
        raise ValueError('JAR 항목 수 제한 초과')
    seen = set()
    size = 0
    for item in jar.infolist():
        if not item.filename.endswith(suffixes):
            continue
        jar_compare.check_entry(item)
        size += item.file_size
        if not item.file_size or item.filename in seen or size > jar_compare.MAX_TOTAL:
            raise ValueError(f'{item.filename}: 빈 항목·중복 또는 JAR 크기 제한 초과')
        seen.add(item.filename)
        yield item
    if not seen:
        raise ValueError(f'{jar.filename}: 대조할 코드 항목 미발견')


def correspondence(binary, source_jar):
    """같은 GAV에서만 경로를 연결하고, 루트와 다중 릴리스의 근거를 섞지 않는다."""
    paths = {item.filename for item in code_entries(source_jar, sources.SOURCE)}
    referenced = set()
    unlocated, versioned, undeclared = {}, {}, []
    linked = 0
    for item in code_entries(binary, '.class'):
        name = item.filename
        try:
            source = source_file(binary.read(item))
        except ValueError as exc:
            raise ValueError(f'{binary.filename}: {name}: {exc}') from exc
        if source is None:
            undeclared.append(name)
            continue
        folder, sep, _ = name.rpartition('/')
        expected = folder + sep + source
        if expected in paths:
            linked += 1
            referenced.add(expected)
        elif (prefix := VERSIONED.match(name)) and expected[prefix.end():] in paths:
            versioned[name] = expected[prefix.end():]
        else:
            unlocated[name] = expected
    return {'linked_classes': linked, 'referenced_sources': len(referenced),
            'unlocated': unlocated, 'unlocated_source_paths': len(set(unlocated.values())),
            'versioned_root_only': versioned,
            'no_source_file': sorted(undeclared), 'unreferenced': sorted(paths - referenced)}


def records(repository):
    _, tags, _ = provenance.check(phase2.ROOT)
    for values in attribution.records(repository):
        row = dict(zip(attribution.HEADER, values, strict=True))
        group, artifact, version = values[:3]
        gav = ':'.join(values[:3])
        folder = repository / group.replace('.', '/') / artifact / version
        if row['pom_evidence'] == 'unknown':
            raise ValueError(f'{gav}: POM 조사 불가')
        pair = {'gav': gav, 'tags': sorted(tags[values[:3]]), 'pom_sha256': row['pom_sha256'],
                'evidence_gaps': row['evidence_gaps'], 'component_hints': row['component_hints']}
        paths = {}
        for label, suffix in SUFFIXES.items():
            if 'unknown' in (row[f'{label}_license'], row[f'{label}_notice']):
                raise ValueError(f'{gav}: {label} 고지 조사 불가')
            path = paths[label] = folder / f'{artifact}-{version}{suffix}'
            texts = [item.split(':')[:3] for item in row[f'{label}_texts'].split(';') if item]
            pair[label] = {'jar_sha256': row[f'{label}_sha256'], **entries(path, texts, version)}
        with ZipFile(paths['binary']) as binary, ZipFile(paths['sources']) as source_jar:
            pair['correspondence'] = correspondence(binary, source_jar)
        pair['comparison'] = {kind: compare(materials(pair['binary'], kind), materials(pair['sources'], kind))
                              for kind in KINDS}
        yield pair


def public_archive(path, sha, version):
    texts = []
    for kind, status, name, expected, *_ in notices.audit(path, {'status': 'found', 'sha256': sha}):
        if status == 'unknown':
            raise ValueError(f'{path.name}: 공개판 고지 조사 불가')
        if status == 'present':
            texts.append((kind, name, expected))
    return {'jar_sha256': sha, **entries(path, texts, version)}


def integration(central, rows):
    group = integration_origins.GROUP
    managed = {version: {} for version in integration_origins.PUBLIC}
    for row in rows:
        current, name, version = row['gav'].split(':')
        if current == group:
            base = version.partition('-egov.')[0]
            managed[base].setdefault(name, []).append(row)

    public = {}
    summary = {side: {kind: Counter() for kind in KINDS} for side in SUFFIXES}
    for version, modules in managed.items():
        hashes = integration_origins.public_files(central, version, modules, opener=None)
        for name, centers in modules.items():
            gav = f'{group}:{name}:{version}'
            reference = public[gav] = {}
            for side, suffix in SUFFIXES.items():
                path = integration_origins.relative(name, version, suffix)
                reference[side] = public_archive(central / path, hashes[path], version)
            for row in centers:
                check = row['integration'] = {'public_gav': gav}
                for side in SUFFIXES:
                    check[side] = compare_public(reference[side], row[side])
                    for kind, status in check[side].items():
                        summary[side][kind][status] += 1
    return {'public': public, 'summary': summary}


def follow_up(row):
    """공급자에게 요청할 근거를 배포 형태별로 나눈다. 서로 대체하거나 차감하지 않는다."""
    gaps = row['evidence_gaps'].split(';')
    for side in SUFFIXES:
        archive = row[side]
        if not archive['license'] or f'{side}-license:check-apache-text' in gaps:
            yield f'{side}:locate-main-license'
        if not archive['notice']:
            yield f'{side}:locate-notice'
        elif any(body['version_check'] != 'exact' for body in archive['notice']):
            yield f'{side}:verify-title'
        if 'integration' in row:
            check = row['integration'][side]
            if (check['notice'] not in ('absent', 'equal', 'title-version-only')
                    or check['notice_copyright'] not in ('absent', 'equal')):
                yield f'{side}:reconcile-public-notice'
    links = row['correspondence']
    if links['unlocated']:
        yield 'binary:trace-source'
    if links['no_source_file']:
        yield 'binary:identify-source-file'
    if links['versioned_root_only']:
        yield 'binary:trace-release-source'
    package_info = sum(name.rsplit('/', 1)[-1] == 'package-info.java' for name in links['unreferenced'])
    if package_info:
        yield 'sources:verify-package-info'
    if len(links['unreferenced']) > package_info:
        yield 'sources:verify-build-inputs'


def report(repository, central=None):
    rows = list(records(repository))
    summary = {kind: Counter(row['comparison'][kind] for row in rows) for kind in KINDS}
    titles = {side: Counter() for side in SUFFIXES}
    for row in rows:
        for side in SUFFIXES:
            bodies = row[side]['notice']
            if not bodies:
                titles[side]['absent'] += 1
            else:
                titles[side].update(body['version_check'] for body in bodies)
    result = {'summary': summary, 'title_versions': titles, 'pairs': rows}
    if central is not None:
        result['integration'] = integration(central, rows)
    counts, requests = Counter(), Counter()
    for row in rows:
        row['follow_up'] = list(follow_up(row))
        requests.update(row['follow_up'])
        for key, value in row['correspondence'].items():
            counts[key] += value if isinstance(value, int) else len(value)
    result['correspondence'] = counts
    result['follow_up'] = requests
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--central', type=Path, help='Spring Integration 공개판 비교 캐시(오프라인)')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        target = args.output.resolve()
        if any(target.is_relative_to(path.resolve()) for path in (args.repository, args.central) if path):
            raise ValueError('입력 캐시 밖에 출력하세요.')
        provenance.save(args.output, report(args.repository, args.central))
    except (OSError, ValueError, KeyError, csv.Error, ParseError, *pairs.ZIP_ERRORS) as exc:
        parser.exit(1, f'고지 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
