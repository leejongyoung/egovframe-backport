"""Validate both existing Gradle consumers without using the checkout as a build directory."""

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from tools import classpath_parity as parity, jdks, phase2

HERE = Path(__file__).resolve().parent
BUILD = phase2.ROOT / 'build/phase10/26'
# Only the managed subset used by the common tests, not the complete deployment ledger.
COMMON = {
    'spring-framework-bom', 'spring-security-bom', 'spring-integration-bom',
    'spring-aop', 'spring-beans', 'spring-context', 'spring-core', 'spring-expression', 'spring-jcl',
    'spring-jdbc', 'spring-messaging', 'spring-test', 'spring-tx', 'spring-web', 'spring-webmvc',
    'spring-security-core', 'spring-security-crypto', 'spring-security-web',
    'spring-integration-core', 'reactor-core',
}


def dependencies(run):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
    poms = phase2.evidence(phase2.ROOT, '.pom', pins)
    jars = phase2.evidence(phase2.ROOT, '.jar', pins)
    names = COMMON.copy()
    if run.profile == 'line51':
        names.update(('micrometer-commons', 'micrometer-observation'))
    result = {}
    for key, assigned in pins.items():
        name = key[1]
        if phase2.CURRENT[run.line] in assigned and name in names:
            if poms[key]['status'] != 'found' or (not name.endswith('-bom') and jars[key]['status'] != 'found'):
                raise ValueError(f'{key}: 관리 SHA-256 미확인')
            result[key] = poms[key]['sha256'], jars[key]['sha256']
    if missing := names - {key[1] for key in result}:
        raise ValueError(f'{run.profile}: 관리 좌표 누락 {sorted(missing)}')

    for row in phase2.rows(HERE / 'central.csv', ('profile', *phase2.GAV, 'pom_sha256', 'jar_sha256')):
        if row['profile'] not in ('both', run.profile):
            continue
        key = tuple(row[k] for k in phase2.GAV)
        pom, jar = row['pom_sha256'], row['jar_sha256']
        if key in result or not re.fullmatch('[0-9a-f]{64}', pom) or (jar and not re.fullmatch('[0-9a-f]{64}', jar)):
            raise ValueError(f'{key}: 중복 좌표 또는 SHA-256 오류')
        result[key] = pom, jar
    return result


def prepare(project, run):
    project.mkdir()
    for name in ('pom.xml', 'build.gradle', 'settings.gradle'):
        shutil.copyfile(HERE.parent / name, project / name)
    shutil.copytree(HERE.parent / 'src', project / 'src')
    root = ET.Element('verification-metadata', xmlns='https://schema.gradle.org/dependency-verification')
    configuration = ET.SubElement(root, 'configuration')
    ET.SubElement(configuration, 'verify-metadata').text = 'true'
    ET.SubElement(configuration, 'verify-signatures').text = 'false'
    components = ET.SubElement(root, 'components')
    expected = {}
    for (group, name, version), (pom, jar) in sorted(dependencies(run).items()):
        component = ET.SubElement(components, 'component', group=group, name=name, version=version)
        for suffix, digest in (('pom', pom), ('jar', jar)):
            if digest:
                artifact = ET.SubElement(component, 'artifact', name=f'{name}-{version}.{suffix}')
                ET.SubElement(artifact, 'sha256', value=digest)
        if jar:
            expected[f'{group}:{name}:{version}'] = jar
    (project / 'gradle').mkdir()
    ET.indent(root)
    ET.ElementTree(root).write(project / 'gradle/verification-metadata.xml', encoding='utf-8', xml_declaration=True)
    return expected


def check(project, run, expected):
    build = project / 'build'
    run.collect(build, directory='test-results/test')
    if run.issues:
        raise ValueError('; '.join(run.issues))
    actual = parity.snapshot(build / parity.CLASSPATH, [run])
    if actual != expected:
        changes = sorted(key for key in actual.keys() | expected.keys() if actual.get(key) != expected.get(key))
        raise ValueError(f'{run.profile}: 시험 JAR 좌표·SHA-256 불일치: {changes}')
    print(f'{run.line}: 시험 JVM {next(iter(run.versions))}, {len(run.tests)}건, JAR {len(actual)}개 일치', flush=True)


def environment(work, cache):
    gradle = shutil.which('gradle')
    if not gradle:
        raise ValueError('PATH에 Gradle 9.9.4가 필요합니다.')
    homes = {}
    for major, _, home in jdks.discover({8, 17}):
        homes.setdefault(major, home)
        if len(homes) == 2:
            break
    if missing := {8, 17} - homes.keys():
        raise ValueError(f'필요한 JDK 미설치: {sorted(missing)}')
    home, tmp, user = work / 'home', work / 'tmp', work / 'gradle-home'
    home.mkdir()
    tmp.mkdir()
    env = dict(HOME=str(home), TMPDIR=str(tmp), LANG='en_US.UTF-8', TZ='UTC',
               JAVA_HOME=str(homes[17]), PATH=f'{homes[17]}/bin:{os.defpath}', GRADLE_USER_HOME=str(user),
               JAVA_TOOL_OPTIONS=f'-Duser.home="{home}" -Djava.io.tmpdir="{tmp}" -Dfile.encoding=UTF-8')
    command = [Path(gradle).absolute(), '--no-daemon', '--no-build-cache', '--max-workers=2',
               '--init-script', HERE / 'runtime.init.gradle', '--dependency-verification=strict',
               f'-Dorg.gradle.java.home={homes[17]}', '-Porg.gradle.java.installations.auto-detect=false',
               '-Porg.gradle.java.installations.auto-download=false', f'-Porg.gradle.java.installations.paths={homes[8]},{homes[17]}']
    if cache:
        shutil.copytree(cache / 'modules-2', user / 'caches/modules-2', ignore=shutil.ignore_patterns('*.lock', 'gc.properties'))
        command.append('--offline')
    return command, env


def validate(cache):
    BUILD.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=BUILD, prefix='run-'))
    print(f'비공식 검증용 · 배포 금지 · {work.relative_to(phase2.ROOT)}', flush=True)
    command, env = environment(work, cache)
    runs = {r.profile: r for r in parity.plan() if r.scope == 'baseline'}
    for profile in ('line43', 'line51'):
        run = runs[profile]
        run.scope = 'exploratory'  # Use Gradle's runtime marker, not Surefire properties.
        project = work / profile
        expected = prepare(project, run)
        subprocess.run([*command, f'-Pline={profile}', f'-PtestJdk={run.test_jdk}', 'clean', 'test', 'exportClasspath'],
                       cwd=project, env=env, check=True)
        check(project, run, expected)
    runs['line51'].compare(runs['line43'])
    if runs['line51'].issues:
        raise ValueError('; '.join(runs['line51'].issues))
    print('두 계열 Gradle 소비자 검증 통과')


def main():
    parser = argparse.ArgumentParser(description='격리된 Gradle로 두 계열의 공통 회귀 시험과 의존성을 확인합니다.')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--online', action='store_true', help='빈 캐시에서 두 공개 저장소 사용')
    mode.add_argument('--offline-cache', type=Path, help='modules-2를 포함하는 Gradle caches 경로')
    args = parser.parse_args()
    try:
        validate(args.offline_cache)
    except (OSError, ValueError, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f'Gradle 검증 실패: {exc}')


if __name__ == '__main__':
    main()
