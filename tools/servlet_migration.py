"""두 실행환경 Git 원본의 Java 선언과 같은 경로의 javax → jakarta import 변경을 비교한다."""

import argparse
import json
import re
import subprocess
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from . import phase2, repeat_build, runtime_watch


EE = ('activation', 'annotation', 'jws', 'mail', 'persistence', 'servlet', 'transaction',
      'validation', 'xml.bind', 'xml.soap', 'xml.ws')
SE = ('annotation.processing', 'crypto', 'management', 'naming', 'net', 'security.auth',
      'sql', 'transaction.xa', 'xml.XMLConstants', 'xml.namespace', 'xml.parsers',
      'xml.stream', 'xml.transform', 'xml.validation', 'xml.xpath')
SOURCE = re.compile(r'(?:.*/)?src/(main|test)/java/.+\.java')
# 주석 안의 따옴표, 문자열 안의 주석 기호도 한 번에 소비한다.
NON_CODE = re.compile(r'''//[^\r\n]*|/\*.*?\*/|"""(?:\\.|(?!""").)*"""|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' ''',
                      re.S | re.X)
REFERENCE = re.compile(r'(?<![\w$.])(import\s+(?:static\s+)?)?((?:javax|jakarta)(?:\.[\w$]+)+(?:\.\*)?)')


def family(name):
    root, _, tail = name.partition('.')
    if root == 'javax' and any(tail == p or tail.startswith(p + '.') for p in SE):
        return 'SE:javax.' + tail.split('.')[0]
    for package in EE:
        if tail.startswith(package + '.'):
            return root + '.' + package
    return 'other:' + root + '.' + tail.split('.')[0]


def references(source):
    if 'javax' not in source and 'jakarta' not in source:
        return
    code = re.sub(r'\s*\.\s*', '.', NON_CODE.sub(' ', source))
    for match in REFERENCE.finditer(code):
        declaration, name = match.groups()
        yield ('imports' if declaration else 'qualified'), name


def summarize(paths):
    counts = defaultdict(Counter)
    for items in paths.values():
        seen = set()
        for kind, names in items.items():
            for name in names:
                group = family(name)
                counts[group][kind] += 1
                seen.add(group)
        for group in seen:
            counts[group]['files'] += 1
    return dict(counts)


def inventory(root, files):
    scopes = {k: {'java_files': 0, 'paths': {}} for k in ('main', 'test')}
    for path in files:
        if not path.endswith('.java'):
            continue
        match = SOURCE.fullmatch(path)
        if not match:
            raise ValueError(f'Java 소스 구분 불가: {path}')
        scope = scopes[match[1]]
        scope['java_files'] += 1
        items = defaultdict(list)
        for kind, name in references((root / path).read_text(encoding='utf-8')):
            items[kind].append(name)
        if items:
            scope['paths'][path] = dict(items)
    for scope in scopes.values():
        scope['families'] = summarize(scope['paths'])
    return scopes


def changed_imports(before, after):
    """경로·접미사가 같은 선언만 센다. 이전부터 양쪽 이름이 있었거나 옛 이름이 남으면 제외한다."""
    pairs = {}
    for path in before.keys() & after.keys():
        old = set(before[path].get('imports', ()))
        new = set(after[path].get('imports', ()))
        added = new - old
        changed = sorted(name for name in old - new if family(name).startswith('javax.')
                         and 'jakarta.' + name.removeprefix('javax.') in added)
        if changed:
            pairs[path] = {'imports': changed}
    return {'files': len(pairs), 'families': summarize(pairs), 'paths': pairs}


def managed_apis(pom):
    project = ET.parse(pom)
    versions = {}
    for dep in project.findall('dependencyManagement/dependencies/dependency', phase2.NS):
        group = dep.findtext('groupId', namespaces=phase2.NS)
        if group not in ('javax.servlet', 'jakarta.servlet', 'javax.activation',
                         'jakarta.activation', 'com.sun.activation'):
            continue
        artifact = dep.findtext('artifactId', namespaces=phase2.NS)
        version = dep.findtext('version', '', phase2.NS)
        if prop := re.fullmatch(r'\$\{([\w.-]+)\}', version):
            version = project.findtext('properties/' + prop[1], namespaces=phase2.NS)
        if not version:
            raise ValueError(f'{pom}: {artifact} 관리 버전 누락')
        versions[f'{group}:{artifact}'] = version
    return versions


def snapshot(line, objects, work):
    archive = work / f'{line}.tar'
    source = work / line
    info, files = repeat_build.archive_source(line, objects, archive)
    if info['commit'] != runtime_watch.TAGS[info['tag']]:
        raise ValueError(f'{line}: 태그 커밋 불일치')
    repeat_build.extract(archive, source, files)
    if repeat_build.sha256(source / 'pom.xml') != info['root_pom_sha256']:
        raise ValueError(f'{line}: 루트 POM 불일치')
    poms = ('pom.xml', 'Parent/org.egovframe.web.config.parent/pom.xml')
    return {**info, 'managed': {p: managed_apis(source / p) for p in poms}, **inventory(source, files)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--objects', type=Path, default=phase2.ROOT / 'build/phase5/runtime/objects.git')
    args = parser.parse_args(argv)
    try:
        work = phase2.ROOT / 'build/phase11/26'
        work.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=work) as tmp:
            report = {line: snapshot(line, args.objects, Path(tmp)) for line in ('line43', 'line51')}
        report['changed'] = {s: changed_imports(report['line43'][s]['paths'], report['line51'][s]['paths'])
                             for s in ('main', 'test')}
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError, ET.ParseError) as exc:
        parser.exit(2, f'네임스페이스 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
