"""실행환경 4.3.2의 validation 입력과 센터 0.9 배포물을 읽기 전용으로 대조한다."""

import argparse
import hashlib
import json
from collections import Counter
from io import BytesIO
from itertools import permutations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .cache import runtime_pins
from .checksums import jar_path
from .phase2 import ROOT
from .reproducibility import manifest

GROUP = 'org.egovframe.rte'
NAME = 'spring-modules-validation'
MODULE = Path('Presentation') / NAME
MVC = 'org.egovframe.rte.ptl.mvc'
CONSUMER = Path('Presentation') / MVC / 'src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java'
# v4.3.2-Final: target을 제외한 모듈 전체와 MVC의 직접 소비 지점을 별도 고정한다.
MODULE_SHA256 = '17ec730bc686b4d4c9c539270a8dea988d84ea87a5eb19256566fde32edf5015'
CONSUMER_SHA256 = '2ceddf8b43fa7ecedba5d147bbe8ba5e761b4ef4c85916441cf91100d6f2242f'
BINARY = jar_path(GROUP, NAME, '0.9')
POM = BINARY.with_suffix('.pom')
SOURCES = BINARY.with_name(BINARY.stem + '-sources.jar')
GIT_POMS = {Path('pom.xml'): jar_path(GROUP, GROUP + '.root', '4.3.2').with_suffix('.pom'),
            Path('Presentation') / MVC / 'pom.xml': jar_path(GROUP, MVC, '4.3.2').with_suffix('.pom')}
EMBEDDED = f'META-INF/maven/{GROUP}/{NAME}/pom.xml'
METADATA = {'META-INF/MANIFEST.MF', EMBEDDED, EMBEDDED.replace('.xml', '.properties')}
FIELD = 'org/springmodules/validation/commons/FieldChecks'


def fingerprint(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def pins(root):
    expected = {POM, BINARY, SOURCES, *GIT_POMS.values()}
    result = {}
    for pin in runtime_pins(root):
        key = pin.relative
        if key in expected:
            result[key] = {'bytes': pin.size, 'sha256': pin.sha256}
    if missing := expected - result.keys():
        raise ValueError(f'build-inputs.json: 비교 기준 누락: {min(missing).name}')
    return result


def checked(path, pin):
    data = path.read_bytes()
    if fingerprint(data) != pin:
        raise ValueError(f'{path.name}: 크기 또는 SHA-256 불일치')
    return data


def update_tree(digest, name, sha256):
    digest.update(f'{sha256}  {name}\n'.encode())


def module_files(module):
    files = {}
    for root, dirs, names in module.walk():
        if root == module and 'target' in dirs:
            dirs.remove('target')
        for name in names:
            path = root / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f'Git validation 모듈 일반 파일 아님: {name}')
            files[path.relative_to(module).as_posix()] = path.read_bytes()
    digest = hashlib.sha256()
    for name, data in sorted(files.items()):
        update_tree(digest, name, hashlib.sha256(data).hexdigest())
    if digest.hexdigest() != MODULE_SHA256:
        raise ValueError('Git validation 모듈 파일 목록 또는 SHA-256 불일치')
    return files


def pom_inputs(data):
    # 이 POM은 루트·MVC POM과 달리 XML 네임스페이스가 없다.
    project = ET.fromstring(data)
    return {'gav': ':'.join(project.findtext(k) for k in ('groupId', 'artifactId', 'version')),
            'encoding': project.findtext('properties/project.build.sourceEncoding'),
            'parent': project.find('parent') is not None, 'build': project.find('build') is not None,
            'dependencies': len(project.findall('dependencies/dependency')),
            'plugins': len(project.findall('build/plugins/plugin')),
            'profiles': len(project.findall('profiles/profile'))}


def unpack(data):
    files = {}
    with ZipFile(BytesIO(data)) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            if entry.filename in files:
                raise ValueError(f'JAR 경로 중복: {entry.filename}')
            files[entry.filename] = archive.read(entry)
        attrs = manifest(archive)
    return files, {k: attrs[k] for k in ('created-by', 'build-jdk-spec', 'archiver-version') if k in attrs}


def resources(files):
    return {path: data for path, data in files.items()
            if path not in METADATA and not path.endswith(('.java', '.class'))}


