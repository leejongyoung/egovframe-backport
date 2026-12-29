"""Cross-check the release, POM, binary and source ledgers without network I/O."""

import argparse
import csv
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MAVEN = 'https://maven.egovframe.go.kr/maven/'
CURRENT = {'4.3.2': 'v4.3.2-Final', '5.1.0-Beta-2': 'v5.1.0-Beta-2'}
GAV = ('group', 'artifact', 'version')
EVIDENCE = {
    '.pom': ('artifacts/poms.csv', ('license', 'license_url', 'scm')),
    '.jar': ('artifacts/checksums.csv', ('bytes',)),
    '-sources.jar': ('upstream/sources.csv', ('license_evidence',)),
}
NS = {'': 'http://maven.apache.org/POM/4.0.0'}


def rows(path, header):
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(header):
            raise ValueError(f'{path}: 헤더 불일치')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'{path}:{reader.line_num}: 열 수 불일치')
            yield row


def releases(path):
    result = {}
    for row in rows(path, ('tag', 'commit', 'sha256')):
        tag = row['tag']
        if tag in result or not re.fullmatch(r'v[\d.]+-(?:Final|Beta(?:-\d+)?)', tag):
            raise ValueError(f'{path}: 잘못되거나 중복된 태그 {tag}')
        if not re.fullmatch('[a-f0-9]{40}', row['commit']) or not re.fullmatch('[a-f0-9]{64}', row['sha256']):
            raise ValueError(f'{path}: {tag} 커밋 또는 SHA-256 형식 오류')
        result[tag] = row['sha256']
    if result.keys() != {'v4.3.1-Final', 'v5.1.0-Beta', *CURRENT.values()}:
        raise ValueError(f'{path}: 기준 태그 불일치')
    return result


def coordinates(path, tags):
    result = {}
    versions = set()
    for row in rows(path, (*GAV, 'tags')):
        group, name, version = key = tuple(row[k] for k in GAV)
        if (key in result or not re.fullmatch(r'[\w-]+(?:\.[\w-]+)+', group)
                or not re.fullmatch(r'[\w-]+', name)
                or not re.fullmatch(r'\d+\.\d+\.\d+-egov\.[12]', version)):
            raise ValueError(f'{path}: 잘못되거나 중복된 좌표 {key}')
        assigned = row['tags'].split(';')
        if assigned != sorted(set(assigned)) or not set(assigned) <= tags.keys():
            raise ValueError(f'{key}: 태그 불일치 {assigned}')
        for tag in assigned:
            if (tag, group, name) in versions:
                raise ValueError(f'{tag}: 관리 버전 충돌 {group}:{name}')
            versions.add((tag, group, name))
        result[key] = set(assigned)
    if {t for t, _, _ in versions} != tags.keys():
        raise ValueError(f'{path}: 좌표가 없는 태그')
    return result


def evidence(root, suffix, pins):
    filename, extra = EVIDENCE[suffix]
    data = {}
    for row in rows(root / filename, (*GAV, 'status', 'url', 'sha256', *extra)):
        group, name, version = key = tuple(row[k] for k in GAV)
        if key not in pins or key in data:
            raise ValueError(f'{filename}: 미등록 또는 중복 좌표 {key}')
        status = row['status']
        bom_only = name.endswith('-bom') and suffix != '.pom'
        expected = f"{MAVEN}{group.replace('.', '/')}/{name}/{version}/{name}-{version}{suffix}"
        if row['url'] != expected and not (bom_only and not row['url']):
            raise ValueError(f'{filename}: {key} 출처 경로 불일치')
        allowed = {'not-applicable'} if bom_only else {'found', 'missing', 'unknown'}
        if status not in allowed:
            raise ValueError(f'{filename}: {key} 상태 오류 {status}')
        if status == 'found':
            if not re.fullmatch('[a-f0-9]{64}', row['sha256']):
                raise ValueError(f'{filename}: {key} SHA-256 누락 또는 형식 오류')
            if suffix == '.jar' and not re.fullmatch('[1-9][0-9]*', row['bytes']):
                raise ValueError(f'{filename}: {key} 파일 크기 오류')
        elif any(row[k] for k in ('sha256', *extra)):
            raise ValueError(f'{filename}: {key} 미확인 자료의 증거 값')
        data[key] = row
    if data.keys() != pins.keys():
        raise ValueError(f'{filename}: 누락된 좌표 {sorted(pins.keys() - data.keys())[:3]}')
    return data


