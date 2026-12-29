"""센터와 독립 반복 빌드의 기본 JAR에서 매니페스트와 내장 Maven 파일을 따로 대조한다."""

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

from verification.runtime.repro51 import run as repro51
from . import cache, jar_compare, jar_repro, phase2, provenance, rebuild_report, repeat_build


PAIRS = (('center', 'a'), ('center', 'b'), ('a', 'b'))
POM = ('pom.xml', 'pom.properties')


def record(path):
    return json.loads(path.read_bytes(), object_pairs_hook=provenance.unique_object)


def linux_pairs(work: Path, repository: Path) -> dict[str, dict[str, Path]]:
    """Linux Beta-2의 독립 컴파일 기록만 읽는다. 동일 클래스의 재포장 기록은 제외한다."""
    work, repository = work.resolve(), repository.resolve()
    receipt = record(work / 'report.json')
    releases = phase2.ROOT / 'artifacts/releases.csv'
    release = next(r for r in phase2.rows(releases, ('tag', 'commit', 'sha256')) if r['tag'] == repro51.TAG)
    if (receipt['mode'] != 'compile' or receipt['tag'] != release['tag'] or receipt['commit'] != release['commit']
            or receipt['source']['commit'] != release['commit'] or receipt['source']['tag'] != release['tag']
            or receipt['source']['root_pom_sha256'] != release['sha256']
            or receipt['source']['archive_sha256'] != repeat_build.sha256(work / 'source.tar')
            or receipt['settings_sha256'] != repeat_build.sha256(repeat_build.SETTINGS)):
        raise ValueError('Beta-2 독립 컴파일 조건 불일치')
    pins = {':'.join(p.gav): p for p in cache.runtime_pins(phase2.ROOT)
            if p.suffix == '.jar' and p.gav[2] == '5.1.0'}
    groups = receipt['modules']
    if not pins or any(groups[key].keys() != pins.keys() for key in ('a', 'b', 'a_vs_b')):
        raise ValueError('Beta-2 반복 기록과 센터 원장 좌표 불일치')
    ids = {key: repro51.check_build(work, key, pins) for key in ('a', 'b')}
    if ids != receipt['containers'] or ids['a'] == ids['b']:
        raise ValueError('Beta-2 컨테이너 기록 불일치 또는 재사용')
    paths = {}
    seen = set()
    for gav, pin in pins.items():
        row = {'center': repository / pin.relative}
        cross = groups['a_vs_b'][gav]
        for key, side in (('a', 'official'), ('b', 'rebuilt')):
            trial = groups[key][gav]
            if (trial['rebuilt'] != cross[side] or trial['official']['sha256'] != pin.sha256
                    or trial['official']['bytes'] != pin.size):
                raise ValueError(f'{gav}: 센터·반복 기록 간 JAR 불일치')
            row[key] = work / 'jars' / key / pin.relative.name
        for key, path in row.items():
            info = path.stat()
            identity = info.st_dev, info.st_ino
            expected = groups['a'][gav]['official'] if key == 'center' else groups[key][gav]['rebuilt']
            if (path.resolve() != path or not path.is_file() or identity in seen or info.st_size > cache.MAX_JAR
                    or info.st_size != expected['bytes'] or repeat_build.sha256(path) != expected['sha256']):
                raise ValueError(f'{gav}: {key} JAR 경로·재사용 또는 크기·해시 불일치')
            seen.add(identity)
        paths[gav] = row
    return paths


def original_pairs(work, repository):
    from . import repro_profile

    pins = {':'.join(p.gav): p for p in cache.runtime_pins(phase2.ROOT)
            if p.suffix == '.jar' and p.gav[2] in ('4.3.2', '0.9')}
    paths = {}
    repro_profile.profile('line43', work, repository, pins, paths=paths)
    return paths


