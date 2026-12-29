"""시험 클래스 경로와 포털 WAR에 실제 포함된 Maven JAR을 SHA-256으로 대조한다."""

import argparse
import hashlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import zlib

from tools import jar_compare, provenance, sbom, trial_sbom

PHASES = ('baseline', 'migrated')
LIB = 'WEB-INF/lib/'
PORTAL = {'group': 'org.egovframe.backport', 'name': 'portal'}


def inventory(run: Path, phase: str) -> dict:
    if phase not in PHASES:
        raise ValueError(f'포털 실행 단계 오류: {phase}')
    run = run.resolve(strict=True)
    target = run / phase / 'portal/target'
    war = target / 'portal-1.war'
    raw = (target / 'classpath.txt').read_bytes()
    repository = run.parent / phase / 'repository'
    resolved = {}
    for component in trial_sbom._dependencies(raw, repository, PORTAL):
        digest = component['hashes'][0]['content']
        if digest in resolved:
            raise ValueError(f'동일한 JAR 바이트에 여러 Maven 좌표가 있습니다: {digest}')
        resolved[digest] = component['purl']

    packaged = []
    with ZipFile(war) as archive:
        if len(archive.infolist()) != len(archive.NameToInfo):
            raise ValueError('WAR 내부 경로 중복')
        for entry in archive.infolist():
            jar_compare.check_entry(entry)
            path = entry.filename
            if entry.is_dir() or not path.lower().endswith('.jar'):
                continue
            if not path.startswith(LIB) or '/' in path[len(LIB):]:
                raise ValueError(f'일반 포털 WAR의 라이브러리 위치가 아닙니다: {path}')
            with archive.open(entry) as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            purl = resolved.pop(digest, None)
            if purl is None:
                raise ValueError(f'시험 클래스 경로에 없거나 WAR에 중복된 JAR: {path}')
            packaged.append({'purl': purl, 'sha256': digest, 'path': path})
    if not packaged:
        raise ValueError('포털 WAR에 의존 JAR이 없습니다.')
    return {
        'phase': phase, 'sha256': sbom.sha256(war),
        'classpath_sha256': hashlib.sha256(raw).hexdigest(),
        'packaged': sorted(packaged, key=lambda item: item['purl']),
        'classpath_only': [{'purl': purl, 'sha256': digest} for digest, purl in resolved.items()],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', type=Path, required=True, help='포털 통합 실행 디렉터리')
    parser.add_argument('--output', type=Path, required=True, help='새 명세 디렉터리')
    args = parser.parse_args(argv)
    try:
        reports = [inventory(args.run, phase) for phase in PHASES]
        args.output.mkdir(parents=True)
        for report in reports:
            folder = args.output / report['phase']
            folder.mkdir()
            (folder / 'dependencies.json').write_bytes(provenance.encode(report))
            print(f"{report['phase']}: WAR 포함 {len(report['packaged'])}개 · "
                  f"시험 경로에만 {len(report['classpath_only'])}개")
    except (ValueError, OSError, BadZipFile, zlib.error) as exc:
        parser.exit(1, f'{exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
