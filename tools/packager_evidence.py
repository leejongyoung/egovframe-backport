"""센터 기본 JAR의 포장 단서를 독립 빌드 A·B의 실행 로그·플러그인 설명자·ZIP과 대조한다."""

import argparse
import csv
import hashlib
import json
import re
import zlib
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, jar_compare, jar_metadata, phase2, repro_profile


PLUGIN = 'org.apache.maven.plugins:maven-jar-plugin'
PACKAGING = ('org.apache.maven:maven-archiver', 'org.codehaus.plexus:plexus-archiver',
             'org.apache.commons:commons-compress', 'org.codehaus.plexus:plexus-utils')
# 보관 사본의 바이트 기준이다. 공급자 서명이나 센터의 해석 기록이 아니다.
RETAINED = {
    f'{PLUGIN}:3.4.1': '25e0a5b55b872d95e3a09a5d825bc1061f5ce25ee81f147e623405d8ebedfa5f',
    'org.apache.maven:maven-archiver:3.6.2': '1f895a587df4844d9b7565e8e9a6352afe1d55532458a0dbeb746bc1d02e9216',
    'org.codehaus.plexus:plexus-archiver:4.9.2': 'a837bd7d73291564dc8e8c826de0fede75896527a35bdcddb77b0545ee656a4c',
    'org.apache.commons:commons-compress:1.26.1': '27bb5d40f37c3bb7205b4a0540247df057715e9f6cbbd97d626ab8b50318bb04',
    'org.codehaus.plexus:plexus-utils:4.0.1': '96b9cc44439191d2d0635974e2d44e768736b4fb2abcb65f94cd95e41912fa8b',
    f'{PLUGIN}:3.5.0': '7562657fc3492649dee836ffdda07990aaf46f4133cad048c4dcd7330bfd3917',
    'org.apache.maven:maven-archiver:3.6.5': 'cea5dd2b7c6be818fa8d6b73cff4edacaecefec5842d361a791b7f47974fe156',
    'org.codehaus.plexus:plexus-archiver:4.10.4': '1f39d4f2906a04f501567cd1211cef3fd95fea4cb979e1eba1d8dd84e4b67098',
    'org.apache.commons:commons-compress:1.28.0': 'e1522945218456f3649a39bc4afd70ce4bd466221519dba7d378f2141a4642ca',
    'org.codehaus.plexus:plexus-utils:4.0.2': '8957274e75fe2c278b1428dd16a0daeee1dd38152cb6eff816177ac28fccb697',
}


def declarations(xml, gav):
    if ':'.join(xml.findtext(k, '') for k in ('groupId', 'artifactId', 'version')) != gav:
        raise ValueError(f'{gav} 설명자 좌표 불일치')
    declared = {}
    for ga in PACKAGING:
        group, name = ga.split(':')
        dep, = xml.findall(f"dependencies/dependency[groupId='{group}'][artifactId='{name}']")
        node, = dep.findall('version')
        if dep.findtext('type') != 'jar' or dep.find('classifier') is not None or not re.fullmatch(
                r'\d+(?:\.\d+)+', node.text or ''):
            raise ValueError(f'{ga} 설명자 기본 JAR 버전 미확인')
        declared[ga] = node.text
    return declared


def retained(repository, gav):
    group, name, version = gav.split(':')
    pin = cache.Pin((group, name, version), '.jar', RETAINED[gav])
    cache.check(repository, pin, None)
    with ZipFile(repository / pin.relative) as archive:
        props = archive.read(f'META-INF/maven/{group}/{name}/pom.properties')
        manifest = archive.read(jar_compare.MANIFEST)
        fields = jar_compare.main_attributes(manifest)
        if (not jar_metadata.properties_match(props, gav)
                or fields.get('implementation-version') != version.encode()):
            raise ValueError(f'{gav} 내장 좌표 또는 구현 버전 불일치')
        result = {'gav': gav, 'sha256': pin.sha256, 'implementation_version': version,
                  'created_by': jar_metadata.attributes(manifest, fields)['main'].get('created-by')}
        if f'{group}:{name}' == PLUGIN:
            xml = ET.fromstring(archive.read('META-INF/maven/plugin.xml'))
            result['declared'] = declarations(xml, gav)
    return result


