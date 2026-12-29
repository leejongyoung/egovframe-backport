"""웹 예제 WAR의 JAR 바이트를 같은 계열의 검증·관리 SBOM과 각각 대조한다."""

import argparse
import csv
import hashlib
import json
import zlib
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote
from zipfile import BadZipFile, ZipFile

from . import phase2, provenance, sbom
from .jar_compare import MAX_ENTRIES, MAX_TOTAL, check_entry

LIB = 'WEB-INF/lib/'


def inspect_war(path):
    if path.suffix.lower() != '.war' or not path.is_file() or path.is_symlink():
        raise ValueError('일반 .war 파일을 지정하세요.')
    libraries = []
    with path.open('rb') as stream:
        size = stream.seek(0, 2)
        if size > MAX_TOTAL:
            raise ValueError('WAR 크기 제한 초과')
        stream.seek(0)
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        with ZipFile(stream) as archive:
            if len(archive.infolist()) > MAX_ENTRIES:
                raise ValueError('WAR 항목 수 제한 초과')
            seen = set()
            total = 0
            for item in archive.infolist():
                check_entry(item)
                name = item.filename
                if name in seen:
                    raise ValueError(f'WAR 경로 중복: {name}')
                seen.add(name)
                total += item.file_size
                if total > MAX_TOTAL:
                    raise ValueError('WAR 항목 크기 합계 제한 초과')
                if not (name.startswith(LIB) and '/' not in name[len(LIB):] and name.lower().endswith('.jar')):
                    continue
                raw = archive.read(item)
                with ZipFile(BytesIO(raw)) as jar:
                    if not jar.infolist():
                        raise ValueError(f'빈 JAR: {name}')
                libraries.append({'path': name, **provenance.fingerprint(raw)})
    if not libraries:
        raise ValueError('WEB-INF/lib 바로 아래에 JAR이 없습니다.')
    libraries.sort(key=lambda row: row['path'])
    return {'bytes': size, 'sha256': digest}, libraries


def filename(purl):
    # tools.sbom의 Maven PURL만 들어온다. 이름은 바이트 불일치 단서로만 쓴다.
    component, _, classifier = unquote(purl.rsplit('/', 1)[1]).partition('?classifier=')
    return component.replace('@', '-') + (f'-{classifier}' if classifier else '') + '.jar'


def compare(libraries, verification, managed):
    counts = dict(jars=len(libraries), both=0, verification_only=0, managed_only=0, neither=0,
                  filename_conflicts=0)
    by_name = defaultdict(list)
    by_hash = defaultdict(lambda: {'verification_resolved': [], 'managed': []})
    observed = {row['sha256'] for row in libraries}
    inventories = {}
    for kind, records in (('verification_resolved', verification), ('managed', managed)):
        absent = []
        for purl, digest in sorted(records.items()):
            by_hash[digest][kind].append(purl)
            record = {'purl': purl, 'sha256': digest}
            by_name[filename(purl)].append((kind, record))
            if digest not in observed:
                absent.append(record)
        inventories[kind] = {'components': len(records), 'not_observed': absent}

    for row in libraries:
        digest = row['sha256']
        row.update(by_hash[digest])
        candidates = by_name.get(row['path'].removeprefix(LIB), ())
        row['filename_conflicts'] = [{'inventory': kind, **record} for kind, record in candidates
                                     if record['sha256'] != digest]
        if row['filename_conflicts']:
            counts['filename_conflicts'] += 1
        if row['verification_resolved']:
            counts['both' if row['managed'] else 'verification_only'] += 1
        else:
            counts['managed_only' if row['managed'] else 'neither'] += 1
    return {'summary': counts, 'libraries': libraries, **inventories}


def trace(war, line, source):
    verified = provenance.receipt(phase2.ROOT, line, source)
    verification = {item['purl']: item['sha256'] for key in ('matched', 'out_of_scope')
                    for item in verified[key]}
    bom = next(doc for selected, doc in sbom.managed(phase2.ROOT) if selected == line)
    managed = {item['purl']: item['hashes'][0]['content'] for item in bom['components']}
    artifact, libraries = inspect_war(war)
    result = compare(libraries, verification, managed)
    result['verification_resolved'].update(verified['verification_resolved'])
    # tools.sbom.save와 같은 UTF-8, 들여쓰기, 키 순서와 마지막 LF로 식별한다.
    managed_bytes = (json.dumps(bom, ensure_ascii=False, indent=2) + '\n').encode()
    result['managed'].update(provenance.fingerprint(managed_bytes))
    return {'version': 1, 'line': line, 'tag': verified['tag'], 'evidence_lock': verified['evidence_lock'],
            'runtime_pom': verified['runtime_pom'], 'war': artifact, **result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--war', required=True, type=Path, help='빌드한 웹 예제 WAR')
    parser.add_argument('--line', required=True, choices=phase2.CURRENT, help='두 목록을 선택할 실행환경 계열')
    parser.add_argument('--sbom', required=True, type=Path, help='tools.sbom의 verification-resolved JSON')
    parser.add_argument('--output', required=True, type=Path, help='build/ 아래의 JSON 영수증')
    args = parser.parse_args(argv)
    try:
        result = trace(args.war, args.line, args.sbom)
        provenance.save(args.output, result, args.sbom)
    except (OSError, ValueError, KeyError, TypeError, csv.Error, BadZipFile, zlib.error) as exc:
        parser.error(str(exc))
    counts = result['summary']
    print(f"{args.line} WAR SHA-256 {result['war']['sha256']} · JAR {counts['jars']}개: "
          f"양쪽 {counts['both']} · 검증만 {counts['verification_only']} · 관리만 {counts['managed_only']} · "
          f"양쪽 미관측 {counts['neither']} · 같은 이름에 다른 해시 {counts['filename_conflicts']}")


if __name__ == '__main__':
    main()
