"""validation 0.9의 배포 증거·Ant/Ivy 선언·재컴파일 입력을 오프라인에서 대조한다."""

import argparse
import json
import re
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from tools import validation_inputs as vi, validation_sources as release
from tools.phase2 import ROOT
from tools.reproducibility import manifest
from verification.runtime.validation import build

TAG = {'bytes': 5501024, 'sha256': '259975de2856240a6dd76016811b46c21e05c382f600922a4f60d8814d9a1ee8'}
PAVLAB = {'bytes': 475758, 'sha256': '511e5ec7e05eb615592bbc9fb6ef64167c50b6e790fa8fd82de9fa40d0db4040'}


def properties(data):
    # 고정된 파일에서 사용하는 단일 행 key=value 항목만 읽는다.
    return dict(line.split('=', 1) for line in data.decode().splitlines()
                if '=' in line and not line.startswith('#'))


def ivy_inputs(ivy, classpath):
    """Ivy 의존성·산출물의 conf와 Eclipse의 배치 경로를 별도로 기록한다."""
    paths = {Path(e.attrib['path']).stem: e.attrib['path'] for e in classpath.findall("classpathentry[@kind='lib']")}
    deps = ivy.find('dependencies')
    result = {}
    for dep in deps:
        artifact = dep.find('artifact')
        name = artifact.attrib['name'] if artifact is not None else dep.attrib['name']
        if name in result:
            raise ValueError(f'Ivy 산출물 중복: {name}')
        result[name] = {'ivy': ':'.join(dep.attrib[k] for k in ('org', 'name', 'rev')),
                        'dependency_conf': dep.get('conf', deps.attrib['defaultconf']),
                        'artifact_conf': artifact.get('conf') if artifact is not None else None,
                        'eclipse_path': paths[name]}
    return result


def ant_inputs(tag, archived_manifest):
    with ZipFile(BytesIO(tag)) as archive:
        def read(name):
            return archive.read(f'spring-modules-{release.COMMIT}/{name}')

        common = ET.fromstring(read('projects/common-build/common-targets.xml'))
        module = ET.fromstring(read('projects/validation/build.xml'))
        master = ET.fromstring(read('build/build.xml'))
        props = properties(read('projects/validation/project.properties'))
        defaults = properties(read('projects/common-build/project.properties'))
        version = properties(read('build/build.properties'))['release.version']
        pom = ET.fromstring(read('projects/validation/pom.xml'))
        deps = ivy_inputs(ET.fromstring(read('projects/validation/ivy.xml')),
                          ET.fromstring(read('projects/validation/.classpath')))
        if b'ant clean-all release' not in read('build/readme.txt') or version != defaults['project.base.version']:
            raise ValueError('Ant 릴리스 명령 또는 기본 버전 불일치')
    if (archived_manifest['implementation-title'] != props['project.title']
            or archived_manifest['implementation-vendor'] != defaults['org.name']
            or not re.fullmatch(re.escape(version) + r'-\d{14}', archived_manifest['implementation-version'])):
        raise ValueError('Ant 속성과 PavLab 구현 정보 불일치')
    options = {item.attrib['name']: item.attrib['value'] for item in common.findall('.//property')
               if item.get('name') in ('debug', 'deprecation', 'optimize')}
    options['build.compiler'] = common.find(
        "target[@name='check.for.optional.packages']/property[@name='build.compiler']").attrib['value']
    release_targets = master.find("target[@name='release']").attrib['depends']
    compile_path = common.findall(".//path[@id='compile.classpath']/fileset")
    main = common.find("target[@name='compile.source']/javac")
    tiger, handler = module.findall("target[@name='compile.tiger.source']/javac")
    pattern = '**/ValidatorNamespaceHandler.*'
    if tiger.find('exclude').get('name') != pattern or handler.find('include').get('name') != pattern:
        raise ValueError('Ant Handler 소스 구분 불일치')
    levels = []
    for javac in (main, tiger, handler):
        if javac.find('classpath').get('refid') != 'compile.classpath':
            raise ValueError('Ant 컴파일 경로 불일치')
        source, target = (props[javac.attrib[key][2:-1]] for key in ('source', 'target'))
        if source != target:
            raise ValueError('Ant source/target 불일치')
        levels.append(target)
    if levels != ['1.3', '1.5', '1.3']:
        raise ValueError('Ant 일반·tiger·Handler 컴파일 버전 불일치')
    return {'version': version, 'module_pom_version': pom.findtext('{*}version'),
            'documented_command': 'ant clean-all release', 'release_targets': release_targets,
            'source_target': levels, 'compiler_defaults': options,
            'compile_path': [e.attrib['dir'] for e in compile_path], 'ivy': deps}


