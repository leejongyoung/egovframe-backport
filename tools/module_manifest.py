"""센터 배포 모듈의 POM·소스 JAR·기본 JAR을 같은 관리 좌표로 연결한다."""

import argparse
import csv
from pathlib import Path

from . import origins, phase2, provenance, reproducibility


def file_record(pin, revision, **metadata):
    return {'url': pin['url'], 'sha256': pin['sha256'], 'revision': revision or None, **metadata}


def module(key, tags, tables, row):
    pom = tables['.pom'][key]
    source = tables['-sources.jar'][key]
    binary = tables['.jar'][key]
    if row['tags'] != ';'.join(tags):
        raise ValueError(f'{key}: 실행환경 태그 불일치')
    if (row['scm'] != ('match' if pom['scm'] else 'not-declared')
            or row['scm_tag'] not in ('not-declared', 'HEAD', 'declared')):
        raise ValueError(f'{key}: POM SCM 근거 불일치')
    for field in ('source_version', 'binary_version'):
        if row[field] not in (key[2], 'not-declared', 'no-manifest'):
            raise ValueError(f'{key}: {field} 버전 불일치')
    revisions = (row['pom_revision'], row['source_revision'], row['jar_revision'])
    check = 'match' if all(revisions) else 'insufficient'
    if (any(reproducibility.revision(r) != r for r in revisions)
            or len(set(filter(None, revisions))) > 1 or row['revision_check'] != check):
        raise ValueError(f'{key}: 리비전 대조 결과 불일치')
    if row['assessment'] != 'insufficient-evidence':
        raise ValueError(f'{key}: 재현 근거 재검토 필요')
    return {
        **dict(zip(phase2.GAV, key)), 'tags': tags,
        'pom': file_record(pom, row['pom_revision'], scm=pom['scm'] or None, scm_tag=row['scm_tag']),
        'source': file_record(source, row['source_revision'], implementation_version=row['source_version']),
        'binary': file_record(binary, row['jar_revision'], implementation_version=row['binary_version'],
                              bytes=int(binary['bytes'])),
        'revision_check': check, 'assessment': row['assessment'],
    }


def modules(pins, tables, rows):
    remaining = {key: tags for key, tags in pins.items() if not key[1].endswith('-bom')}
    records = {}
    for row in rows:
        key = tuple(row[k] for k in phase2.GAV)
        if key not in remaining:
            raise ValueError(f'{key}: 미등록 또는 중복 출처 좌표')
        records[key] = module(key, sorted(remaining.pop(key)), tables, row)
    if remaining:
        raise ValueError(f'모듈 출처 누락: {min(remaining)}')
    return [records[key] for key in sorted(records)]


def manifest(root=phase2.ROOT):
    lock, pins, tables = provenance.checked_tables(root)
    ledger = root / origins.LEDGER.relative_to(phase2.ROOT)
    return {'version': 1, 'evidence_lock': provenance.fingerprint(provenance.encode(lock)),
            'origins': provenance.fingerprint(ledger.read_bytes()), 'runtime_poms': lock['releases'],
            'modules': modules(pins, tables, phase2.rows(ledger, origins.FIELDS))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--output', required=True, type=Path, help='build/ 아래의 JSON 명세')
    args = parser.parse_args(argv)
    try:
        data = manifest()
        provenance.save(args.output, data)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"고유 모듈 {len(data['modules'])}개 · 실행환경 태그 {len(data['runtime_poms'])}개")


if __name__ == '__main__':
    main()