def descriptor(repository, version):
    """플러그인 자체를 만든 도구와 이 플러그인의 의존성을 구분한다."""
    plugin = retained(repository, f'{PLUGIN}:{version}')
    plugin['dependencies'] = {ga: retained(repository, f'{ga}:{v}') for ga, v in plugin['declared'].items()}
    return plugin


def linux_build(log, paths):
    # linux_pairs가 검사한 목표에 다른 버전·실행 ID가 섞이지 않았는지도 확인한다.
    maven, = re.findall(r'^Apache Maven ([\d.]+) \([0-9a-f]{40}\)$', log, re.M)
    java, = re.findall(r'^Java version: ([\d.]+),', log, re.M)
    goals = re.findall(r'^\[INFO\] --- jar:(\S+):jar \((\S+)\) @ (\S+) ---$', log, re.M)
    if sorted(goals) != sorted(('3.4.1', 'default-cli', gav.split(':')[1]) for gav in paths):
        raise ValueError('Linux jar:jar 실행 버전·좌표 불일치')
    return {'maven': maven, 'java': java, 'jar_plugin': '3.4.1', 'execution': 'default-cli'}


def traits(jar, name):
    # APPNOTE §4.3.12. 버전 필드는 ZIP 형식 번호다. 시각·권한·순서와 파일 내용은 제외한다.
    entry, local = jar.entries[name], jar.local[name]
    return ('directory' if entry.is_dir() else 'file', entry.create_system, entry.create_version,
            entry.extract_version, entry.flag_bits, entry.compress_type, local.local_compress_type,
            len(entry.extra), len(local.local_extra))


def zip_profile(jar):
    counts = Counter(traits(jar, name) for name in jar.entries)
    label = '{} host={} made={} need={} flags={:#06x} method={}/{} extra_bytes={}/{}'
    return {label.format(*key): count for key, count in counts.items()}


def observe(path, jar):
    manifest, = (name for name in jar.entries if name.upper() == jar_compare.MANIFEST)
    with ZipFile(path) as archive:
        raw = archive.read(manifest)
    if hashlib.sha256(raw).hexdigest() != jar.manifest_sha256:
        raise ValueError('판독 중 매니페스트 변경')
    fields = jar_metadata.attributes(raw, jar.main)['main']
    return {'sha256': jar.summary['sha256'], 'manifest_sha256': jar.manifest_sha256,
            'created_by': fields.get('created-by'), 'build_jdk_spec': fields.get('build-jdk-spec'),
            'zip': zip_profile(jar)}


def compare(left, right):
    common = left.entries.keys() & right.entries.keys()
    same_input = same_stream = 0
    for kind in jar_compare.KINDS:
        for name, digest in left.files[kind].items():
            if right.files[kind].get(name) == digest:
                same_input += 1
                a, b = left.local[name], right.local[name]
                same_stream += (a.local_compress_type == b.local_compress_type and
                                a.compressed_sha256 == b.compressed_sha256)
    return {'compared': 1, 'jar_equal': left.summary['sha256'] == right.summary['sha256'],
            'manifest_equal': left.manifest_sha256 == right.manifest_sha256,
            'common_entries': len(common), 'traits_equal': sum(traits(left, n) == traits(right, n) for n in common),
            'same_input_files': same_input, 'same_stream_files': same_stream}


