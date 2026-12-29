"""Beta-2 starter 원본 선언과 공개 BOM·로컬 JAR의 정적 대조 (오프라인)."""
import argparse
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

REV = '617153f5854ed707b93a3783f2b95743035460b1'
MODULES = ('access', 'crypto', 'logging', 'security')
BOOT = 'org.springframework.boot'
SECURITY = 'org.springframework.security'
BOM = BOOT + ':spring-boot-dependencies'
JACKSON = 'com.fasterxml.jackson:jackson-bom'
TRACING = 'io.micrometer:micrometer-tracing-bom'
SECURITY_BOM = SECURITY + ':spring-security-bom'
MOVES = {
    BOOT + '.autoconfigure.jdbc.DataSourceAutoConfiguration': BOOT + '.jdbc.autoconfigure.DataSourceAutoConfiguration',
    BOOT + '.autoconfigure.security.servlet.SecurityAutoConfiguration': BOOT + '.security.autoconfigure.SecurityAutoConfiguration',
}


def parse(data):
    root = ET.fromstring(data)
    for element in root.iter():
        element.tag = element.tag.split('}')[-1]
    return root


def ga(dep):
    return dep.findtext('groupId') + ':' + dep.findtext('artifactId')


def artifact(repo, key, version, suffix):
    group, name = key.split(':')
    return repo / group.replace('.', '/') / name / version / f'{name}-{version}.{suffix}'


def managed(pom, origin, repo):
    # 이 네 모듈의 직접 의존성 중 별도 BOM의 항목은 Jackson 2와 Tracing뿐이다.
    props = {item.tag: item.text for item in pom.findall('properties/*')}
    props['project.version'] = pom.findtext('version')
    result = {}
    for dep in pom.findall('dependencyManagement/dependencies/dependency'):
        key = ga(dep)
        expr = dep.findtext('version')
        if not expr or dep.find('classifier') is not None:
            continue
        version = expr
        seen = set()
        while re.fullmatch(r'\$\{[^}]+\}', version):
            if version in seen:
                raise ValueError(f'순환 속성: {origin} {version}')
            seen.add(version)
            version = props[version[2:-1]]
        entry = {'version': version, 'origin': origin, 'expression': expr}
        result[key] = entry
        if key in (JACKSON, TRACING) and dep.findtext('scope') == 'import':
            child = parse(artifact(repo, key, version, 'pom').read_bytes())
            for name, value in managed(child, f'{origin} → {key}:{version}', repo).items():
                result.setdefault(name, value)
    return result


def declarations(module, models):
    if ga(module.find('parent')) != 'org.egovframe.rte:egovframe-rte-root':
        raise ValueError('실행환경 루트 상속 확인 필요')
    for dep in module.findall('dependencies/dependency'):
        key = ga(dep)
        if dep.find('version') is not None or key not in models['beta']:
            raise ValueError(f'루트 관리 외 직접 버전: {key}')
        yield {'ga': key, 'scope': dep.findtext('scope', 'compile'),
               'optional': dep.findtext('optional') == 'true',
               'management': {label: model.get(key) for label, model in models.items()}}


def providers(repo, group, version, used):
    classes = {}
    wanted = {item.replace('.', '/') + '.class': item for item in used if item.startswith(group + '.')}
    for folder in sorted((repo / group.replace('.', '/')).iterdir()):
        key = f'{group}:{folder.name}'
        jar = artifact(repo, key, version, 'jar')
        if not jar.is_file():
            continue
        with ZipFile(jar) as archive:
            for name, item in wanted.items():
                if name in archive.NameToInfo:
                    classes.setdefault(item, []).append(f'{key}:{version}')
    return classes


def sources(objects):
    paths = [f'Boot/org.egovframe.boot.starter.{name}' for name in MODULES]
    data = subprocess.check_output(['git', '--git-dir', str(objects), 'archive', REV, 'pom.xml', *paths])
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for entry in archive:
            if entry.isfile() and entry.name.endswith(('pom.xml', '.java')):
                files[entry.name] = archive.extractfile(entry).read()
    return files


def inventory(objects, old, new):
    files = sources(objects)
    root = parse(files['pom.xml'])
    models = {'beta': managed(root, ga(root) + ':' + root.findtext('version'), old)}
    for version, repo in [('3.5.16', old), ('4.1.4', new)]:
        models[version] = managed(parse(artifact(repo, BOM, version, 'pom').read_bytes()), f'{BOM}:{version}', repo)
    modules = {}
    for name in MODULES:
        prefix = f'Boot/org.egovframe.boot.starter.{name}/'
        pom = parse(files[prefix + 'pom.xml'])
        imports = {}
        for scope in ('main', 'test'):
            imports[scope] = sorted({match for path, data in files.items()
                                     if path.startswith(prefix + f'src/{scope}/java/') and path.endswith('.java')
                                     for match in re.findall(r'^\s*import\s+((?:static\s+)?[\w.*]+);', data.decode(), re.M)})
        modules[name] = {'ga': ga(pom), 'dependencies': list(declarations(pom, models)), 'imports': imports}
    used = {item for module in modules.values() for group in module['imports'].values()
            for item in group if not item.endswith('.*')}
    before = providers(old, BOOT, '3.5.16', used) | providers(old, SECURITY, models['beta'][SECURITY_BOM]['version'], used)
    after = providers(new, BOOT, '4.1.4', used.union(MOVES.values())) | providers(
        new, SECURITY, models['4.1.4'][SECURITY_BOM]['version'], used)
    evidence = {item: {'beta': before.get(item, []), '4.1.4': after.get(item, []),
                       **({'candidate': MOVES[item], 'candidate_jars': after.get(MOVES[item], [])} if item in MOVES else {})}
                for item in sorted(used) if item.startswith((BOOT + '.', SECURITY + '.'))}
    return {'revision': REV, 'modules': modules, 'local_class_providers': evidence,
            'imported_boms': {label: {key: value for key, value in model.items() if key in (
                JACKSON, 'tools.jackson:jackson-bom', TRACING, SECURITY_BOM,
                'org.springframework:spring-framework-bom', 'org.junit:junit-bom')}
                              for label, model in models.items()}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--objects', type=Path, default=Path('build/phase5/runtime/objects.git'))
    parser.add_argument('--old', type=Path, default=Path('build/phase7/maven51'))
    parser.add_argument('--new', type=Path, default=Path('build/phase11/transition/public/repository'))
    args = parser.parse_args()
    print(json.dumps(inventory(args.objects, args.old, args.new), ensure_ascii=False, indent=2))
