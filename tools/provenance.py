"""Check release ledgers and bind a verification-resolved SBOM to observed JARs."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from . import phase2, sbom

LOCK = 'artifacts/evidence-lock.json'
RELEASES = 'artifacts/releases.csv'
PINS = 'artifacts/coordinates.csv'
RUNTIME = 'compatibility/runtime.csv'
BOM = 'compatibility/bom.csv'
LEDGERS = (RELEASES, PINS, RUNTIME, BOM, *(name for name, _ in phase2.EVIDENCE.values()))
UPSTREAM = 'https://raw.githubusercontent.com/eGovFramework/egovframe-runtime'


def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def fingerprint(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'중복 JSON 키: {key}')
        obj[key] = value
    return obj


def check_compatibility(root, pins, poms):
    versions = {}
    for row in phase2.rows(root / RUNTIME, ('line', 'tag', 'java', 'namespace', 'project', 'version', 'source')):
        key = row['line'], row['project']
        if key in versions or phase2.CURRENT.get(row['line']) != row['tag']:
            raise ValueError(f'{RUNTIME}: 계열·태그 불일치 또는 중복 {key}')
        versions[key] = row['version']
    boms = {row['url']: key for key, row in poms.items() if key[1].endswith('-bom')}
    seen = set()
    for row in phase2.rows(root / BOM, ('line', 'project', 'artifact', 'version', 'bom')):
        line, version = row['line'], row['version']
        tag = phase2.CURRENT.get(line)
        key = (*row['artifact'].split(':'), version)
        bom = boms.get(row['bom'])
        if ((line, key) in seen or tag not in pins.get(key, ()) or tag not in pins.get(bom, ())
                or versions.get((line, row['project'])) != version or bom[2] != version):
            raise ValueError(f'{BOM}: 관리 좌표 또는 BOM 충돌 {line} {key}')
        seen.add((line, key))


def _snapshot_tables(root, inputs, recorded):
    files = {name: fingerprint((root / name).read_bytes()) for name in LEDGERS}
    if recorded is not None:
        for name, observed in files.items():
            if name not in recorded['files'] or recorded['files'][name] != observed:
                raise ValueError(f'{name}: 잠금 항목 누락 또는 SHA-256·크기 불일치')
    tags = phase2.releases(root / RELEASES)
    pins = phase2.coordinates(root / PINS, tags)
    tables = {suffix: phase2.evidence(root, suffix, pins) for suffix in phase2.EVIDENCE}
    for key in pins:
        digests = [rows[key]['sha256'] for rows in tables.values() if rows[key]['status'] != 'not-applicable']
        if not all(digests) or len(set(digests)) != len(digests):
            raise ValueError(f'POM·바이너리·소스 증거 누락 또는 해시 충돌: {key}')
    check_compatibility(root, pins, tables['.pom'])
    if inputs is not None and phase2.replay(inputs, tags, tables['.pom']) != pins:
        raise ValueError('태그 원본과 관리 좌표 불일치')

    releases = {}
    for row in phase2.rows(root / RELEASES, ('tag', 'commit', 'sha256')):
        tag, commit = row['tag'], row['commit']
        # replay checked the original XML bytes. A checkout alone contains only their pins.
        size = ((inputs / f'{tag}.xml').stat().st_size if inputs is not None
                else recorded['releases'][tag]['bytes'])
        if type(size) is not int or size <= 0:
            raise ValueError(f'{tag}: 루트 POM 크기 오류')
        releases[tag] = {'url': f'{UPSTREAM}/{commit}/pom.xml', 'commit': commit,
                         'sha256': tags[tag], 'bytes': size}
    lock = {'version': 1, 'files': files, 'releases': releases}
    lock['snapshot_sha256'] = hashlib.sha256(encode(lock)).hexdigest()
    return lock, pins, tables


def snapshot(root, inputs, recorded=None):
    lock, pins, tables = _snapshot_tables(root, inputs, recorded)
    return lock, pins, tables['.jar']


def checked_tables(root, inputs=None):
    """Return the checked POM, source and binary ledgers keyed by file suffix."""
    raw = (root / LOCK).read_bytes()
    recorded = json.loads(raw, object_pairs_hook=unique_object)
    lock, pins, tables = _snapshot_tables(root, inputs, recorded)
    if encode(lock) != raw:
        raise ValueError(f'{LOCK}: 잠금 명세와 배포 근거 불일치')
    return lock, pins, tables


def check(root, inputs=None):
    lock, pins, tables = checked_tables(root, inputs)
    return lock, pins, tables['.jar']


def component_key(component):
    group, name, version = (component[k] for k in ('group', 'name', 'version'))
    if (not re.fullmatch(r'[\w-]+(?:\.[\w-]+)*', group)
            or not all(re.fullmatch(r'[\w.+-]+', value) for value in (name, version))):
        raise ValueError('검증 SBOM의 Maven 좌표 오류')
    purl = component['purl']
    if not isinstance(purl, str):
        raise ValueError(f'{name}: Maven PURL 필요')
    classifier = unquote(purl.partition('?classifier=')[2]) or None
    if classifier and not re.fullmatch(r'[\w.+-]+', classifier):
        raise ValueError(f'{name}: classifier 오류')
    hashes = component['hashes']
    if not isinstance(hashes, list) or len(hashes) != 1:
        raise ValueError(f'{name}: 단일 SHA-256 필요')
    digest = hashes[0]['content']
    expected = sbom.library(group, name, version, classifier)
    expected['hashes'] = sbom.hashes(digest)
    if not re.fullmatch('[a-f0-9]{64}', digest) or component != expected:
        raise ValueError(f'{name}: 검증 SBOM의 PURL·식별자·해시 형식 불일치')
    return (group, name, version), classifier, digest


def receipt(root, line, source):
    lock, pins, jars = check(root)
    raw = source.read_bytes()
    doc = json.loads(raw, object_pairs_hook=unique_object)
    components = doc['components']
    if (not isinstance(components, list)
            or doc != sbom.document(line, 'verification-resolved', 'build', {}, components)):
        raise ValueError(f'{line}: tools.sbom 검증 빌드 목록이 아닙니다.')
    tag = phase2.CURRENT[line]
    managed = {key[:2] for key, assigned in pins.items() if tag in assigned}
    matched, outside, seen = [], [], set()
    for component in components:
        key, classifier, digest = component_key(component)
        identity = (*key[:2], classifier)
        if identity in seen:
            raise ValueError(f'{line}: 중복 구성 요소 또는 버전 충돌 {key}')
        seen.add(identity)
        item = {'purl': component['purl'], 'sha256': digest}
        if key[:2] not in managed and '-egov.' not in key[2]:
            outside.append(item)
            continue
        if classifier or tag not in pins.get(key, ()) or jars[key]['status'] != 'found':
            raise ValueError(f'{tag}: 배포 JAR 좌표 불일치 {key}')
        jar = jars[key]
        if digest != jar['sha256']:
            raise ValueError(f'{tag}: 배포 JAR SHA-256 불일치 {key}')
        item['distribution'] = {'url': jar['url'], 'sha256': jar['sha256'], 'bytes': int(jar['bytes'])}
        matched.append(item)
    if not matched:
        raise ValueError(f'{tag}: 대조한 배포 JAR이 없습니다.')
    return {'version': 1, 'line': line, 'tag': tag, 'runtime_pom': lock['releases'][tag],
            'evidence_lock': fingerprint(encode(lock)), 'verification_resolved': fingerprint(raw),
            'matched': sorted(matched, key=lambda item: item['purl']),
            'out_of_scope': sorted(outside, key=lambda item: item['purl'])}


def verify(path, data):
    if path.read_bytes() != encode(data):
        raise ValueError('빌드 영수증 불일치')


def save(output, data, source=None):
    target = output.resolve()
    if not target.is_relative_to(phase2.ROOT / 'build') or target.suffix != '.json' or output.is_symlink():
        raise ValueError('출력은 저장소 build/ 아래의 .json 파일이어야 합니다.')
    if source is not None and target == source.resolve():
        raise ValueError('SBOM과 영수증의 경로는 달라야 합니다.')
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        pending.write_bytes(encode(data))
        pending.replace(target)


def main():
    parser = argparse.ArgumentParser(description='배포 근거 잠금 검사 및 검증 빌드 영수증 대조')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check').add_argument('--inputs', type=Path, help='원본 루트·BOM POM 디렉터리')
    refresh = commands.add_parser('refresh', help='검토할 잠금 후보만 생성')
    refresh.add_argument('--inputs', type=Path, required=True)
    refresh.add_argument('--output', type=Path, required=True)
    build = commands.add_parser('receipt')
    build.add_argument('--line', choices=phase2.CURRENT, required=True)
    build.add_argument('--sbom', type=Path, required=True)
    action = build.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path)
    action.add_argument('--verify', type=Path, help='기존 영수증과 바이트 단위 대조')
    args = parser.parse_args()
    try:
        if args.command == 'receipt':
            data = receipt(phase2.ROOT, args.line, args.sbom)
            if args.verify:
                verify(args.verify, data)
            else:
                save(args.output, data, args.sbom)
            print(f"{args.line}: 배포 JAR 일치 {len(data['matched'])}개 · 범위 밖 {len(data['out_of_scope'])}개")
        else:
            if args.command == 'refresh':
                lock, _, _ = snapshot(phase2.ROOT, args.inputs)
                save(args.output, lock)
                print(f'검토용 잠금 후보: {args.output}')
            else:
                lock, _, _ = check(phase2.ROOT, args.inputs)
            print(f"근거 파일 {len(lock['files'])}개 · 릴리스 {len(lock['releases'])}개 대조 완료")
    except (OSError, ValueError, KeyError, TypeError, csv.Error, ET.ParseError) as exc:
        parser.exit(1, f'배포 근거 검사 실패: {exc}\n')


if __name__ == '__main__':
    main()
