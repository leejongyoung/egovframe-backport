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

from . import cache, jar_compare, jar_metadata, phase2, repeat_build, repro_profile


ARCHIVERS = ('org.apache.maven:maven-archiver', 'org.codehaus.plexus:plexus-archiver',
             'org.apache.commons:commons-compress')


def descriptor(repository, version):
    """지정 캐시의 플러그인 선언이다. 런타임에 로드한 라이브러리 목록은 아니다."""
    path = repository / 'org/apache/maven/plugins/maven-jar-plugin' / version / f'maven-jar-plugin-{version}.jar'
    if path.is_symlink() or not path.is_file() or path.stat().st_size > cache.MAX_JAR:
        raise ValueError(f'JAR 플러그인 {version} 파일 오류')
    with ZipFile(path) as archive:
        entry, = (e for e in archive.infolist() if e.filename == 'META-INF/maven/plugin.xml')
        jar_compare.check_entry(entry)
        xml = ET.fromstring(archive.read(entry))
    gav = ':'.join(xml.findtext(k, '') for k in ('groupId', 'artifactId', 'version'))
    if gav != f'org.apache.maven.plugins:maven-jar-plugin:{version}':
        raise ValueError(f'JAR 플러그인 {version} 설명자 좌표 불일치')
    declared = {}
    for ga in ARCHIVERS:
        group, name = ga.split(':')
        node, = xml.findall(f"dependencies/dependency[groupId='{group}'][artifactId='{name}']/version")
        if not re.fullmatch(r'\d+(?:\.\d+)+', node.text or ''):
            raise ValueError(f'{ga} 설명자 버전 미확인')
        declared[ga] = node.text
    return {'gav': gav, 'sha256': repeat_build.sha256(path), 'declared': declared}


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


def report(args):
    pins = cache.runtime_pins(phase2.ROOT)
    result = {}
    for line, versions in (('line43', ('4.3.2', '0.9')), ('line51', ('5.1.0',))):
        paths = {}
        selected = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] in versions}
        profile = repro_profile.profile(line, getattr(args, line).resolve(), args.repository.resolve(),
                                        selected, paths=paths)
        builds = {key: {**build, 'execution': 'default-jar'}
                  for key, build in zip(('a', 'b'), profile['builds'], strict=True)}
        result[line] = evidence(paths, builds)
    paths = jar_metadata.linux_pairs(args.linux51, args.repository)
    builds = {key: linux_build((args.linux51 / f'{key}.log').read_text(encoding='utf-8'), paths) for key in ('a', 'b')}
    result['linux51'] = evidence(paths, builds)
    return {'lines': result, 'reference_plugins': {
        repro_profile.JAR_PLUGIN: descriptor(args.plugins, repro_profile.JAR_PLUGIN),
        '3.4.1': descriptor(args.linux_plugins, '3.4.1')}}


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
    for line, row in result['lines'].items():
        print(line, json.dumps(row['summary'], sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
