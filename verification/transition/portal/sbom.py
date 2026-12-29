"""포털 기준판·이행판 WAR에 실제 포함된 JAR의 CycloneDX 1.6·SPDX 2.3을 생성하거나 대조한다."""

import argparse
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote
from zipfile import BadZipFile
import zlib

from tools import phase2, provenance, sbom, spdx
from . import dependencies


ROOT = phase2.ROOT / 'build/phase13/38'
CDX = 'portal.cdx.json'
SPDX = 'portal.spdx.json'
RECEIPT = 'receipt.json'
SCOPE = 'war-packaged'


def _library(row):
    # inventory가 만든 Maven PURL에서 읽는다. WAR 안의 파일명으로 좌표를 추정하지 않는다.
    base, _, classifier = unquote(row['purl']).partition('?classifier=')
    group, artifact = base.removeprefix('pkg:maven/').split('/')
    name, version = artifact.split('@')
    item = sbom.library(group, name, version, classifier)
    item['scope'] = 'required'
    item['hashes'] = sbom.hashes(row['sha256'])
    item['evidence'] = {'occurrences': [{'location': row['path']}]}
    return item


def _spdx(bom, phase, created, digest):
    war = spdx._package(bom['metadata']['component'], ())
    war.update(SPDXID='SPDXRef-War', primaryPackagePurpose='APPLICATION', comment='시험 포털 WAR · 배포 보류')
    packages = [war]
    relationships = [{'spdxElementId': spdx.DOCUMENT, 'relationshipType': 'DESCRIBES',
                      'relatedSpdxElement': war['SPDXID']}]
    for item in bom['components']:
        package = spdx._package(item, ())
        package['sourceInfo'] = item['evidence']['occurrences'][0]['location']
        packages.append(package)
        relationships.append({'spdxElementId': war['SPDXID'], 'relationshipType': 'CONTAINS',
                              'relatedSpdxElement': package['SPDXID']})
    doc = {
        'spdxVersion': 'SPDX-2.3', 'dataLicense': 'CC0-1.0', 'SPDXID': spdx.DOCUMENT,
        'name': f'egovframe-backport-portal-{phase}',
        'creationInfo': {'created': created, 'creators': ['Tool: verification.transition.portal.sbom-1.0']},
        'comment': f'시험 WAR의 WEB-INF/lib 내장 JAR · 운영 설치 목록이 아닙니다.\n{CDX} SHA-256: {digest}',
        'packages': packages, 'relationships': relationships,
    }
    identity = provenance.fingerprint(provenance.encode(doc))['sha256']
    doc['documentNamespace'] = f"https://spdx.org/spdxdocs/{doc['name']}-{identity}"
    return doc


def documents(run: Path, phase: str, created: str) -> dict[str, bytes]:
    """한 단계의 WAR와 클래스 경로에서 두 명세와 영수증을 다시 계산한다."""
    if not isinstance(created, str) or datetime.fromisoformat(created).strftime('%Y-%m-%dT%H:%M:%SZ') != created:
        raise ValueError('생성 시각은 UTC YYYY-MM-DDTHH:MM:SSZ 형식으로 지정하세요.')
    inventory = dependencies.inventory(run, phase)
    components = [_library(row) for row in inventory['packaged']]
    subject = sbom.library(**dependencies.PORTAL, version='1')
    subject['type'] = 'application'
    subject['scope'] = 'required'
    subject['bom-ref'] = subject['purl'] = subject['purl'] + '?type=war'
    subject['hashes'] = sbom.hashes(inventory['sha256'])
    properties = {'phase': phase, 'scope': SCOPE, 'artifact': 'portal-1.war', 'release': 'HOLD'}
    bom = sbom.document('experimental', 'portal', 'build', properties, components)
    bom['metadata'].update(component=subject, timestamp=created)
    cdx = provenance.encode(bom)
    info = provenance.fingerprint(cdx)
    other = provenance.encode(_spdx(bom, phase, created, info['sha256']))
    receipt = {'version': 1, 'phase': phase, 'created': created, 'scope': SCOPE,
               'subject': {'purl': subject['purl'], 'sha256': inventory['sha256']},
               'dependencies': len(components), 'files': {CDX: info, SPDX: provenance.fingerprint(other)}}
    return {CDX: cdx, SPDX: other, RECEIPT: provenance.encode(receipt)}


def verify(directory: Path, files: dict) -> None:
    """단계별로 재생성한 명세·영수증의 파일 집합과 바이트가 일치하는지 검사한다."""
    if directory.is_symlink() or not directory.is_dir() or {p.name for p in directory.iterdir()} != files.keys():
        raise ValueError(f'{directory.name}: 포털 SBOM 디렉터리 구성 불일치')
    for name, expected in files.items():
        path = directory / name
        if isinstance(expected, dict):
            verify(path, expected)
        elif path.is_symlink() or not path.is_file() or path.read_bytes() != expected:
            raise ValueError(f'{directory.name}/{name}: 포털 WAR에서 재계산한 결과와 불일치')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', type=Path, required=True, help='두 판을 빌드한 포털 실행 디렉터리')
    parser.add_argument('--created', required=True, help='최초 생성 시각 (UTC YYYY-MM-DDTHH:MM:SSZ)')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='생성할 새 디렉터리')
    action.add_argument('--verify', type=Path, help='재생성 결과와 대조할 디렉터리')
    args = parser.parse_args(argv)
    try:
        if args.output:
            target = args.output.resolve()
            if ROOT not in target.parents or args.output.is_symlink() or target.exists():
                raise ValueError('build/phase13/38 아래 새 출력 디렉터리가 필요합니다.')
        files = {phase: documents(args.run, phase, args.created) for phase in dependencies.PHASES}
        if args.output:
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as staging:
                pending = Path(staging) / 'portal'
                for phase, bundle in files.items():
                    (pending / phase).mkdir(parents=True)
                    for name, raw in bundle.items():
                        (pending / phase / name).write_bytes(raw)
                pending.rename(target)
        else:
            verify(args.verify, files)
    except OSError as exc:
        parser.exit(1, f'포털 SBOM 파일 처리 실패: {exc.strerror}\n')
    except (ValueError, RuntimeError, BadZipFile, zlib.error) as exc:
        parser.exit(1, f'포털 SBOM 처리 실패: {exc}\n')
    print(f"시험 포털 CycloneDX 1.6 · SPDX 2.3 {'생성' if args.output else '일치'} · HOLD")
    for phase, bundle in files.items():
        for name, raw in bundle.items():
            print(f"{phase}/{name} SHA-256: {provenance.fingerprint(raw)['sha256']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
