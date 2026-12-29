"""고정한 실행환경 POM, Maven의 JAR 기본 바인딩, 실행 로그와 실제 매니페스트를 대조한다."""

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, jar_compare, phase2, rebuild_report


def bindings(home, repository):
    core, = (home / 'lib').glob('maven-core-*.jar')
    with ZipFile(core) as archive:
        props = archive.read('META-INF/maven/org.apache.maven/maven-core/pom.properties')
        version, = re.findall(rb'^version=([0-9.]+)$', props, re.M)
        xml = ET.fromstring(archive.read('META-INF/plexus/default-bindings.xml'))
    goal = xml.findtext("components/component[role-hint='jar']/configuration/lifecycles/"
                        "lifecycle[id='default']/phases/package", '').strip()
    match = re.fullmatch(r'org\.apache\.maven\.plugins:maven-jar-plugin:(\d+\.\d+\.\d+):jar', goal)
    if not match:
        raise ValueError('기본 JAR 바인딩 미확인')
    plugin = match[1]
    base = repository / 'org/apache/maven/plugins/maven-jar-plugin' / plugin
    with ZipFile(base / f'maven-jar-plugin-{plugin}.jar') as archive:
        descriptor = ET.fromstring(archive.read('META-INF/maven/plugin.xml'))
    if descriptor.findtext('artifactId') != 'maven-jar-plugin' or descriptor.findtext('version') != plugin:
        raise ValueError('JAR 플러그인 설명자 불일치')
    archiver, = descriptor.findall("dependencies/dependency[groupId='org.apache.maven']"
                                   "[artifactId='maven-archiver']/version")
    return version.decode('ascii'), plugin, archiver.text


def projects(tree, git_dir):
    releases = phase2.ROOT / 'artifacts/releases.csv'
    digest = hashlib.sha256((tree / 'pom.xml').read_bytes()).hexdigest()
    tag, = (t for t, sha in phase2.releases(releases).items() if t in phase2.CURRENT.values() and sha == digest)
    commit = next(r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256')) if r['tag'] == tag)
    listing = subprocess.check_output(['git', '--no-replace-objects', '--git-dir', git_dir, 'ls-tree', '-r',
                                       '--format=%(objectname) %(path)', commit], text=True)
    poms = {}
    for line in listing.splitlines():
        oid, path = line.split(' ', 1)
        if Path(path).name == 'pom.xml':
            poms[path] = oid
    jars = {}
    for path, oid in poms.items():
        pom = tree / path
        raw = pom.read_bytes()
        if pom.resolve() != pom or hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest() != oid:
            raise ValueError(f'{path}: 고정 커밋과 POM 불일치')
        project = ET.fromstring(raw)
        # 두 태그에는 명시적 JAR 설정이 없다. 바뀐 설정의 적용 여부를 추정하지 않는다.
        if (project.find(".//{*}plugin[{*}artifactId='maven-jar-plugin']") is not None
                or project.find('.//{*}archive') is not None):
            raise ValueError(f'{path}: JAR 설정 별도 검토 필요')
        gav, packaging = rebuild_report.coordinates(project)
        if packaging == 'jar':
            jars[gav] = pom.parent / 'target' / f'{gav[1]}-{gav[2]}.jar'
    return tag, len(poms), jars


def executions(log, plugin, targets):
    compilers = {}
    goals = Counter()
    outputs = Counter()
    for line in log:
        if not line.startswith('[INFO] '):
            continue
        if line.startswith('[INFO] Building jar: '):
            path = Path(line.removeprefix('[INFO] Building jar: ').strip())
            if not path.name.endswith(('-sources.jar', '-javadoc.jar')):
                outputs[path] += 1
        elif match := re.fullmatch(r'\[INFO\] --- jar:([^:]+):jar \(default-jar\) @ (\S+) ---\n?', line):
            if match[1] != plugin:
                raise ValueError(f'{match[2]}: 기본 바인딩과 실행 버전 불일치')
            goals[match[2]] += 1
        elif match := re.fullmatch(r'\[INFO\] --- compiler:([\d.]+):compile \(default-compile\) @ (\S+) ---\n?', line):
            if match[2] in compilers:
                raise ValueError(f'{match[2]}: 중복 컴파일 로그')
            compilers[match[2]] = match[1]
    if not targets or goals != Counter(targets.keys()) or outputs != Counter(targets.values()):
        raise ValueError('default-jar 실행, 기본 JAR 생성 로그와 실제 target 집합 불일치')
    if targets.keys() - compilers.keys():
        raise ValueError('컴파일 실행 로그 누락')
    return compilers


def manifest(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > jar_compare.MAX_JAR:
        raise ValueError('일반 JAR 파일 필요')
    with ZipFile(path) as archive:
        entry, = (i for i in archive.infolist() if i.filename.upper() == jar_compare.MANIFEST)
        jar_compare.check_entry(entry)
        raw = archive.read(entry)
    attrs = jar_compare.main_attributes(raw)
    plugin = re.fullmatch(rb'Maven JAR Plugin ([\d.]+)', attrs.get('created-by', b''))
    jdk = attrs.get('build-jdk-spec', b'')
    java = attrs.get('java-version')
    if (not plugin or not re.fullmatch(rb'\d+(?:\.\d+)*', jdk)
            or java is not None and not java.isdigit()):
        raise ValueError('예상하지 않은 매니페스트 생성 정보')
    return hashlib.sha256(raw).hexdigest(), plugin[1].decode(), jdk.decode(), java.decode() if java else None


def trace(args):
    maven, plugin, archiver = bindings(args.maven_home, args.plugin_repository)
    tag, count, jars = projects(args.tree.resolve(), args.git_dir)
    targets = {g[1]: p for g, p in jars.items() if p.is_file()}
    with args.log.open(encoding='utf-8') as log:
        compilers = executions(log, plugin, targets)
    pins = {pin.gav: pin for pin in cache.runtime_pins(phase2.ROOT) if pin.suffix == '.jar'}
    center, local = Counter(), Counter()
    equal = 0
    for gav, path in jars.items():
        pin = pins[gav]
        cache.check(args.repository, pin, None)
        official = args.repository / pin.relative
        reference = manifest(official)
        center[reference] += 1
        name = gav[1]
        if name not in targets:
            continue
        if path.parent.is_symlink() or path.samefile(official):
            raise ValueError(f'{name}: 독립된 재빌드 파일 필요')
        result = manifest(path)
        if result[1] != plugin:
            raise ValueError(f'{name}: 실행 로그와 Created-By 불일치')
        local[(*result, compilers[name])] += 1
        equal += result[0] == reference[0]
    fields = ('sha256', 'jar_plugin', 'build_jdk_spec', 'java_version')
    return {'tag': tag, 'poms': count, 'maven_core': maven, 'default_jar': plugin, 'archiver': archiver,
            'center': [dict(zip(fields, key, strict=True), count=n) for key, n in center.items()],
            'rebuilt': [dict(zip((*fields, 'compiler'), key, strict=True), count=n) for key, n in local.items()],
            'compared': len(targets), 'equal': equal,
            'missing': sorted(g[1] for g in jars if g[1] not in targets)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ('tree', 'git-dir', 'log', 'maven-home', 'plugin-repository', 'repository'):
        parser.add_argument('--' + key, required=True, type=Path)
    try:
        print(json.dumps(trace(parser.parse_args(argv)), indent=2))
    except (ValueError, KeyError, OSError, BadZipFile, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'매니페스트 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
