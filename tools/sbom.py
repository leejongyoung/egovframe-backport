"""Generate separate CycloneDX documents for managed pins and a verification classpath."""

import argparse
import csv
import hashlib
import json
import os
import re
import zipfile
from itertools import zip_longest
from pathlib import Path
from urllib.parse import quote

from .phase2 import CURRENT, EVIDENCE, ROOT, coordinates, evidence, releases, rows


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def hashes(digest):
    return [{'alg': 'SHA-256', 'content': digest}]


def properties(values):
    return [{'name': 'egov:' + key, 'value': value} for key, value in values.items()]


def document(line, kind, phase, provenance, components):
    return {
        '$schema': 'http://cyclonedx.org/schema/bom-1.6.schema.json',
        'bomFormat': 'CycloneDX', 'specVersion': '1.6', 'version': 1,
        'metadata': {
            'lifecycles': [{'phase': phase}],
            'tools': {'components': [{'type': 'application', 'name': 'tools.sbom', 'version': '1.0'}]},
            'properties': properties({'inventory': kind, 'line': line, **provenance}),
        },
        'components': components,
    }


def library(group, name, version, classifier=None):
    purl = f'pkg:maven/{quote(group)}/{quote(name)}@{quote(version)}'
    if classifier:
        purl += '?classifier=' + quote(classifier)
    # Neither a dependencyManagement pin nor a test JAR is a production requirement.
    return {'type': 'library', 'group': group, 'name': name, 'version': version,
            'scope': 'excluded', 'bom-ref': purl, 'purl': purl}


def managed_library(key, jar, pom):
    component = library(*key)
    attrs, refs = {}, []
    if jar:
        attrs['jar:status'] = jar['status']
        if jar['status'] == 'found':
            component['hashes'] = hashes(jar['sha256'])
            attrs['jar:bytes'] = jar['bytes']
            refs.append({'type': 'distribution', 'url': jar['url']})
        else:
            attrs['jar:lookup'] = jar['url']
    if pom:
        attrs['pom:status'] = pom['status']
        if pom['status'] == 'found':
            refs.append({'type': 'build-meta', 'url': pom['url'], 'hashes': hashes(pom['sha256'])})
            if pom['scm']:
                attrs['pom:scm'] = pom['scm']
            for name, url in zip_longest(pom['license'].split(';'), pom['license_url'].split(';')):
                if url:
                    refs.append({'type': 'license', 'url': url})
                if name:
                    declared = {'name': name, 'acknowledgement': 'declared'}
                    if url:
                        declared['url'] = url
                    component.setdefault('licenses', []).append({'license': declared})
        else:
            attrs['pom:lookup'] = pom['url']
    if refs:
        component['externalReferences'] = refs
    if attrs:
        component['properties'] = properties(attrs)
    return component


def managed(root):
    releases_file = 'artifacts/releases.csv'
    pins_file = 'artifacts/coordinates.csv'
    files = [releases_file, pins_file]
    releases = {r['tag']: r for r in rows(root / releases_file, ('tag', 'commit', 'sha256'))}
    pins = coordinates(root / pins_file, releases)
    ledgers = {}
    for suffix in ('.jar', '.pom'):
        filename, _ = EVIDENCE[suffix]
        if (root / filename).exists():
            files.append(filename)
            ledgers[suffix] = evidence(root, suffix, pins)
        else:
            ledgers[suffix] = {}
    inputs = {f'input:{name}:sha256': sha256(root / name) for name in files}
    keys = sorted(key for key in pins if not key[1].endswith('-bom'))
    for line, tag in CURRENT.items():
        release = releases[tag]
        provenance = {'tag': tag, 'runtime:commit': release['commit'],
                      'runtime:pom:sha256': release['sha256'], **inputs}
        components = [managed_library(key, ledgers['.jar'].get(key), ledgers['.pom'].get(key))
                      for key in keys if tag in pins[key]]
        yield line, document(line, 'managed', 'pre-build', provenance, components)


def pinned_jars(line):
    tags = releases(ROOT / 'artifacts/releases.csv')
    pins = coordinates(ROOT / 'artifacts/coordinates.csv', tags)
    jars = evidence(ROOT, '.jar', pins)
    return {(g, a): (v, jars[g, a, v]['sha256']) for (g, a, v), assigned in pins.items()
            if CURRENT[line] in assigned and not a.endswith('-bom')}


def resolved(line, classpath, repository):
    repo = repository.resolve(strict=True)
    paths = set()
    for row in classpath.read_text(encoding='utf-8').splitlines():
        for entry in row.split(os.pathsep):
            path = Path(entry)
            if not path.is_absolute():
                raise ValueError('Maven JAR 절대 경로가 필요합니다.')
            target = path.resolve(strict=True)
            if not target.is_relative_to(repo):
                raise ValueError('지정한 Maven 저장소 안의 JAR이 아닙니다.')
            parts = target.relative_to(repo).parts
            if path.parts[-len(parts):] != parts:
                raise ValueError('링크 대상의 Maven 좌표가 다릅니다.')
            paths.add(target)
    if not paths:
        raise ValueError('검증 클래스 경로가 비어 있습니다.')

    expected = pinned_jars(line)
    components = []
    for path in sorted(paths):
        parts = path.relative_to(repo).parts
        if len(parts) < 4 or not all(re.fullmatch(r'[\w-]+', part) for part in parts[:-3]):
            raise ValueError('Maven 그룹 경로가 아닙니다.')
        name, version, filename = parts[-3:]
        match = re.fullmatch(re.escape(f'{name}-{version}') + r'(?:-([\w.+-]+))?\.jar', filename)
        if (not match or not all(re.fullmatch(r'[\w.+-]+', p) for p in (name, version))
                or not zipfile.is_zipfile(path)):
            raise ValueError('Maven 좌표와 일치하는 JAR 파일이 필요합니다.')
        group = '.'.join(parts[:-3])
        digest = sha256(path)
        pin = expected.get((group, name))
        if pin or '-egov.' in version:
            if not pin or pin[0] != version or match[1]:
                raise ValueError(f'{line}: 관리 좌표와 다른 JAR: {filename}')
            if pin[1] != digest:
                raise ValueError(f'{line}: JAR SHA-256 불일치: {filename}')
        component = library(group, name, version, match[1])
        component['hashes'] = hashes(digest)
        components.append(component)
    return document(line, 'verification-resolved', 'build', {}, components)


def save(directory, name, bom):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / name).open('w', encoding='utf-8', newline='\n') as stream:
        json.dump(bom, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(f"{name}: 모듈 {len(bom['components'])}개")


def main():
    parser = argparse.ArgumentParser(description='관리 목록 또는 검증 클래스 경로를 CycloneDX JSON으로 기록')
    parser.add_argument('--output', type=Path, required=True, help='출력 디렉터리')
    parser.add_argument('--resolved', type=Path, help='Maven 검증 클래스 경로 파일')
    parser.add_argument('--repository', type=Path, help='로컬 Maven 저장소 루트')
    parser.add_argument('--line', choices=CURRENT, help='검증 계열')
    args = parser.parse_args()
    options = (args.resolved, args.repository, args.line)
    if any(options) and not all(options):
        parser.error('--resolved, --repository, --line은 함께 지정하세요.')
    try:
        if args.resolved:
            bom = resolved(args.line, args.resolved, args.repository)
            save(args.output, f'verification-resolved-{args.line}.cdx.json', bom)
        else:
            for line, bom in managed(ROOT):
                save(args.output, f'managed-{line}.cdx.json', bom)
    except OSError as exc:
        parser.error(exc.strerror)
    except (ValueError, csv.Error, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
