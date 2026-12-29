"""포털 기준판·이행판 WAR에 실제 포함된 JAR의 CycloneDX 1.6·SPDX 2.3을 생성하거나 대조한다."""

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

from tools import phase2, provenance, sbom, sbom_diff, spdx, trial_sbom
from verification.transition.starters import run as starters
from . import dependencies


ROOT = phase2.ROOT / 'build/phase15/50'
CDX = 'portal.cdx.json'
SPDX = 'portal.spdx.json'
RECEIPT = 'receipt.json'
SCOPE = 'war-packaged'
GROUP = dependencies.PORTAL['group']
POM = f'META-INF/maven/{GROUP}/portal/pom.xml'
TRIALS = {f'pkg:maven/{GROUP}/trial-{name}@1': f'{dependencies.LIB}trial-{name}-1.jar'
          for name in starters.SOURCES}
DIRECT = '포털 POM 직접 의존 시험 스타터'
BOOT = 'org.springframework.boot'
TOMCAT = 'org.apache.tomcat.embed'
PROVIDED = (BOOT, 'spring-boot-starter-tomcat')
CONTAINER = {PROVIDED, (TOMCAT, 'tomcat-embed-core'), (TOMCAT, 'tomcat-embed-el'),
             (TOMCAT, 'tomcat-embed-websocket')}
BOOT4 = {(BOOT, 'spring-boot-starter-tomcat-runtime'), (BOOT, 'spring-boot-tomcat'),
         (BOOT, 'spring-boot-web-server')}


def _container(purl):
    group, name = purl.removeprefix('pkg:maven/').partition('@')[0].split('/')
    if (group in (TOMCAT, 'org.apache.tomcat', 'jakarta.servlet') or
            (group, name) in CONTAINER or (group, name) in BOOT4):
        return group, name
    return None


def _deployment(run, inventory):
    """내장 POM의 직접 선언과 실제 포장 경계를 확인한다. 시험 경로 전체를 배포분으로 세지 않는다."""
    phase = inventory['phase']
    with ZipFile(run / phase / 'portal/target/portal-1.war') as archive:
        if POM not in archive.NameToInfo:
            raise ValueError(f'{phase}: WAR 내장 포털 POM 누락')
        project = ET.fromstring(archive.read(POM))
    if (trial_sbom._gav(project) != (GROUP, dependencies.PORTAL['name'], '1')
            or project.findtext('packaging', '', phase2.NS) != 'war'):
        raise ValueError(f'{phase}: WAR 내장 포털 POM 좌표 불일치')

    direct = []
    provided = []
    for dep in project.findall('dependencies/dependency', phase2.NS):
        group = dep.findtext('groupId', '', phase2.NS)
        name = dep.findtext('artifactId', '', phase2.NS)
        scope = dep.findtext('scope', 'compile', phase2.NS)
        if group == GROUP and name.startswith('trial-'):
            if scope != 'compile' or dep.findtext('type', 'jar', phase2.NS) != 'jar':
                raise ValueError(f'{phase}: 시험 스타터 직접 의존 범위 불일치')
            direct.append(sbom.library(group, name, dep.findtext('version', '', phase2.NS),
                                       dep.findtext('classifier', '', phase2.NS))['purl'])
        if scope == 'provided':
            if dep.findtext('type', 'jar', phase2.NS) != 'jar' or dep.findtext('classifier', '', phase2.NS):
                raise ValueError(f'{phase}: 내장 POM의 Tomcat 제공 형식 불일치')
            provided.append((group, name))
    if Counter(direct) != Counter(TRIALS.keys()):
        raise ValueError(f'{phase}: 내장 POM의 직접 시험 스타터 구성 불일치')
    if provided != [PROVIDED]:
        raise ValueError(f'{phase}: 내장 POM의 Tomcat 제공 범위 불일치')

    trials = []
    for row in inventory['packaged']:
        purl = row['purl']
        if _container(purl):
            raise ValueError(f'{phase}: WAR에 컨테이너 제공 JAR 포함: {purl}')
        if purl.startswith(f'pkg:maven/{GROUP}/trial-') or row['path'].startswith(dependencies.LIB + 'trial-'):
            trials.append(row)
    if {row['purl']: row['path'] for row in trials} != TRIALS:
        raise ValueError(f'{phase}: WAR 내장 시험 스타터 좌표·경로 불일치')

    excluded = []
    missing = CONTAINER | BOOT4 if phase == 'migrated' else CONTAINER.copy()
    for row in inventory['classpath_only']:
        purl = row['purl']
        module = _container(purl)
        if not module:
            continue
        if (module not in missing or '?' in purl
                or module[0] == BOOT and not purl.endswith('@' + starters.PHASES[phase])):
            raise ValueError(f'{phase}: 시험 경로 전용 컨테이너 JAR 좌표 불일치: {purl}')
        missing.remove(module)
        excluded.append(row)
    if missing:
        raise ValueError(f'{phase}: 시험 경로 전용 컨테이너 JAR 누락: {sorted(missing)}')
    return trials, excluded


