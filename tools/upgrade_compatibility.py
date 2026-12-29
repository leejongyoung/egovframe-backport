"""센터 두 계열과 공개 Boot 4.1 수정판의 관리 좌표·표본 클래스 위치를 대조한다."""

import argparse
import csv
import hashlib
import sys
from dataclasses import dataclass
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from urllib.request import build_opener
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, catalog, inventory, phase2
from .sync import NoRedirect

CENTRAL = 'https://repo.maven.apache.org/maven2/'
TARGETS = ('4.1.3', '4.1.4')
BOOT = 'org.springframework.boot'
BOMS = {
    'Spring Framework': ('org.springframework', 'spring-framework-bom'),
    'Spring Security': ('org.springframework.security', 'spring-security-bom'),
    'Spring Integration': ('org.springframework.integration', 'spring-integration-bom'),
}
# Central 원문 SHA-256. 센터 좌표는 기존 배포 원장을 사용한다.
SHA256 = {
    ('spring-boot-dependencies', '2.7.18'): 'f207c42c070a3ef2c8a02fd8ae3713c5c29b92ecabdb973c8629ce85a815cee3',
    ('spring-boot-autoconfigure', '2.7.18'): '1c4e0aadcb662b6149b536a2cf288003ffefe81a6cc69846e9f14976529a1b08',
    ('spring-boot-dependencies', '3.5.16'): 'b99b1870802b9a652221c99c491678f37773a8c0ad14e80bd6b275ae9201638a',
    ('spring-boot-autoconfigure', '3.5.16'): '0198331231e9bf872a135741d59c6d1f9e9007ff207a1ca910179c550bb12bfc',
    ('spring-boot-dependencies', '4.1.3'): 'c2c8bccdf047702931d9efd52f3f3983ff356afa8a37a30b72858cd6731bbfa0',
    ('spring-boot-autoconfigure', '4.1.3'): 'a45f5698ccae10f0ea0172573c6751d3c2841930e6f086b8f7528d6db3283ddd',
    ('spring-boot-jdbc', '4.1.3'): 'f024a5e43a03690f112837ecf2fd5464139cc950faabb5b7ee862462c9584815',
    ('spring-framework-bom', '7.0.11'): 'd608bad41ef063f28e5db36b3923b507dd5e7be5dfd7ad8beafb0f15f1479ae5',
    ('spring-core', '7.0.11'): '0a062b6d1a31b75edb016f79ddb0c70387aa3b5331de0a3b768a70ed3e3aaf26',
    ('spring-security-bom', '7.1.3'): '0ec783ac5be4733cc1f2adf76d39587a4189edf53d1107cccd24cc43c1993761',
    ('spring-security-core', '7.1.3'): '3c04940e60549165b239536b4028c4d9631a30d4e04219f4030133f2dd950d53',
    ('spring-security-web', '7.1.3'): '921e3baaf6994ab9f3b9da191a589890cd0072ed74925e6495735cdc380f0bd6',
    ('spring-security-access', '7.1.3'): '2aefe1ecc39fffccdccad34e2b41affa93e5e1b24d17ae17d9248c95c0f27ce1',
    ('spring-integration-bom', '7.1.3'): '5045eea277ea4d2af15b42222aab73952ecccb24a7c494d987f80bf498276b58',
    ('spring-integration-core', '7.1.3'): '2ad77cf34ee492d038cea3f5121208ae42d200a9a5f2db26ce64b624a090e977',
    ('spring-boot-dependencies', '4.1.4'): 'a6f8b3c48f6d138fe937dd80dc26c7a3ba4a407619553aef77d1fafa67f7eb8c',
    ('spring-boot-autoconfigure', '4.1.4'): '5751040ef2575439da0e05cacc936535a89c507ce44c1b2b5fff06694db1dca8',
    ('spring-boot-jdbc', '4.1.4'): 'ecf327d7fa3621c98847764f70a3b735295d0c1a9f46dc8118784300eaa9ce5a',
    ('spring-framework-bom', '7.0.12'): '1ac3980f7cc51c5a1aa1575f8d6777f5214a30241366832e76773ab04cfaf599',
    ('spring-core', '7.0.12'): 'b3e8b293e671feac44cafc19453efc3ddc67d2f69ac98a2a4345f2c573d8e2ec',
    ('spring-security-bom', '7.1.4'): 'f78552d867cb3bbcf8331f03c5237b596dfc5833eb8854910df8658fa5221813',
    ('spring-security-core', '7.1.4'): 'b78d4d1c5906cc75f28c1cb3a6c8244b65874222a677e0720f29276cafde2e2e',
    ('spring-security-web', '7.1.4'): '9fd41da6bb2da054df2ff229932f4cd827f1266f4c82f117d55c600511d424e9',
    ('spring-security-access', '7.1.4'): '58302ae4396d222c3b7e1fb963aabf55591349d170341b04dcad710987f93733',
    ('spring-integration-bom', '7.1.4'): 'e6290bd6ba888039c92dd4213e48a2077865bc83b1a86de22df8fce778b7f2de',
    ('spring-integration-core', '7.1.4'): 'a85a012d8f7869f3b8c47742db06378a831bba5d69dd76cd49ebb6c5d89bf3f7',
}
SAMPLES = (
    'util.StringUtils', 'security.core.Authentication', 'security.access.SecurityConfig',
    'security.web.util.matcher.RequestMatcher', 'security.web.access.intercept.FilterSecurityInterceptor',
    'integration.channel.DirectChannel', 'boot.autoconfigure.condition.ConditionalOnProperty',
    'boot.autoconfigure.jdbc.DataSourceAutoConfiguration', 'boot.jdbc.autoconfigure.DataSourceAutoConfiguration',
)