def compile_inputs(deps, sources, cache):
    # 이 고정 소스의 명시적 외부 import만 센다. 전이 의존성이나 런타임 링크 검사가 아니다.
    imports = {p.decode() for name, data in sources.items() if name.endswith('.java')
               for p in re.findall(rb'^\s*import\s+([\w.*]+)\s*;', data, re.M)
               if not p.startswith((b'java.', b'javax.xml.', b'org.xml.', b'org.w3c.', b'org.springmodules.'))}
    wildcard = sorted(p for p in imports if p.endswith('.*'))
    imports.difference_update(wildcard)
    result = {}
    for (gav, size, sha), path in zip(build.DEPENDENCIES, build.dependencies(cache, False), strict=True):
        _, artifact, version = gav.split(':')
        if deps[artifact]['ivy'].split(':')[-1] != version:
            raise ValueError(f'Ivy와 재컴파일 의존성 버전 불일치: {gav}')
        with ZipFile(path) as jar:
            covered = {p for p in imports if p.replace('.', '/') + '.class' in jar.NameToInfo}
        result[gav] = {'bytes': size, 'sha256': sha, 'imports': len(covered)}
        imports.difference_update(covered)
    if imports:
        raise ValueError(f'재컴파일 JAR에 없는 명시적 import: {sorted(imports)}')
    return {'dependencies': result, 'wildcards_not_checked': wildcard}


def center_inputs(module, pom, binary, pavlab):
    if module['pom.xml'] != pom or binary[vi.EMBEDDED] != pom:
        raise ValueError('Git·센터·내장 POM 불일치')
    attrs = properties(binary[vi.EMBEDDED.replace('.xml', '.properties')])
    info = vi.pom_inputs(pom)
    if ':'.join(attrs[k] for k in ('groupId', 'artifactId', 'version')) != info['gav']:
        raise ValueError('내장 pom.properties 좌표 불일치')
    resources = {name.removeprefix('src/main/resources/'): data for name, data in module.items() if name != 'pom.xml'}
    if vi.resources(binary) != resources:
        raise ValueError('Git·센터 리소스 불일치')
    classes = {name: data for name, data in binary.items() if name.endswith('.class')}
    if classes != {name: data for name, data in pavlab.items() if name.endswith('.class')}:
        raise ValueError('센터·PavLab 클래스 경로 또는 바이트 불일치')
    return {'pom': info, 'pom_properties': attrs, 'pavlab_identical_classes': len(classes),
            'git_identical_resources': len(resources), 'pavlab_vs_git': vi.compare_resources(vi.resources(pavlab), resources)}


def report(source, repository, historical, deps):
    pins = vi.pins(ROOT)
    pom = vi.checked(repository / vi.POM, pins[vi.POM])
    source_jar = vi.checked(repository / vi.SOURCES, pins[vi.SOURCES])
    binary, binary_manifest = vi.unpack(vi.checked(repository / vi.BINARY, pins[vi.BINARY]))
    tag = vi.checked(historical / 'tag.zip', TAG)
    archived = vi.checked(historical / vi.BINARY.name, PAVLAB)
    comparison = release.compare(tag, source_jar, archived)
    sources, source_manifest = vi.unpack(source_jar)
    pavlab, _ = vi.unpack(archived)
    with ZipFile(BytesIO(archived)) as jar:
        archive_manifest = manifest(jar)
    center = center_inputs(vi.module_files(source / vi.MODULE), pom, binary, pavlab)
    ant = ant_inputs(tag, archive_manifest)
    return {'center': {**center, 'binary_manifest': binary_manifest, 'sources_manifest': source_manifest,
                       'generated_headers': vi.inventory(sources, False)['generated_headers']},
            'release': {**comparison, 'ant': ant, 'pavlab_manifest': archive_manifest},
            'reconstruction': compile_inputs(ant['ivy'], sources, deps),
            'original_center_command_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='v4.3.2-Final 원본 루트')
    parser.add_argument('--repository', type=Path, required=True, help='센터 Maven 로컬 사본')
    parser.add_argument('--historical', type=Path, default=release.WORK, help='태그 ZIP과 PavLab JAR 폴더')
    parser.add_argument('--deps', type=Path, required=True, help='재컴파일용 Maven 경로의 의존성 캐시')
    args = parser.parse_args()
    try:
        print(json.dumps(report(**vars(args)), ensure_ascii=False, indent=2, sort_keys=True))
    except (OSError, KeyError, BadZipFile, ValueError, ET.ParseError) as exc:
        parser.exit(1, f'validation 0.9 빌드 입력 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