def evidence(paths, builds):
    modules = {}
    summary = {f'{x}_{y}': Counter() for x, y in jar_metadata.PAIRS}
    for gav, row in paths.items():
        jars = {key: jar_compare.inventory(path) for key, path in row.items() if path is not None}
        inputs = {key: observe(path, jars[key]) if path else None for key, path in row.items()}
        for key in ('a', 'b'):
            if inputs[key] and inputs[key]['created_by'] != 'Maven JAR Plugin ' + builds[key]['jar_plugin']:
                raise ValueError(f'{gav}: {key} 매니페스트와 실행 로그 버전 불일치')
        pairs = {}
        for x, y in jar_metadata.PAIRS:
            key = f'{x}_{y}'
            if x not in jars or y not in jars:
                pairs[key] = None
            elif key == 'center_b' and inputs['a'] and inputs['a']['sha256'] == inputs['b']['sha256']:
                pairs[key] = pairs['center_a']
            else:
                pairs[key] = compare(jars[x], jars[y])
            if pairs[key]:
                summary[key].update(pairs[key])
        modules[gav] = {'inputs': inputs, 'pairs': pairs}
    return {'builds': builds, 'expected': len(paths), 'summary': summary, 'modules': modules}


def center_summary(lines, references):
    # Beta-2는 두 실험이 같은 센터 파일을 사용한다. 좌표당 한 번만 센다.
    centers = {}
    for line in lines.values():
        for gav, module in line['modules'].items():
            center = module['inputs']['center']
            if centers.setdefault(gav, center) != center:
                raise ValueError(f'{gav} 실험 간 센터 파일 불일치')
    labels = {f'Maven JAR Plugin {v}': ref['gav'] for v, ref in references.items()}
    matches = Counter()
    for center in centers.values():
        label = center['created_by']
        if isinstance(label, str) and label in labels:
            matches[labels[label]] += 1
    return {'archives': len(centers), 'manifest_reference_matches': matches,
            'unmatched': len(centers) - matches.total(), 'loaded_plugin': None, 'loaded_dependencies': None}


def report(args):
    pins = cache.runtime_pins(phase2.ROOT)
    result = {}
    references = {repro_profile.JAR_PLUGIN: descriptor(args.plugins, repro_profile.JAR_PLUGIN),
                  '3.4.1': descriptor(args.linux_plugins, '3.4.1')}
    for line, versions in (('line43', ('4.3.2', '0.9')), ('line51', ('5.1.0',))):
        paths = {}
        selected = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] in versions}
        profile = repro_profile.profile(line, getattr(args, line).resolve(), args.repository.resolve(),
                                        selected, paths=paths)
        builds = {key: {**build, 'execution': 'default-jar'}
                  for key, build in zip(('a', 'b'), profile['builds'], strict=True)}
        for key, build in builds.items():
            ref = references[build['jar_plugin']]
            repo = getattr(args, line) / key / 'repository'
            for artifact in (ref, *ref['dependencies'].values()):
                cache.check(repo, cache.Pin(tuple(artifact['gav'].split(':')), '.jar', artifact['sha256']), None)
            build['repository_matches'] = ref['gav']
        result[line] = evidence(paths, builds)
    paths = jar_metadata.linux_pairs(args.linux51, args.repository)
    builds = {key: linux_build((args.linux51 / f'{key}.log').read_text(encoding='utf-8'), paths) for key in ('a', 'b')}
    result['linux51'] = evidence(paths, builds)
    return {'lines': result, 'reference_plugins': references, 'center': center_summary(result, references)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ('line43', 'line51', 'linux51', 'repository', 'plugins', 'linux-plugins', 'output'):
        parser.add_argument('--' + key, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        output = args.output.resolve()
        if (output.suffix != '.json' or args.output.is_symlink() or output.exists()
                or not output.is_relative_to(phase2.ROOT / 'build')
                or any(output.is_relative_to(p.resolve()) for k, p in vars(args).items() if k != 'output')):
            parser.error('입력과 분리된 build/ 아래 새 JSON 파일이 필요합니다.')
        result = report(args)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
    except (OSError, ValueError, csv.Error, KeyError, TypeError, ET.ParseError, BadZipFile, RuntimeError,
            EOFError, zlib.error) as exc:
        parser.exit(2, f'포장 도구 대조 실패: {exc}\n')
    print('center', json.dumps(result['center'], sort_keys=True))
    for line, row in result['lines'].items():
        print(line, json.dumps(row['summary'], sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
