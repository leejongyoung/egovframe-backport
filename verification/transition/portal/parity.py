"""공개 Boot 기준판과 이행판의 포털 시험 메서드·WAR 의존 버전을 오프라인에서 대조한다."""

import argparse
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile
import zlib

from tools import artifact_trace, classpath_parity, phase2, provenance, reactor51, upgrade_compatibility
from tools.repeat_build import sha256
from . import run as portal


def _reports(module, row):
    # run.verify가 소스의 @Test와 건수·결과를 대조한다. 여기서는 실제 실행한 클래스 경로도 묶는다.
    target = module / 'target'
    paths = (target / 'classpath.txt').read_text(encoding='utf-8').strip().split(os.pathsep)
    jars = {jar.name: jar for jar in map(Path, paths)}
    if len(jars) != len(paths):
        raise ValueError(f'{module}: 시험 JAR 이름 중복')
    expected = {str(target / 'classes'), str(target / 'test-classes'), *paths}
    methods = []
    for path in (target / 'surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(path).getroot()
        for key, value in [('boot.version', row['boot']), ('war.file', str(target / 'portal-1.war'))]:
            fields = suite.findall(f"properties/property[@name='{key}']")
            if [p.get('value') for p in fields] != [value]:
                raise ValueError(f'{path.name}: 시험 {key} 불일치')
        recorded = suite.findall("properties/property[@name='surefire.test.class.path']")
        actual = recorded[0].get('value', '').split(os.pathsep) if len(recorded) == 1 else []
        if len(actual) != len(expected) or set(actual) != expected:
            raise ValueError(f'{path.name}: 시험 클래스 경로 불일치')
        if suite.get('flakes', '0') != '0':
            raise ValueError(f'{path.name}: 재시도한 시험 포함')
        for case in suite.iterfind('testcase'):
            if case.get('classname') != suite.get('name'):
                raise ValueError(f'{path.name}: 시험 클래스 불일치')
            methods.append(f"{case.attrib['classname']}#{case.attrib['name'].removesuffix('()')}")
    log = (module / 'maven.log').read_text(encoding='utf-8', errors='replace')
    totals = [m.groups() for line in log.splitlines() if (m := reactor51.TOTAL.fullmatch(line))]
    if totals != [tuple(str(row['counts'][field]) for field in reactor51.FIELDS)]:
        raise ValueError(f'{module}: Maven과 시험 보고서 합계 불일치')
    return sorted(methods), jars


def _versions(module, repo, jars, digest):
    war, libraries = artifact_trace.inspect_war(module / 'target/portal-1.war')
    if war['sha256'] != digest:
        raise ValueError(f'{module}: WAR 영수증 불일치')
    # 파일명의 하이픈으로 버전을 추정하지 않고, 실제 시험한 동일 바이트의 저장소 좌표를 쓴다.
    packaged = {}
    for lib in libraries:
        jar = jars.get(Path(lib['path']).name)
        if jar is None or sha256(jar) != lib['sha256']:
            raise ValueError(f"{lib['path']}: WAR와 시험 JAR 불일치")
        packaged[classpath_parity.coordinate(jar, repo)] = lib['sha256']
    return {':'.join(key): value[0] for key, value in classpath_parity.modules(packaged).items()}


def _check_pins(module, repo, source, boot, versions):
    parent = module.parent / 'pom.xml'
    if ET.parse(parent).findtext('properties/boot.version', '', phase2.NS) != boot:
        raise ValueError(f'{module}: 부모 POM의 Boot 버전 불일치')
    staged = repo / portal.GROUP
    if (staged / 'transition/1/transition-1.pom').read_bytes() != parent.read_bytes():
        raise ValueError(f'{module}: 시험 저장소 부모 POM 불일치')
    dependencies = ET.parse(module / 'pom.xml').findall('dependencies/dependency', phase2.NS)
    declared = {dep.findtext('artifactId', '', phase2.NS): dep.findtext('version', '', phase2.NS)
                for dep in dependencies if dep.findtext('groupId', '', phase2.NS) == 'org.egovframe.backport'}
    for name in portal.starters.SOURCES:
        artifact = f'trial-{name}'
        pom = staged / artifact / '1' / f'{artifact}-1.pom'
        if (pom.read_bytes() != (source / name / 'pom.xml').read_bytes() or declared.get(artifact) != '1'
                or versions.get(f'org.egovframe.backport:{artifact}') != declared[artifact]):
            raise ValueError(f'{module}: {artifact} 시험 POM 또는 WAR 좌표 불일치')

    bom = 'spring-boot-dependencies'
    path = repo / 'org/springframework/boot' / bom / boot / f'{bom}-{boot}.pom'
    root = phase2.checked_xml(path, upgrade_compatibility.SHA256[bom, boot])
    guards = {'org.springframework.boot': boot,
              'org.springframework': root.findtext('properties/spring-framework.version', '', phase2.NS),
              'org.springframework.security': root.findtext('properties/spring-security.version', '', phase2.NS),
              'com.h2database': root.findtext('properties/h2.version', '', phase2.NS)}
    required = {'org.springframework.boot:spring-boot', 'org.springframework.boot:spring-boot-autoconfigure',
                'org.springframework:spring-webmvc', 'org.springframework:spring-jdbc',
                'org.springframework.security:spring-security-web', 'com.h2database:h2'}
    if missing := required - versions.keys():
        raise ValueError(f'{module}: WAR 의존성 누락 {sorted(missing)}')
    for key, version in versions.items():
        group = key.partition(':')[0]
        if group in guards and guards[group] != version:
            raise ValueError(f'{module}: {key}:{version} WAR 버전과 Boot {boot} BOM 불일치')


def _pair(reports, versions):
    if not reports['baseline'] or reports['baseline'] != reports['migrated']:
        raise ValueError('기준판과 이행판의 시험 메서드 불일치')
    before, after = versions['baseline'], versions['migrated']
    # 한쪽에만 있는 모듈은 해당 판의 버전만 기록하고 반대편은 null로 둔다.
    changes = {key: {'baseline': before.get(key), 'migrated': after.get(key)}
               for key in sorted(before.keys() | after.keys()) if before.get(key) != after.get(key)}
    return {'methods': reports['baseline'], 'dependency_changes': changes}


def compare(run: Path) -> dict:
    """두 빌드의 통과 근거를 재검사한다. WAR 자체의 바이트 동일성은 요구하지 않는다."""
    try:
        run = run.resolve(strict=True)
        data = portal.verify(run)
        reports, versions = {}, {}
        for row in data['runs']:
            phase = row['phase']
            if not row['passed']:
                raise ValueError(f'{phase}: 미통과 시험 포함')
            module = run / phase / 'portal'
            repo = portal.BASE / phase / 'repository'
            source = portal.starters.BASE / data['starters'] / phase
            reports[phase], jars = _reports(module, row)
            versions[phase] = _versions(module, repo, jars, row['war_sha256'])
            _check_pins(module, repo, source, row['boot'], versions[phase])
            row['packaged'] = len(versions[phase])
        return {**data, **_pair(reports, versions), 'release': 'HOLD'}
    except (OSError, KeyError, ET.ParseError, BadZipFile, zlib.error) as exc:
        raise ValueError(f'포털 실행 근거 누락 또는 형식 오류: {exc}') from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path, help='기준판·이행판을 함께 빌드한 실행 폴더')
    parser.add_argument('--output', required=True, type=Path, help='새 JSON 파일 (기존 파일 덮어쓰기 금지)')
    args = parser.parse_args(argv)
    try:
        data = compare(args.run)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as stream:
            stream.write(provenance.encode(data))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"공통 시험 {len(data['methods'])}건 · WAR 의존성 변경 {len(data['dependency_changes'])}건 · HOLD")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