def compare_resources(reference, other):
    result = {}
    for path in sorted(reference.keys() | other.keys()):
        if path not in reference:
            status = 'extra'
        elif path not in other:
            status = 'missing'
        elif reference[path] == other[path]:
            status = 'identical'
        elif reference[path].replace(b'\r\n', b'\n') == other[path].replace(b'\r\n', b'\n'):
            status = 'crlf-only'
        else:
            status = 'different'
        result[path] = status
    return result


def resource_overlays(binary, layers):
    """기본 JAR은 대조 전용이다. 같은 출력은 일치 건수가 아니라 경로·원본 바이트로 묶는다."""
    paths = sorted(set(binary).union(*layers.values()))
    inputs = {'binary': binary, **layers}
    variants = {}
    for path in paths:
        raw, lf = {}, {}
        for label, files in inputs.items():
            data = files.get(path)
            raw.setdefault(data, []).append(label)
            normalized = data.replace(b'\r\n', b'\n') if data is not None else None
            lf.setdefault(normalized, []).append(label)
        variants[path] = {'bytes': list(raw.values()), 'lf': list(lf.values()),
                          'missing': raw.get(None, [])}

    outcomes = {}
    for length in range(1, len(layers) + 1):
        for order in permutations(layers, length):
            merged = {}
            for label in order:
                merged.update(layers[label])
            key = tuple(merged.get(path) for path in paths)
            if key not in outcomes:
                changes = compare_resources(binary, merged)
                outcomes[key] = {'identical': sum(v == 'identical' for v in changes.values()),
                                 'differences': {p: v for p, v in changes.items() if v != 'identical'},
                                 'orders': []}
            outcomes[key]['orders'].append(order)
    return {'variants': variants, 'outcomes': list(outcomes.values()),
            'original_center_command_verified': False, 'decision': 'HOLD'}


def tag_bodies(data):
    # JSP 1.1은 bodycontent, 1.2는 body-content를 쓴다. 외부 DTD를 가져오지 않는다.
    return {tag.findtext('name'): tag.findtext('body-content', tag.findtext('bodycontent'))
            for tag in ET.fromstring(data).findall('tag')}


def inventory(files, entries):
    majors = Counter()
    generated = {}
    fields = {}
    bodies = {}
    counts = Counter()
    trees = {kind: hashlib.sha256() for kind in ('java', 'classes', 'resources')}
    details = {}
    for name in sorted(files):
        data = files[name]
        if name in METADATA:
            if entries:
                details[name] = fingerprint(data)
            continue
        pin = fingerprint(data)
        if entries:
            details[name] = pin
        if name.endswith('.class'):
            kind = 'classes'
            if len(data) < 8 or not data.startswith(b'\xca\xfe\xba\xbe'):
                raise ValueError(f'클래스 헤더 오류: {name}')
            majors[int.from_bytes(data[6:8], 'big')] += 1
        elif name.endswith('.java'):
            kind = 'java'
            if data.startswith((b'/* Generated By:JavaCC:', b'// $ANTLR ')):
                generated[name] = data.partition(b'\n')[0].decode('ascii').rstrip()
        else:
            kind = 'resources'
            if name.endswith('.tld'):
                bodies[name] = tag_bodies(data)
        if name in (FIELD + '.java', FIELD + '.class'):
            fields[name] = pin
        counts[kind] += 1
        update_tree(trees[kind], name, pin['sha256'])
    result = {kind: counts[kind] for kind in trees}
    result.update(class_major=dict(majors), generated_headers=generated, field_checks=fields,
                  metadata=sorted(METADATA.intersection(files)), tag_bodies=bodies,
                  tree_sha256={kind: digest.hexdigest() for kind, digest in trees.items() if counts[kind]})
    if entries:
        result['entries'] = details
    return result


def archive_inventory(files, git, pom, entries):
    summary = inventory(files, entries)
    summary['pom'] = 'absent'
    if EMBEDDED in files:
        summary['pom'] = 'identical' if files[EMBEDDED] == pom else 'different'
    changes = compare_resources(git, resources(files))
    summary['resources_vs_git'] = changes
    summary['git_resources_only'] = (summary['pom'] == 'identical' and not summary['java']
                                     and not summary['classes'] and all(s == 'identical' for s in changes.values()))
    return summary