def checked_xml(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f'{path}: POM SHA-256 불일치')
    return ET.fromstring(raw)


def managed(project):
    """Read literal and direct property pins in the four releases, not arbitrary Maven projects."""
    properties = {p.tag.split('}')[-1]: p.text for p in project.findall('properties/*', NS)}
    for dep in project.findall('dependencyManagement/dependencies/dependency', NS):
        group, name, version = (dep.findtext(field, '', NS) for field in ('groupId', 'artifactId', 'version'))
        if version.startswith('${'):
            version = properties[version[2:-1]]
        if '-egov.' in version:
            yield (group, name, version), dep.findtext('scope', '', NS) == 'import'


def replay(directory, tags, poms):
    actual = defaultdict(set)
    for tag, digest in tags.items():
        project = checked_xml(directory / f'{tag}.xml', digest)
        for key, imported in managed(project):
            actual[key].add(tag)
            if imported:
                _, name, version = key
                bom = checked_xml(directory / f'{name}-{version}.pom', poms[key]['sha256'])
                if tuple(bom.findtext(k, '', NS) for k in ('groupId', 'artifactId', 'version')) != key:
                    raise ValueError(f'{tag}: BOM 식별자 불일치 {key}')
                for module, nested in managed(bom):
                    if nested:
                        raise ValueError(f'{key}: 중첩 BOM 검토 필요')
                    actual[module].add(tag)
    return actual


def check(root, inputs=None):
    tags = releases(root / 'artifacts/releases.csv')
    pins = coordinates(root / 'artifacts/coordinates.csv', tags)
    for row in rows(root / 'compatibility/bom.csv', ('line', 'project', 'artifact', 'version', 'bom')):
        key = (*row['artifact'].split(':'), row['version'])
        if CURRENT[row['line']] not in pins.get(key, set()):
            raise ValueError(f"{row['line']}: 기존 BOM에만 존재하는 좌표 {key}")
    tables = {ext: evidence(root, ext, pins) for ext in EVIDENCE}
    if inputs:
        actual = replay(inputs, tags, tables['.pom'])
        if actual != pins:
            changed = sorted(k for k in pins.keys() | actual.keys() if pins.get(k) != actual.get(k))
            raise ValueError(f'태그 원본과 좌표 목록 불일치 {changed[:3]}')
        print('원본 POM → 태그별 좌표 대조 완료')
    print(f'태그 {len(tags)}개 · 고유 좌표 {len(pins)}개')
    for suffix, ledger in tables.items():
        print(suffix, dict(Counter(r['status'] for r in ledger.values())))
    for tag in tags:
        modules = [key for key, assigned in pins.items() if tag in assigned and not key[1].endswith('-bom')]
        binary = sum(tables['.jar'][k]['status'] == 'found' for k in modules)
        source = sum(tables['-sources.jar'][k]['status'] == 'found' for k in modules)
        declared = sum(bool(tables['.pom'][k]['license']) for k in modules)
        print(f'{tag}: 모듈 {len(modules)} · JAR {binary} · 소스 {source} · POM 라이선스 명시 {declared}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check'])
    parser.add_argument('--inputs', type=Path, help='태그별 원본 XML과 BOM POM을 보관한 폴더')
    args = parser.parse_args()
    try:
        check(ROOT, args.inputs)
    except (ValueError, KeyError, OSError, csv.Error, ET.ParseError) as exc:
        parser.exit(1, f'배포 근거 검사 실패: {exc}\n')


if __name__ == '__main__':
    main()