def overlay_pairs(work, original, paths):
    """원본과 조건이 같은 별도 파생 실험이다. 원본의 미생성 좌표를 채우지 않는다."""
    baseline = record(original / 'result.json')
    receipt = record(work / 'result.json')
    shared = ('schema_version', 'line', 'module', 'source', 'seed', 'settings_sha256', 'outputTimestamp',
              'timezone', 'umask', 'tests')
    if (receipt['comparison'] != 'derived-validation-builds' or any(receipt[k] != baseline[k] for k in shared)
            or repeat_build.sha256(work / 'source.tar') != receipt['source']['archive_sha256']):
        raise ValueError('4.3.2 파생 반복 조건 불일치')
    pairs = {gav: {'center': row['center']} for gav, row in paths.items()}
    seen = set()
    for row in paths.values():
        for path in row.values():
            if path:
                info = path.stat()
                seen.add((info.st_dev, info.st_ino))
    for arm, side in (('a', 'left'), ('b', 'right')):
        source = work / arm / 'source'
        rows = repeat_build.selected(repeat_build.projects(source, receipt['source']['root_pom_sha256']), None)
        if {r.gav for r in rows} != paths.keys():
            raise ValueError('4.3.2 파생 기본 JAR 목록 불일치')
        for row, saved in zip(rows, receipt['jars'], strict=True):
            jar = repeat_build.observe(source, row, seen)
            if (not jar or row.gav != saved['gav'] or row.pom_sha256 != saved['pom_sha256']
                    or jar.summary != saved[side]):
                raise ValueError(f'{row.gav}: 파생 반복 기록과 기본 JAR 불일치')
            pairs[row.gav][arm] = source / row.path / row.target['path']
    return pairs


def attributes(raw, main):
    # 중복 주 속성·잘못된 연속행을 거부한다. 임의의 빌드 사용자·호스트 값은 출력하지 않는다.
    jar_repro.manifest_projection(raw)
    visible = {}
    for key, value in main.items():
        if ((key in ('manifest-version', 'build-jdk-spec', 'java-version') and re.fullmatch(rb'\d+(?:\.\d+)*', value))
                or key == 'created-by' and re.fullmatch(rb'Maven JAR Plugin \d+(?:\.\d+)*', value)):
            visible[key] = value.decode('ascii')
        else:
            visible[key] = {'sha256': hashlib.sha256(value).hexdigest()}
    offset = 0
    for line in raw.splitlines(keepends=True):
        offset += len(line)
        if not line.rstrip(b'\r\n'):
            break
    return {'main': visible, 'order': list(main), 'sections_sha256': hashlib.sha256(raw[offset:]).hexdigest()}


def properties_match(raw, gav):
    # 두 플러그인이 쓰는 리터럴 GAV 세 줄만 해석한다. 주석·순서 등도 파일 해시에는 포함한다.
    fields = {}
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith((b'#', b'!')):
            continue
        key, sep, value = line.partition(b'=')
        if not sep or key in fields:
            return False
        fields[key] = value
    return fields == dict(zip((b'groupId', b'artifactId', b'version'), gav.encode().split(b':'), strict=True))


def observe(path, gav):
    if path is None:
        return None
    jar = jar_compare.inventory(path)
    files = jar.files['metadata']
    group, name, _ = gav.split(':')
    base = f'META-INF/maven/{group}/{name}/'
    result = {'sha256': jar.summary['sha256'], 'files': files, 'manifest': None, 'gav_match': {}}
    with ZipFile(path) as archive:
        def read(key):
            data = archive.read(key)
            if hashlib.sha256(data).hexdigest() != files[key]:
                raise ValueError(f'{gav}: 대조 중 내장 파일 변경')
            return data

        for key in files:
            if key.upper() == jar_compare.MANIFEST:
                result['manifest'] = {'path': key, **attributes(read(key), jar.main)}
        for suffix in POM:
            key = base + suffix
            match = None
            if key in files:
                if jar.entries[key].file_size > cache.MAX_POM:
                    raise ValueError(f'{gav}: 내장 Maven 파일 크기 제한 초과')
                raw = read(key)
                if suffix == 'pom.xml':
                    coords, packaging = rebuild_report.coordinates(ET.fromstring(raw))
                    match = ':'.join(coords) == gav and packaging == 'jar'
                else:
                    match = properties_match(raw, gav)
            result['gav_match'][suffix] = match
    return result