def reader(repositories, online):
    opener = build_opener(NoRedirect) if online else None
    root = catalog.ROOT
    coordinates = phase2.coordinates(root / 'artifacts/coordinates.csv', phase2.releases(root / 'artifacts/releases.csv'))
    center = {ext: phase2.evidence(root, ext, coordinates) for ext in ('.pom', '.jar')}

    def read(gav, ext):
        _, name, version = gav
        if gav in center[ext]:
            digest = center[ext][gav]['sha256']
            base = phase2.MAVEN
        else:
            digest = SHA256.get((name, version))
            base = CENTRAL
        if not digest:
            raise ValueError(f'고정한 공개 자료 없음: {gav} {ext}')
        relative = cache.Pin(gav, ext, digest).relative
        limit = cache.MAX_POM if ext == '.pom' else cache.MAX_JAR
        if online:
            url = base + relative.as_posix()
            with opener.open(url, timeout=20) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError(f'공개 자료 응답 오류: {relative.name}')
                data = response.read(limit + 1)
        else:
            path = next((repo / relative for repo in repositories if (repo / relative).is_file()), None)
            if path is None:
                raise ValueError(f'캐시 누락: {relative}')
            with path.open('rb') as stream:
                data = stream.read(limit + 1)
        if len(data) > limit or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'크기 상한 초과 또는 SHA-256 불일치: {relative.name}')
        return data

    return read


def managed(raw, gav):
    """직접 관리 JAR이나 import BOM만 읽는다. Maven 유효 POM 계산이 아니다."""
    project = ET.fromstring(raw)
    inventory.project_declarations(project, gav)
    ns = phase2.NS
    if project.findtext('packaging', '', ns) != 'pom':
        raise ValueError(f'BOM packaging 오류: {gav}')
    boot = gav[0] == BOOT
    result = {}
    for dep in project.findall('dependencyManagement/dependencies/dependency', ns):
        group, name, version = (dep.findtext(field, '', ns) for field in ('groupId', 'artifactId', 'version'))
        key = group, name
        if boot and key in BOMS.values():
            prop = name.removesuffix('-bom') + '.version'
            if (dep.findtext('scope', '', ns) != 'import' or dep.findtext('type', '', ns) != 'pom'
                    or version != '${' + prop + '}'):
                raise ValueError(f'Boot BOM 참조 오류: {key}')
            version = project.findtext('properties/' + prop, '', ns)
        elif boot and key not in ((BOOT, 'spring-boot-autoconfigure'), (BOOT, 'spring-boot-jdbc')):
            continue
        elif (group != gav[0] or version != gav[2] or dep.findtext('type', 'jar', ns) != 'jar'
              or dep.find('classifier', ns) is not None or dep.findtext('scope', '', ns) == 'import'):
            raise ValueError(f'직접 관리 JAR 좌표 오류: {key}')
        if not name or not version or key in result:
            raise ValueError(f'관리 좌표 누락·중복: {key}')
        result[key] = version
    if not result or (boot and not all(key in result for key in BOMS.values())):
        raise ValueError(f'관리 좌표 또는 BOM import 누락: {gav}')
    return result