def _library(row):
    # inventory가 만든 Maven PURL에서 읽는다. WAR 안의 파일명으로 좌표를 추정하지 않는다.
    base, _, classifier = unquote(row['purl']).partition('?classifier=')
    group, artifact = base.removeprefix('pkg:maven/').split('/')
    name, version = artifact.split('@')
    item = sbom.library(group, name, version, classifier)
    item['scope'] = 'required'
    item['hashes'] = sbom.hashes(row['sha256'])
    item['evidence'] = {'occurrences': [{'location': row['path']}]}
    if item['purl'] in TRIALS:
        item['properties'] = sbom.properties({'directStarter': 'true'})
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
        for relation in ('CONTAINS', 'DEPENDS_ON'):
            edge = {'spdxElementId': war['SPDXID'], 'relationshipType': relation,
                    'relatedSpdxElement': package['SPDXID']}
            if relation == 'DEPENDS_ON' and item['purl'] in TRIALS:
                edge['comment'] = DIRECT
            relationships.append(edge)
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


def _check_pair(bom, doc):
    """파일 순서나 SPDX ID 문자열이 아닌 PURL 기준으로 WAR와 내장 JAR 관계를 맞춘다."""
    root = bom['metadata']['component']
    war = root['purl']
    components = {item['purl']: item for item in bom['components']}
    if war in components or len(components) != len(bom['components']):
        raise ValueError('CycloneDX PURL 중복')
    graph, = bom['dependencies']
    if (graph['ref'] != war or not isinstance(graph['dependsOn'], list)
            or Counter(graph['dependsOn']) != Counter(components.keys())):
        raise ValueError('CycloneDX WAR 의존 관계 불일치')

    if (war != f'pkg:maven/{GROUP}/portal@1?type=war' or root['group'] != GROUP
            or root['name'] != dependencies.PORTAL['name'] or root['version'] != '1'
            or doc['SPDXID'] != spdx.DOCUMENT):
        raise ValueError('CycloneDX·SPDX WAR 또는 문서 식별자 불일치')
    if not TRIALS.keys() <= components.keys():
        raise ValueError('CycloneDX 직접 시험 스타터 누락')
    paths = set()
    components[war] = root
    ids = {spdx.DOCUMENT: spdx.DOCUMENT}
    for package in doc['packages']:
        ref, = package['externalRefs']
        purl = ref['referenceLocator']
        item = components.pop(purl, None)
        key = package['SPDXID']
        if (item is None or key in ids or ref['referenceType'] != 'purl'
                or ref['referenceCategory'] != 'PACKAGE-MANAGER' or item['bom-ref'] != purl):
            raise ValueError(f'CycloneDX·SPDX 식별자 중복 또는 불일치: {purl}')
        ids[key] = purl
        kind, purpose = ('application', 'APPLICATION') if purl == war else ('library', 'LIBRARY')
        checksum, = package['checksums']
        if (item['type'] != kind or item['scope'] != 'required' or package['primaryPackagePurpose'] != purpose
                or (item['name'], item['version']) != (package['name'], package['versionInfo'])
                or checksum['algorithm'] != 'SHA256' or item['hashes'] != sbom.hashes(checksum['checksumValue'])
                or sbom_diff.hashes(item) != {'SHA-256': checksum['checksumValue']}):
            raise ValueError(f'CycloneDX·SPDX 구성 또는 SHA-256 불일치: {purl}')
        if purl == war:
            continue
        sbom_diff.coordinate(item)
        path = package['sourceInfo']
        if (path in paths or item['evidence']['occurrences'] != [{'location': path}]
                or path != TRIALS.get(purl, path)):
            raise ValueError(f'CycloneDX·SPDX 내장 경로 불일치: {purl}')
        paths.add(path)
        properties = sbom.properties({'directStarter': 'true'}) if purl in TRIALS else []
        if _container(purl) or item.get('properties', []) != properties:
            raise ValueError(f'CycloneDX 컨테이너 제외 또는 직접 스타터 표시 불일치: {purl}')
    if components:
        raise ValueError(f'SPDX 구성 누락: {next(iter(components))}')

    expected = Counter({(spdx.DOCUMENT, 'DESCRIBES', war, None): 1})
    for target in graph['dependsOn']:
        expected[war, 'DEPENDS_ON', target, DIRECT if target in TRIALS else None] += 1
        expected[war, 'CONTAINS', target, None] += 1
    actual = Counter((ids.get(r['spdxElementId']), r['relationshipType'],
                      ids.get(r['relatedSpdxElement']), r.get('comment')) for r in doc['relationships'])
    if expected != actual:
        raise ValueError('CycloneDX·SPDX 의존·포함 관계 불일치')


