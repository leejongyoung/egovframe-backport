"""소스 대응표와 태그별 재현 근거를 모듈 좌표별 출처 목록으로 대조한다."""

import argparse
import csv
import io
from pathlib import Path

from . import pairs, phase2, reproducibility
from .phase2 import GAV, ROOT

LEDGER = ROOT / 'upstream/origins.csv'
PAIR_FIELDS = (*GAV, 'tags', 'scm', 'scm_tag', 'binary_version', 'source_version')
OBS_FIELDS = ('pom_revision', 'source_revision', 'jar_revision', 'revision_check',
              'source_root_build', 'source_embedded_pom', 'assessment')
FIELDS = PAIR_FIELDS + OBS_FIELDS
RELEASE_FIELDS = reproducibility.FIELDS[:reproducibility.FIELDS.index('group')]


def by_module(rows, modules, commits):
    remaining = {(key, tag) for key, tags in modules.items() for tag in tags}
    observations = {}
    releases = {}
    for row in rows:
        key = tuple(row[k] for k in GAV)
        tag = row['tag']
        if (key, tag) not in remaining:
            raise ValueError(f'{key}: 미등록 또는 중복 태그 {tag}')
        remaining.remove((key, tag))
        release = {k: row.pop(k) for k in RELEASE_FIELDS}
        if release['runtime_commit'] != commits[tag] or releases.setdefault(tag, release) != release:
            raise ValueError(f'{tag}: 실행환경 근거 불일치')
        # 목록에 남기지 않는 빌드 속성도 동일한 배포 파일이라면 일치해야 한다.
        if observations.setdefault(key, row) != row:
            raise ValueError(f'{key}: 태그별 모듈 근거 불일치')
    if remaining:
        raise ValueError(f'태그별 근거 누락: {min(remaining)}')
    return observations


def origin(key, tags, pair, obs, tables):
    for name, suffix in (('pom', '.pom'), ('source', '-sources.jar'), ('binary', '.jar')):
        ref = tables[suffix][key]
        if (ref['status'] != 'found' or pair[name] != 'match'
                or pair[name + '_sha256'] != ref['sha256']):
            raise ValueError(f'{key}: {name} 고정 근거 불일치')
    scm = 'match' if tables['.pom'][key]['scm'] else 'not-declared'
    if (pair['tags'] != ';'.join(sorted(tags)) or pair['status'] != 'match'
            or pair['scm'] != scm or pair['scm_tag'] not in ('not-declared', 'HEAD', 'declared')):
        raise ValueError(f'{key}: 대응표 태그·상태·SCM 불일치')
    if (obs['source_reference'] != 'found' or obs['rebuild'] != 'not-run'
            or obs['assessment'] != 'insufficient-evidence'
            or any(obs[k] != 'match' for k in ('pom_check', 'source_check', 'jar_check'))
            or any(obs[k] not in ('present', 'absent') for k in ('source_root_build', 'source_embedded_pom'))):
        raise ValueError(f'{key}: 재현 근거 재검토 필요')
    for name, field in (('binary', 'jar_revision'), ('source', 'source_revision')):
        version = pair[name + '_version']
        if version not in (key[2], 'not-declared', 'no-manifest'):
            raise ValueError(f'{key}: {name} 버전 오류')
        state = 'match' if version == key[2] else 'absent'
        if name == 'binary' and obs['implementation_version'] != state:
            raise ValueError(f'{key}: 바이너리 버전 불일치')
        change = pair[name + '_revision']
        if change not in ('not-declared', 'no-manifest', 'unrecognized') and not reproducibility.revision(change):
            raise ValueError(f'{key}: {name} 리비전 형식 오류')
        if reproducibility.revision(change) != obs[field]:
            raise ValueError(f'{key}: {name} 리비전 불일치')
    revisions = [obs[k] for k in ('pom_revision', 'source_revision', 'jar_revision')]
    check = 'match' if all(revisions) else 'insufficient'
    if (any(reproducibility.revision(r) != r for r in revisions)
            or len(set(filter(None, revisions))) > 1 or obs['revision_check'] != check):
        raise ValueError(f'{key}: 리비전 대조 결과 불일치')
    return tuple(pair[k] for k in PAIR_FIELDS) + tuple(obs[k] for k in OBS_FIELDS)


def generate(pair_path, repro_path):
    releases = ROOT / 'artifacts/releases.csv'
    pins = phase2.coordinates(ROOT / 'artifacts/coordinates.csv', phase2.releases(releases))
    commits = {r['tag']: r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256'))}
    modules = {key: tags for key, tags in pins.items() if not key[1].endswith('-bom')}
    tables = {suffix: phase2.evidence(ROOT, suffix, pins) for suffix in phase2.EVIDENCE}
    observations = by_module(phase2.rows(repro_path, reproducibility.FIELDS), modules, commits)
    records = {}
    for pair in phase2.rows(pair_path, pairs.HEADER):
        key = tuple(pair[k] for k in GAV)
        if key not in modules or key in records:
            raise ValueError(f'{key}: 미등록 또는 중복 대응표 좌표')
        records[key] = origin(key, modules[key], pair, observations[key], tables)
    if records.keys() != modules.keys():
        raise ValueError(f'대응표 누락: {min(modules.keys() - records.keys())}')
    output = io.StringIO()
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(records[key] for key in sorted(records))
    return output.getvalue().encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('write', 'check'))
    parser.add_argument('--pairs', type=Path, default=ROOT / 'build/phase3/pairs.csv')
    parser.add_argument('--reproducibility', type=Path, default=ROOT / 'build/phase3/reproducibility.csv')
    args = parser.parse_args()
    try:
        data = generate(args.pairs, args.reproducibility)
        if args.action == 'write':
            LEDGER.write_bytes(data)
        elif LEDGER.read_bytes() != data:
            raise ValueError('upstream/origins.csv와 관측 근거가 다릅니다.')
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f'고유 모듈 좌표 {data.count(b"\n") - 1}개')


if __name__ == '__main__':
    main()