def inspect_jar(raw, artifact, classes):
    with ZipFile(BytesIO(raw)) as jar:
        for sample in SAMPLES:
            path = 'org/springframework/' + sample.replace('.', '/') + '.class'
            try:
                entry = jar.getinfo(path)
            except KeyError:
                continue
            with jar.open(entry) as stream:
                header = stream.read(8)
            if len(header) != 8 or header[:4] != b'\xca\xfe\xba\xbe' or sample in classes:
                raise ValueError(f'잘못되거나 중복된 표본 클래스: {sample}')
            classes[sample] = (artifact, int.from_bytes(header[6:8], 'big'))


@dataclass
class Snapshot:
    boot: str
    defaults: dict
    versions: dict
    modules: dict
    classes: dict

    def location(self, sample):
        if sample not in self.classes:
            return '표본에 없음'
        artifact, major = self.classes[sample]
        return f'{artifact} (major {major})'


def snapshot(read, boot, baseline=None):
    gav = BOOT, 'spring-boot-dependencies', boot
    dependencies = managed(read(gav, '.pom'), gav)
    defaults = {project: dependencies[key] for project, key in BOMS.items()}
    versions = defaults if baseline is None else baseline
    modules = {}
    for project, (group, name) in BOMS.items():
        gav = group, name, versions[project]
        entries = managed(read(gav, '.pom'), gav)
        modules[project] = {f'{g}:{a}' for g, a in entries}
        dependencies.update(entries)
    jars = [(BOOT, 'spring-boot-autoconfigure'), ('org.springframework', 'spring-core'),
            ('org.springframework.security', 'spring-security-core'),
            ('org.springframework.security', 'spring-security-web'),
            ('org.springframework.integration', 'spring-integration-core')]
    if baseline is None:
        jars.extend([(BOOT, 'spring-boot-jdbc'), ('org.springframework.security', 'spring-security-access')])
    classes = {}
    for key in jars:
        if key not in dependencies:
            raise ValueError(f'표본 JAR 관리 누락: {key}')
        inspect_jar(read((*key, dependencies[key]), '.jar'), key[1], classes)
    return Snapshot(boot, defaults, versions, modules, classes)


def compare(line, before, after):
    rows = [f'{line} · Boot {before.boot} → {after.boot} · HOLD']
    for project in BOMS:
        old, new = before.modules[project], after.modules[project]
        rows.append(f'{project} (Boot 기본 {before.defaults[project]}) {before.versions[project]} → '
                    f'{after.versions[project]} · 공통 {len(old & new)} / 기존만 {len(old - new)} / 대상만 {len(new - old)}')
        for label, diff in (('기존만', old - new), ('대상만', new - old)):
            if diff:
                rows.append(f'  {label}: ' + ', '.join(sorted(diff)))
    for sample in SAMPLES:
        rows.append(f'org.springframework.{sample}: {before.location(sample)} → {after.location(sample)}')
    return '\n'.join(rows)


def report(read, lines, targets):
    versions, ledger = catalog.compatibility(catalog.ROOT)
    before = {}
    for line in lines:
        pins = {project: versions[line, project] for project in BOMS}
        base = snapshot(read, versions[line, 'Spring Boot'], pins)
        for project, modules in base.modules.items():
            if modules != {ga for (release, ga), name in ledger.items() if release == line and name == project}:
                raise ValueError(f'{line} {project}: 센터 POM과 bom.csv 불일치')
        before[line] = base
    after = [snapshot(read, boot) for boot in targets]
    return '\n\n'.join(compare(line, base, target) for line, base in before.items() for target in after)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--repository', type=Path, action='append', help='읽기 전용 Maven 저장소 (여러 번 지정 가능)')
    source.add_argument('--online', action='store_true', help='센터·Central 고정 URL을 메모리에서만 읽기')
    parser.add_argument('--line', choices=catalog.LINES)
    parser.add_argument('--boot', choices=TARGETS)
    args = parser.parse_args(argv)
    try:
        print(report(reader(args.repository, args.online), [args.line] if args.line else catalog.LINES,
                     [args.boot] if args.boot else TARGETS))
    except (OSError, HTTPException, csv.Error, ET.ParseError, BadZipFile, KeyError, ValueError) as exc:
        print(f'대조 중단: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
