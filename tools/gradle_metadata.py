"""센터의 Spring Security Gradle 모듈 메타데이터를 잠긴 배포 원장과 대조한다."""

import argparse
import csv
import http.client
import json
import re
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

from . import phase2, provenance

GROUP = 'org.springframework.security'
BOM = 'spring-security-bom'
# 공개 태그의 래퍼와 센터의 JVM 속성 기준은 upstream/security.md 참조.
BASELINES = {'5.8.16': ('7.5.1', 8), '6.5.11': ('8.14.5', 17)}
LIMIT = 256 * 1024
JAVA = {'apiElements': 'java-api', 'runtimeElements': 'java-runtime'}
FIXTURES = {'testFixturesApiElements': 'java-api', 'testFixturesRuntimeElements': 'java-runtime'}
DOCS = {'sourcesElements': 'sources', 'javadocElements': 'javadoc'}


def bounded(stream):
    raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('메타데이터 크기 한도 초과')
    return raw


def fetch(directory, urls):
    directory = directory.resolve()
    if phase2.ROOT / 'build' not in directory.parents:
        raise ValueError('저장 위치는 저장소 build/ 아래의 새 디렉터리여야 합니다.')
    directory.mkdir(parents=True)
    with closing(http.client.HTTPSConnection(urlsplit(phase2.MAVEN).hostname, timeout=8)) as conn:
        for url in urls:
            path = urlsplit(url).path
            conn.request('GET', path, headers={'User-Agent': 'egovframe-backport/gradle-metadata'})
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f'{url}: HTTP {response.status}')
                raw = bounded(response)
            with (directory / Path(path).name).open('xb') as output:
                output.write(raw)


def check_platform(variant, members):
    constraints = variant['dependencyConstraints']
    if (variant['attributes']['org.gradle.category'] != 'platform' or variant.get('files')
            or len(constraints) != len(members)):
        raise ValueError(f"{variant['name']}: BOM 형식 또는 관리 좌표 수 불일치")
    observed = {(item['group'], item['module'], item['version']['requires']) for item in constraints}
    if observed != members:
        raise ValueError(f"{variant['name']}: BOM 관리 좌표 불일치")


def check_file(variant, key, suffix, tables):
    files = variant['files']
    # 6.5.11 계열 일부 sourcesElements는 같은 항목을 두 번 선언한다.
    if not files or any(item != files[0] for item in files):
        raise ValueError(f"{variant['name']}: 파일 누락 또는 선언 충돌")
    item = files[0]
    filename = f'{key[1]}-{key[2]}{suffix}'
    if (item['name'] != filename or item['url'] != filename
            or type(item['size']) is not int or item['size'] <= 0
            or not re.fullmatch('[a-f0-9]{64}', item['sha256'])):
        raise ValueError(f'{filename}: 파일명·URL·크기·SHA-256 형식 불일치')
    if suffix in tables:
        pin = tables[suffix][key]
        if pin['status'] != 'found' or item['sha256'] != pin['sha256']:
            raise ValueError(f'{filename}: 원장 SHA-256 불일치')
        if suffix == '.jar' and item['size'] != int(pin['bytes']):
            raise ValueError(f'{filename}: 원장 크기 불일치')
    return item


def compare(doc, key, members, tables):
    group, name, version = key
    component = doc['component']
    if (doc['formatVersion'] != '1.1' or component['group'] != group
            or component['module'] != name or component['version'] != version):
        raise ValueError('메타데이터 형식 또는 GAV 불일치')
    gradle, jvm = BASELINES[version.partition('-egov.')[0]]
    if doc['createdBy']['gradle']['version'] != gradle:
        raise ValueError('공개 태그 래퍼와 Gradle 버전 불일치')
    variants = {item['name']: item for item in doc['variants']}
    bom = name == BOM
    expected = JAVA.keys() if bom else JAVA.keys() | DOCS.keys()
    if not bom and variants.keys() & FIXTURES.keys():
        expected |= FIXTURES.keys()
    if len(variants) != len(doc['variants']) or variants.keys() != expected:
        raise ValueError('변형 누락·중복 또는 미등록 변형')
    result = {'gradle': gradle, 'variants': sorted(variants)}
    files = {}
    for label, variant in variants.items():
        attrs = variant['attributes']
        usage = JAVA.get(label, FIXTURES.get(label, 'java-runtime'))
        if attrs['org.gradle.usage'] != usage or 'available-at' in variant:
            raise ValueError(f'{label}: 용도 또는 게시 위치 불일치')
        if bom:
            check_platform(variant, members)
            continue
        if label in DOCS:
            if attrs['org.gradle.category'] != 'documentation' or attrs['org.gradle.docstype'] != DOCS[label]:
                raise ValueError(f'{label}: 문서 유형 불일치')
            suffix = f'-{DOCS[label]}.jar'
        else:
            if (attrs['org.gradle.category'] != 'library' or attrs['org.gradle.libraryelements'] != 'jar'
                    or attrs['org.gradle.jvm.version'] != jvm):
                raise ValueError(f'{label}: 라이브러리·JVM 속성 불일치')
            suffix = '-test-fixtures.jar' if label in FIXTURES else '.jar'
        item = check_file(variant, key, suffix, tables)
        if files.setdefault(suffix, item) != item:
            raise ValueError(f'{label}: API·런타임 파일 선언 충돌')
    if bom:
        result['constraints_per_variant'] = len(members)
    else:
        result.update(jvm=jvm, binary_sha256=files['.jar']['sha256'], binary_bytes=files['.jar']['size'],
                      source_sha256=files['-sources.jar']['sha256'],
                      source_entries=len(variants['sourcesElements']['files']))
    return result


def audit(directory, online=False):
    lock, pins, tables = provenance.checked_tables(phase2.ROOT)
    urls = {key: tables['.pom'][key]['url'].removesuffix('.pom') + '.module'
            for key in sorted(pins) if key[0] == GROUP}
    if not urls:
        raise ValueError('Spring Security 관리 좌표 없음')
    if online:
        fetch(directory, urls.values())
    records = []
    for key, url in urls.items():
        with (directory / Path(url).name).open('rb') as stream:
            raw = bounded(stream)
        members = {k for k in urls if k[1] != BOM and k[2] == key[2]} if key[1] == BOM else None
        try:
            doc = json.loads(raw, object_pairs_hook=provenance.unique_object)
            evidence = compare(doc, key, members, tables)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            raise ValueError(f'{url}: {exc}') from exc
        records.append(dict(zip(phase2.GAV, key), tags=sorted(pins[key]), url=url,
                            metadata=provenance.fingerprint(raw), **evidence))
    return {'snapshot_sha256': lock['snapshot_sha256'], 'modules': records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fetch', type=Path, help='센터에서 .module만 받아 저장할 build/ 아래 새 디렉터리')
    mode.add_argument('--input', type=Path, help='저장된 .module 디렉터리 (오프라인)')
    args = parser.parse_args()
    try:
        report = audit(args.fetch or args.input, online=args.fetch is not None)
    except (OSError, http.client.HTTPException, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(provenance.encode(report))


if __name__ == '__main__':
    main()