def counterparts(binary, sources):
    classes = {name[:-6] for name in binary if name.endswith('.class')}
    java = {name[:-5] for name in sources if name.endswith('.java')}
    extra = classes - java
    nested = {name for name in extra if name.split('$', 1)[0] in java}
    return {'same_path_stems': len(classes & java), 'dollar_suffix': len(nested),
            'java_without_class': sorted(java - classes), 'class_without_java': sorted(extra - nested)}


def class_input_gaps(mapping, center, rebuilt, generation, entries):
    """동일 Java를 참조한 클래스 중 일부만 일치해도 소스 전체의 일치로 세지 않는다."""
    from . import validation_delta as delta, validation_origin as origin

    compiled = origin.link_classes(rebuilt, mapping)
    groups, first, details, by_match = {}, {}, {}, {}
    for java, source in sorted(mapping.items()):
        classes = source['classes']
        if changed := classes.keys() ^ compiled[java].keys():
            raise ValueError(f'{java}: 센터·조립본 SourceFile 대응 불일치: {min(changed)}')
        if ('generated_header' in source) != (java in generation):
            raise ValueError(f'{java}: 생성 표시와 문법 후보 대응 불일치')
        generator = generation.get(java)
        kind = generator['tool'] if generator else 'unmarked'
        if kind not in groups:
            groups[kind] = {'java': Counter(), 'classes': Counter(), 'differences': Counter()}
        group = groups[kind]
        matching, different, rows = [], {}, {}
        for path in sorted(classes):
            change = delta.difference(center[path], rebuilt[path])
            if change['group'] == 'identical':
                matching.append(path)
                cause = None
            else:
                cause = different[path] = change['review']['cause']
                group['differences'][cause] += 1
            if entries:
                rows[path] = {**classes[path], 'javac_sha256': compiled[java][path]['sha256'], 'difference': cause}
        status = 'partial' if matching and different else 'none' if different else 'all'
        group['java'][status] += 1
        if status not in by_match:
            by_match[status] = Counter()
        by_match[status].update(java=1, identical=len(matching), different=len(different))
        group['classes'].update(identical=len(matching), different=len(different))
        if different:
            path = FIELD + '.class' if FIELD + '.class' in different else next(iter(different))
            case = {'java': java, 'class': path, 'difference': different[path],
                    'javac_match': status, 'generation': generator}
            if matching:
                case['matching_sibling'] = matching[0]
                first.setdefault('partial', case)
            if path == FIELD + '.class':
                first['field_checks'] = case
            first.setdefault(kind, case)
        if entries:
            details[java] = {**source, 'generation': generator, 'javac_match': status, 'classes': rows}
    result = {'by_header': groups, 'by_source_match': by_match, 'first_differences': first, 'decision': 'HOLD',
              'original_center_command_verified': False, 'generation_command_verified': False,
              'mixed_inputs_verified': False}
    if entries:
        result['by_source'] = details
    return result


def assembly_gaps(assembly, references, git, center, sources, tag, roots, entries):
    from . import recovery43, validation_delta as delta, validation_origin as origin

    recovery = json.loads(delta.RECOVERY.read_bytes())
    pin, = (row for row in recovery['evidence'] if row['kind'] == 'javac')
    receipt = (assembly / 'receipt.json').read_bytes()
    if fingerprint(receipt)['sha256'] != pin['receipt_sha256']:
        raise ValueError('보관한 javac 조립 영수증 SHA-256 불일치')
    rebuilt, evidence = recovery43.check_assembly((assembly / BINARY.name).read_bytes(), json.loads(receipt),
                                                   git, center, references)
    if evidence['sha256'] != pin['input_jar_sha256']:
        raise ValueError('보관한 javac 조립 JAR SHA-256 불일치')
    mapping = origin.source_map(center, {p: data for p, data in sources.items() if p not in METADATA}, tag, roots)
    generation = {}
    for tool, grammar in (('ANTLR', origin.VALIDWHEN), ('JavaCC', origin.VALANG)):
        for java, link in origin.generated_files(grammar, tag, roots, mapping).items():
            generation[java] = {'tool': tool, 'grammar_candidate': grammar, **link}
    result = class_input_gaps(mapping, center, rebuilt, generation, entries)
    result['javac'] = evidence
    return result


