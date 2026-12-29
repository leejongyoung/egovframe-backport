"""시험용 Maven JAR·WAR와 해석한 시험 클래스 경로를 CycloneDX·SPDX로 기록하거나 재대조한다."""

import argparse
import os
import zlib
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import classpath_parity, jar_compare, phase2, provenance, sbom, spdx


ROOT = phase2.ROOT / 'build/phase12/39'
CDX = 'trial.cdx.json'
SPDX = 'trial.spdx.json'
RECEIPT = 'receipt.json'


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('POM과 클래스 경로 목록은 일반 파일이어야 합니다.')
    return path.read_bytes()


def _gav(project):
    ns = phase2.NS if project.tag.startswith('{') else {}
    group = project.findtext('groupId', None, ns) or project.findtext('parent/groupId', '', ns)
    name = project.findtext('artifactId', '', ns)
    version = project.findtext('version', None, ns) or project.findtext('parent/version', '', ns)
    gav = group.strip(), name.strip(), version.strip()
    if not classpath_parity.GROUP.fullmatch(gav[0]) or not all(classpath_parity.PART.fullmatch(p) for p in gav[1:]):
        raise ValueError('리터럴 Maven 좌표가 필요합니다.')
    return gav


def _subject(artifact, pom, properties):
    raw = _read(pom)
    project = ET.fromstring(raw)
    ns = phase2.NS if project.tag.startswith('{') else {}
    group, name, version = _gav(project)
    packaging = project.findtext('packaging', 'jar', ns).strip()
    if packaging not in ('jar', 'war') or artifact.name != f'{name}-{version}.{packaging}':
        raise ValueError('모듈 POM과 시험 산출물 파일명·형식 불일치')
    properties['pomSha256'] = provenance.fingerprint(raw)['sha256']
    parent = project.find('parent', ns)
    if parent is not None:
        relative = parent.findtext('relativePath', '../pom.xml', ns).strip()
        if relative:
            if relative != '../pom.xml':
                raise ValueError('로컬 부모는 바로 위의 pom.xml만 지원합니다.')
            parent_raw = _read(pom.parent.parent / 'pom.xml')
            if _gav(ET.fromstring(parent_raw)) != _gav(parent):
                raise ValueError('모듈 선언과 로컬 부모 좌표 불일치')
            properties['parentPomSha256'] = provenance.fingerprint(parent_raw)['sha256']

    archive = jar_compare.inventory(artifact)
    embedded = f'META-INF/maven/{group}/{name}/pom.xml'
    if archive.files['metadata'].get(embedded) != properties['pomSha256']:
        raise ValueError('산출물 내장 Maven POM 누락 또는 모듈 POM과 불일치')
    component = sbom.library(group, name, version)
    if packaging == 'war':
        component['type'] = 'application'
        component['bom-ref'] = component['purl'] = component['purl'] + '?type=war'
    component['hashes'] = sbom.hashes(archive.summary['sha256'])
    return component


def _dependencies(raw, repository, subject):
    repo = repository.resolve(strict=True)
    data = {}
    for line in raw.decode().splitlines():
        for entry in line.split(os.pathsep):
            path = Path(entry)
            if not path.is_relative_to(repo) or path.resolve(strict=True) != path:
                raise ValueError('지정한 Maven 저장소 안의 일반 JAR 절대 경로가 필요합니다.')
            gav = classpath_parity.coordinate(path, repo)
            group, name, version, *_ = gav.split(':')
            if path.parent != repo.joinpath(*group.split('.'), name, version):
                raise ValueError('Maven 저장소 경로와 좌표 불일치')
            if gav in data:
                raise ValueError('시험 클래스 경로의 JAR 좌표 중복')
            data[gav] = sbom.sha256(path)
    modules = classpath_parity.modules(data)
    if (subject['group'], subject['name']) in modules:
        raise ValueError('산출물과 중복되는 시험 의존성')
    components = []
    for (group, name, *classifier), (version, digest) in sorted(modules.items()):
        item = sbom.library(group, name, version, *classifier)
        item['hashes'] = sbom.hashes(digest)
        components.append(item)
    return components


def cyclonedx(artifact, pom, classpath, repository):
    raw = _read(classpath)
    properties = {'scope': 'test-only', 'artifact': artifact.name,
                  'classpathSha256': provenance.fingerprint(raw)['sha256']}
    subject = _subject(artifact, pom, properties)
    dependencies = _dependencies(raw, repository, subject)
    doc = sbom.document('experimental', 'trial-resolved', 'build', properties, dependencies)
    doc['metadata']['component'] = subject
    return doc