def documents(run: Path, phase: str, created: str) -> dict[str, bytes]:
    """한 단계의 WAR와 클래스 경로에서 두 명세와 영수증을 다시 계산한다."""
    if not isinstance(created, str) or datetime.fromisoformat(created).strftime('%Y-%m-%dT%H:%M:%SZ') != created:
        raise ValueError('생성 시각은 UTC YYYY-MM-DDTHH:MM:SSZ 형식으로 지정하세요.')
    inventory = dependencies.inventory(run, phase)
    trials, excluded = _deployment(run, inventory)
    components = [_library(row) for row in inventory['packaged']]
    subject = sbom.library(**dependencies.PORTAL, version='1')
    subject['type'] = 'application'
    subject['scope'] = 'required'
    subject['bom-ref'] = subject['purl'] = subject['purl'] + '?type=war'
    subject['hashes'] = sbom.hashes(inventory['sha256'])
    properties = {'phase': phase, 'scope': SCOPE, 'artifact': 'portal-1.war', 'release': 'HOLD'}
    bom = sbom.document('experimental', 'portal', 'build', properties, components)
    bom['metadata'].update(component=subject, timestamp=created)
    bom['dependencies'] = [{'ref': subject['bom-ref'], 'dependsOn': [item['bom-ref'] for item in components]}]
    cdx = provenance.encode(bom)
    info = provenance.fingerprint(cdx)
    doc = _spdx(bom, phase, created, info['sha256'])
    _check_pair(bom, doc)
    other = provenance.encode(doc)
    receipt = {'version': 2, 'phase': phase, 'created': created, 'scope': SCOPE,
               'classpath_sha256': inventory['classpath_sha256'],
               'direct_starters': trials, 'excluded_container': excluded,
               'subject': {'purl': subject['purl'], 'sha256': inventory['sha256']},
               'dependencies': len(components), 'files': {CDX: info, SPDX: provenance.fingerprint(other)}}
    return {CDX: cdx, SPDX: other, RECEIPT: provenance.encode(receipt)}


def verify(directory: Path, files: dict) -> None:
    """단계별로 재생성한 명세·영수증의 파일 집합과 바이트가 일치하는지 검사한다."""
    if directory.is_symlink() or not directory.is_dir() or {p.name for p in directory.iterdir()} != files.keys():
        raise ValueError(f'{directory.name}: 포털 SBOM 디렉터리 구성 불일치')
    if CDX not in files:
        for phase, bundle in files.items():
            verify(directory / phase, bundle)
        return

    actual = {}
    for name in files:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'{directory.name}/{name}: 포털 SBOM 일반 파일이 필요합니다.')
        actual[name] = path.read_bytes()
    # 같은 바이트는 생성 시 이미 대조했다. 다르면 실제 두 명세의 불일치 원인을 먼저 밝힌다.
    if actual[CDX] != files[CDX] or actual[SPDX] != files[SPDX]:
        try:
            _check_pair(*(json.loads(actual[name], object_pairs_hook=provenance.unique_object)
                          for name in (CDX, SPDX)))
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ValueError(f'{directory.name}: 포털 SBOM 상호 대조 실패: {exc}') from exc
    for name, expected in files.items():
        if actual[name] != expected:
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
                raise ValueError('build/phase15/50 아래 새 출력 디렉터리가 필요합니다.')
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
    except (ValueError, RuntimeError, BadZipFile, ET.ParseError, zlib.error) as exc:
        parser.exit(1, f'포털 SBOM 처리 실패: {exc}\n')
    print(f"시험 포털 CycloneDX 1.6 · SPDX 2.3 {'생성' if args.output else '일치'} · HOLD")
    for phase, bundle in files.items():
        for name, raw in bundle.items():
            print(f"{phase}/{name} SHA-256: {provenance.fingerprint(raw)['sha256']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