def report(source, repository, built_jar=None, entries=False, historical=None, assembly=None):
    if assembly is not None and historical is None:
        raise ValueError('--assembly에는 --historical이 필요합니다.')
    references = pins(ROOT)
    git_poms = {}
    for path, key in GIT_POMS.items():
        checked(source / path, references[key])
        git_poms[path.as_posix()] = references[key]
    consumer = fingerprint((source / CONSUMER).read_bytes())
    if consumer['sha256'] != CONSUMER_SHA256:
        raise ValueError('RteFieldChecks.java SHA-256 불일치')
    module = module_files(source / MODULE)
    pom = checked(repository / POM, references[POM])
    if module['pom.xml'] != pom:
        raise ValueError('Git과 센터 validation POM 불일치')
    git = {path.removeprefix('src/main/resources/'): data for path, data in module.items() if path != 'pom.xml'}
    result = {'pom': {**references[POM], **pom_inputs(pom)},
              'git': {'module_sha256': MODULE_SHA256, 'poms': git_poms, 'consumer': consumer,
                      **inventory(git, entries)}}
    archives = {'binary': (repository / BINARY, references[BINARY]),
                'sources': (repository / SOURCES, references[SOURCES])}
    if built_jar:
        archives['local_build'] = (built_jar, None)
    contents = {}
    for kind, (path, pin) in archives.items():
        data = checked(path, pin) if pin else path.read_bytes()
        files, attrs = unpack(data)
        contents[kind] = files
        result[kind] = {**(pin or fingerprint(data)), 'pinned': pin is not None, 'manifest': attrs,
                        **archive_inventory(files, git, pom, entries)}
    result['binary_vs_sources'] = counterparts(contents['binary'], contents['sources'])
    layers = {'sources': resources(contents['sources']), 'git': git}
    if historical is not None:
        from verification.runtime.validation import recipe
        from . import validation_sources as release

        tag, roots = release.release_files(checked(historical / 'tag.zip', recipe.TAG))
        pavlab, _ = unpack(checked(historical / BINARY.name, recipe.PAVLAB))
        layers.update(tag=resources(tag), pavlab=resources(pavlab))
        result['historical'] = {'commit': release.COMMIT, 'zip': recipe.TAG, 'pavlab': recipe.PAVLAB}
        if assembly is not None:
            center = contents['binary']
            comparison = recipe.center_inputs(module, pom, center, pavlab)
            gaps = assembly_gaps(assembly, references, git, center, contents['sources'], tag, roots, entries)
            gaps['pavlab_identical_classes'] = comparison['pavlab_identical_classes']
            result['class_input_gaps'] = gaps
    result['resource_overlays'] = resource_overlays(resources(contents['binary']), layers)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='v4.3.2-Final 원본 루트')
    parser.add_argument('--repository', type=Path, required=True, help='센터 Maven 저장소의 로컬 사본')
    parser.add_argument('--built-jar', type=Path, help='별도 비교할 로컬 validation 빌드 JAR (고정 대상 아님)')
    parser.add_argument('--historical', type=Path, help='덮어쓰기 대조에 추가할 태그 ZIP과 PavLab JAR 폴더')
    parser.add_argument('--assembly', type=Path, help='--historical과 대조할 javac -g 조립 JAR·영수증 폴더')
    parser.add_argument('--expect-resources-only', action='store_true',
                        help='로컬 JAR에 Git POM·리소스 외 Java·클래스 등 다른 내용이 있거나 누락되면 실패')
    parser.add_argument('--entries', action='store_true', help='개별 파일 경로·크기·SHA-256도 출력')
    args = parser.parse_args(argv)
    if args.expect_resources_only and not args.built_jar:
        parser.error('--expect-resources-only에는 --built-jar가 필요합니다.')
    try:
        result = report(args.source, args.repository, args.built_jar, args.entries, args.historical, args.assembly)
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError) as exc:
        parser.exit(1, f'validation 입력 대조 실패: {exc}\n')
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    if args.expect_resources_only and not result['local_build']['git_resources_only']:
        parser.exit(1, '로컬 JAR이 Git 리소스 단독 빌드의 예상 내용과 다릅니다.\n')


if __name__ == '__main__':
    main()