def _spdx(bom, digest, created):
    subject = bom['metadata']['component']
    package = spdx._package(subject, ())
    package['SPDXID'] = 'SPDXRef-Artifact'
    package['primaryPackagePurpose'] = subject['type'].upper()
    package['comment'] = '시험 산출물 · 공식 배포 파일이 아닙니다.'
    dependencies = [spdx._package(item, ()) for item in bom['components']]
    relationships = [{'spdxElementId': spdx.DOCUMENT, 'relationshipType': 'DESCRIBES',
                      'relatedSpdxElement': package['SPDXID']}]
    relationships.extend({'spdxElementId': item['SPDXID'], 'relationshipType': 'TEST_DEPENDENCY_OF',
                          'relatedSpdxElement': package['SPDXID']} for item in dependencies)
    doc = {
        'spdxVersion': 'SPDX-2.3', 'dataLicense': 'CC0-1.0', 'SPDXID': spdx.DOCUMENT,
        'name': 'egovframe-backport-trial-resolved',
        'creationInfo': {'created': created, 'creators': ['Tool: tools.trial_sbom-1.0']},
        'comment': f'시험 클래스 경로입니다. 내장·운영 의존성 목록이 아닙니다.\n{CDX} SHA-256: {digest}',
        'packages': [package, *dependencies], 'relationships': relationships,
    }
    identity = provenance.fingerprint(provenance.encode(doc))['sha256']
    doc['documentNamespace'] = f"https://spdx.org/spdxdocs/{doc['name']}-{identity}"
    return doc


def documents(bom, created):
    if datetime.fromisoformat(created).strftime('%Y-%m-%dT%H:%M:%SZ') != created:
        raise ValueError('생성 시각은 UTC YYYY-MM-DDTHH:MM:SSZ 형식으로 지정하세요.')
    subject = bom['metadata']['component']
    cdx = provenance.encode(bom)
    info = provenance.fingerprint(cdx)
    other = provenance.encode(_spdx(bom, info['sha256'], created))
    receipt = {'version': 1, 'created': created, 'scope': 'test-only',
               'subject': {'purl': subject['purl'], 'sha256': subject['hashes'][0]['content']},
               'dependencies': len(bom['components']), 'files': {CDX: info, SPDX: provenance.fingerprint(other)}}
    return {CDX: cdx, SPDX: other, RECEIPT: provenance.encode(receipt)}


def _store(directory, files, write):
    target = directory.resolve()
    if directory.is_symlink() or ROOT not in target.parents or (write and target.exists()):
        raise ValueError('build/phase12/39 아래 디렉터리가 필요합니다. 기존 출력은 덮어쓰지 않습니다.')
    if write:
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as staging:
            pending = Path(staging) / 'trial'
            pending.mkdir()
            for name, raw in files.items():
                (pending / name).write_bytes(raw)
            pending.rename(target)
    else:
        if not target.is_dir() or {p.name for p in target.iterdir()} != files.keys():
            raise ValueError('시험 SBOM 두 파일과 영수증만 필요합니다.')
        for name, raw in files.items():
            path = target / name
            if path.is_symlink() or not path.is_file() or path.read_bytes() != raw:
                raise ValueError(f'{name}: 시험 입력에서 재계산한 결과와 불일치')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--artifact', type=Path, required=True, help='Maven이 포장한 시험 JAR 또는 WAR')
    parser.add_argument('--pom', type=Path, required=True, help='같은 모듈의 pom.xml')
    parser.add_argument('--classpath', type=Path, required=True, help='같은 실행의 dependency:build-classpath 결과')
    parser.add_argument('--repository', type=Path, required=True, help='그 실행의 로컬 Maven 저장소')
    parser.add_argument('--created', required=True, help='최초 생성 시각 (UTC YYYY-MM-DDTHH:MM:SSZ)')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='생성할 새 디렉터리')
    action.add_argument('--verify', type=Path, help='재생성 결과와 대조할 디렉터리')
    args = parser.parse_args(argv)
    try:
        bom = cyclonedx(args.artifact, args.pom, args.classpath, args.repository)
        files = documents(bom, args.created)
        directory = args.output or args.verify
        if args.output and any(directory.resolve().is_relative_to(root.resolve())
                               for root in (args.repository, args.pom.parent)):
            raise ValueError('시험 모듈·Maven 저장소 밖에 출력하세요.')
        _store(directory, files, args.output is not None)
    except OSError as exc:
        parser.exit(1, f'시험 SBOM 파일 처리 실패: {exc.strerror}\n')
    except (ValueError, RuntimeError, ET.ParseError, BadZipFile, zlib.error) as exc:
        parser.exit(1, f'시험 SBOM 처리 실패: {exc}\n')
    subject = bom['metadata']['component']
    print(f"시험용 CycloneDX 1.6 · SPDX 2.3 {'생성' if args.output else '일치'} · 의존 JAR {len(bom['components'])}개")
    print(f"{subject['purl']} SHA-256: {subject['hashes'][0]['content']}")
    for name, raw in files.items():
        print(f"{name} SHA-256: {provenance.fingerprint(raw)['sha256']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