def delta(left, right, gav):
    if left is None or right is None:
        return None
    x, y = left['files'], right['files']
    a, b = left['manifest'], right['manifest']
    group, name, _ = gav.split(':')
    result = {'jar_equal': left['sha256'] == right['sha256'],
              'left_only': sorted(x.keys() - y.keys()), 'right_only': sorted(y.keys() - x.keys()),
              'changed': sorted(k for k in x.keys() & y.keys() if x[k] != y[k]),
              'manifest_equal': False, 'main_changes': None, 'common_order_changed': None,
              'sections_changed': None}
    if a and b:
        common = a['main'].keys() & b['main'].keys()
        result.update(manifest_equal=a['path'] == b['path'] and x[a['path']] == y[b['path']],
                      main_changes=sorted(k for k in a['main'].keys() | b['main'].keys()
                                          if a['main'].get(k) != b['main'].get(k)),
                      common_order_changed=([k for k in a['order'] if k in common]
                                            != [k for k in b['order'] if k in common]),
                      sections_changed=a['sections_sha256'] != b['sections_sha256'])
    for suffix in POM:
        key = f'META-INF/maven/{group}/{name}/{suffix}'
        result[suffix] = key in x and x[key] == y.get(key)
    result['gav_match'] = all(all(item['gav_match'].values()) for item in (left, right))
    result['metadata_match'] = result['manifest_equal'] and result['gav_match'] and x == y
    return result


def compare(paths):
    modules = {}
    summary = {}
    for gav, row in paths.items():
        inputs = {arm: observe(path, gav) for arm, path in row.items()}
        pairs = {f'{x}_{y}': delta(inputs[x], inputs[y], gav) for x, y in PAIRS}
        modules[gav] = {'inputs': inputs, 'pairs': pairs}
    for x, y in PAIRS:
        key = f'{x}_{y}'
        rows = [m['pairs'][key] for m in modules.values() if m['pairs'][key] is not None]
        fields = ('jar_equal', 'manifest_equal', *POM, 'gav_match', 'metadata_match', 'common_order_changed')
        summary[key] = {'expected': len(modules), 'compared': len(rows),
                        'missing': sorted(gav for gav, m in modules.items() if m['pairs'][key] is None),
                        'main_changes': Counter(k for r in rows for k in r['main_changes'] or ()),
                        **{field: sum(r[field] is True for r in rows) for field in fields}}
    return {'modules': modules, 'summary': summary}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ('line43', 'linux51', 'repository', 'output'):
        parser.add_argument('--' + key, required=True, type=Path)
    parser.add_argument('--overlay43', type=Path, help='원본과 분리하여 표시할 Validation 파생 반복')
    parser.add_argument('--strict', action='store_true', help='미생성 또는 메타데이터 불일치 시 종료 1')
    args = parser.parse_args(argv)
    try:
        work, linux, repository = (p.resolve() for p in (args.line43, args.linux51, args.repository))
        inputs = [work, linux, repository]
        if args.overlay43:
            inputs.append(args.overlay43.resolve())
        output = args.output.resolve()
        if (output.suffix != '.json' or args.output.is_symlink() or output.exists()
                or not output.is_relative_to(phase2.ROOT / 'build') or any(output.is_relative_to(p) for p in inputs)):
            parser.error('입력과 분리된 build/ 아래 새 JSON 파일이 필요합니다.')
        original = original_pairs(work, repository)
        result = {'line43': compare(original), 'linux51': compare(linux_pairs(linux, repository))}
        if args.overlay43:
            result['overlay43'] = compare(overlay_pairs(args.overlay43.resolve(), work, original))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
    except (OSError, ValueError, csv.Error, KeyError, TypeError, ET.ParseError, BadZipFile, RuntimeError,
            EOFError, zlib.error) as exc:
        parser.exit(2, f'JAR 메타데이터 대조 실패: {exc}\n')
    for line, report in result.items():
        print(line, json.dumps(report['summary'], sort_keys=True))
    return int(args.strict and any(row['metadata_match'] != row['expected']
                                   for report in result.values() for row in report['summary'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
