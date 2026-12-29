"""고지 본문·제목 버전·저작권 행을 대조하고 선택적으로 Integration 공개판과 비교한다."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import ZipFile

from tools import attribution, integration_origins, notices, pairs, provenance

COPYRIGHT = re.compile(r'\bcopyright\s+(?:\(c\)\s*)?\[?\d{4}|©\s*\d{4}', re.I)
TITLE_VERSION = re.compile(r' ([0-9]+(?:\.[0-9]+){1,2}(?:-egov\.[0-9]+| M[0-9]+)?)(?: \([0-9.]+\))?$')
KINDS = ('license', 'notice', 'copyright', 'notice_copyright')
SUFFIXES = {'binary': '.jar', 'sources': '-sources.jar'}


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


def records(repository):
    for values in attribution.records(repository):
        row = dict(zip(attribution.HEADER, values, strict=True))
        group, artifact, version = values[:3]
        gav = ':'.join(values[:3])
        folder = repository / group.replace('.', '/') / artifact / version
        pair = {'gav': gav, 'evidence_gaps': row['evidence_gaps'], 'component_hints': row['component_hints']}
        for label, suffix in SUFFIXES.items():
            if 'unknown' in (row[f'{label}_license'], row[f'{label}_notice']):
                raise ValueError(f'{gav}: {label} 고지 조사 불가')
            path = folder / f'{artifact}-{version}{suffix}'
            texts = [item.split(':')[:3] for item in row[f'{label}_texts'].split(';') if item]
            pair[label] = {'jar_sha256': row[f'{label}_sha256'], **entries(path, texts, version)}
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
