"""macOS와 Linux의 원본 전체 빌드 두 벌을 대조한다. Beta-2의 별도 컴파일·재포장은 대조군이다."""

import argparse
import csv
import hashlib
import json
import re
import stat
import tarfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from verification.runtime.container.run import FINGERPRINTS
from verification.runtime.repro51 import run as repro51
from . import cache, jar_compare, jar_metadata, manifest_build, native_compare, phase2, repeat_build, repro_profile


ARMS = ('a', 'b')
SIDES = {'a': 'left', 'b': 'right'}


LINUX_JDK = {'line43': ('1.8.0_504', 'Temurin', '/opt/java/openjdk/jre'),
             'line51': ('17.0.20.1', 'Eclipse Adoptium', '/opt/java/openjdk')}


def separate_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f'{path.name}: 독립 사본이 아닌 파일 또는 링크')
    return info


def source_inventory(line, work, record):
    source = record['source']
    # settings()에서 대조한 실제 tar 해시를 반복 영수증 밖의 태그별 기준에도 묶는다.
    if ('validation' in record or any(source[k] != v for k, v in native_compare.SOURCES[line].items())):
        raise ValueError(f'{line}: 지원하는 Git 원본 아카이브가 아님')
    path = work / 'source.tar'
    separate_file(path)
    files = {}
    with tarfile.open(path, 'r:') as archive:
        for entry in archive:
            if entry.isdir():
                continue
            if not entry.isfile() or entry.name in files or 'target' in Path(entry.name).parts:
                raise ValueError(f'{line}: 지원하지 않는 원본 항목: {entry.name}')
            with archive.extractfile(entry) as stream:
                files[entry.name] = (bool(entry.mode & 0o100), hashlib.file_digest(stream, 'sha256').hexdigest())
        if archive.pax_headers.get('comment') != source['commit'] or len(files) != source['files']:
            raise ValueError(f'{line}: Git 아카이브 커밋·파일 수 불일치')
    return files


def extraction(source, files, projects, *, poms_only=False):
    if source.resolve() != source or not source.is_dir():
        raise ValueError('원본 추출 경로 오류')
    targets = {source / row.path / 'target' for row in projects}
    if poms_only:
        poms = {}
        for row in projects:
            name = (Path(row.path) / 'pom.xml').as_posix()
            if files is not None and row.pom_sha256 != files[name][1]:
                raise ValueError(f'Git 원본 POM 불일치: {name}')
            poms[name] = row.pom_sha256
        files = poms
    count = 0
    for directory, dirs, names in source.walk():
        if 'target' in dirs and directory / 'target' in targets:
            dirs.remove('target')
        for name in names:
            path = directory / name
            info = separate_file(path)
            relative = path.relative_to(source).as_posix()
            if relative not in files:
                raise ValueError(f'원본에 없는 추가 파일: {relative}')
            # Linux POM의 해시는 projects()가 이미 실제 파일에서 계산했다.
            if not poms_only and (bool(info.st_mode & 0o100), repeat_build.sha256(path)) != files[relative]:
                raise ValueError(f'원본 추출 내용·권한 불일치: {relative}')
            count += 1
    if count != len(files):
        raise ValueError(f'원본 추출 파일 누락: {count}/{len(files)}')
    return count


def repository_copy(repository, seed):
    if repository.resolve() != repository or not repository.is_dir():
        raise ValueError('독립 Maven 캐시 경로 오류')
    digest = hashlib.sha256()
    count = 0
    # repeat_build.copy_seed와 같은 경로 순서·형식으로 보관된 두 사본을 각각 다시 읽는다.
    for path in sorted(repository.rglob('*')):
        if not path.is_symlink() and path.is_dir():
            continue
        separate_file(path)
        relative = path.relative_to(repository).as_posix()
        digest.update(relative.encode() + b'\0' + bytes.fromhex(repeat_build.sha256(path)))
        count += 1
    if not count or count != seed['files'] or digest.hexdigest() != seed['sha256']:
        raise ValueError('보관 Maven 캐시와 초기 지문 불일치')


def executions(line, log, projects, root):
    clean = re.findall(r'^\[INFO\] --- clean:[\d.]+:clean \(default-clean\) @ (\S+) ---$', log, re.M)
    if sorted(clean) != sorted(row.gav.split(':')[1] for row in projects):
        raise ValueError(f'{line}: clean 실행 모듈 불일치')
    rows = repeat_build.selected(projects, None)
    targets = {row.gav.split(':')[1]: root / row.path / row.target['path'] for row in rows if row.target}
    compilers = manifest_build.executions(log.splitlines(), repro_profile.JAR_PLUGIN, targets)
    expected = {r.gav.split(':')[1]: '3.15.0' if r.gav == repro_profile.VALIDATION else repro_profile.COMPILER[line]
                for r in rows}
    if compilers != expected:
        raise ValueError(f'{line}: compiler 실행 대상·버전 불일치')
    return {'log_sha256': hashlib.sha256(log.encode()).hexdigest(), 'clean_projects': len(clean),
            'target_paths': len(targets), 'compiler_plugins': sorted(set(compilers.values())),
            'jar_plugin': repro_profile.JAR_PLUGIN}


def mac_inputs(line, work, record, builds):
    files = source_inventory(line, work, record)
    for arm, build in zip(ARMS, builds, strict=True):
        directory = work / arm
        source = directory / 'source'
        projects = repeat_build.projects(source, record['source']['root_pom_sha256'])
        build['source_files'] = extraction(source, files, projects)
        repository = directory / 'repository'
        repository_copy(repository, record['seed'])
        if repeat_build.check_seed(repository, projects, source) != record['seed']['pinned_jars']:
            raise ValueError(f'{line} {arm}: 원장 대조 캐시 수 불일치')
        path = directory / 'package.log'
        separate_file(path)
        build.update(executions(line, path.read_bytes().decode(), projects, source))
    return files


def linux_toolchain(line, log):
    java, vendor, runtime = LINUX_JDK[line]
    markers = {'Apache Maven ': re.escape(repro_profile.MAVEN) + r' \([0-9a-f]{40}\)',
               'Maven home: ': '/usr/share/maven',
               'Java version: ': re.escape(f'{java}, vendor: {vendor}, runtime: {runtime}'),
               'Default locale: ': 'en, platform encoding: UTF-8',
               'OS name: ': r'"linux", version: "[^"]+", arch: "aarch64", family: "unix"'}
    for prefix, pattern in markers.items():
        values = re.findall('^' + re.escape(prefix) + '(.*)$', log, re.M)
        if len(values) != 1 or not re.fullmatch(pattern, values[0]):
            raise ValueError(f'{line}: Linux 도구 로그 불일치: {prefix}')
    return {'java': java, 'vendor': vendor, 'maven': repro_profile.MAVEN, 'os': 'Linux arm64',
            'locale': 'en', 'encoding': 'UTF-8'}


def linux_full(line, work, settings, originals, *, archive_files=None):
    receipt = jar_metadata.record(work / 'pair.json')
    if ('validation' in receipt or receipt['target'] != line or receipt['tag'] != settings['tag']
            or receipt['platform'] != 'linux/arm64'
            or receipt['outputTimestamp'] != settings['outputTimestamp']
            or receipt['inputs']['settings.sha256'] != settings['settings_sha256']
            or not re.fullmatch('sha256:[0-9a-f]{64}', receipt['image'])):
        raise ValueError(f'{line}: Linux 원본 전체 빌드 조건 불일치')
    goals = 'clean package' if line == 'line43' else 'clean verify'
    paths = {row['gav']: {} for row in originals}
    builds = {}
    for arm, side in SIDES.items():
        directory = work / arm
        for key in FINGERPRINTS:
            separate_file(directory / key)
            digest = (directory / key).read_text('ascii').strip()
            if not re.fullmatch('[0-9a-f]{64}', digest) or digest != receipt['inputs'][key]:
                raise ValueError(f'{line} {arm}: {key} 입력 지문 불일치')
        separate_file(directory / 'maven.exit')
        separate_file(directory / 'build.log')
        status = int((directory / 'maven.exit').read_text('ascii'))
        log = (directory / 'build.log').read_bytes().decode()
        build = linux_toolchain(line, log)
        result = 'SUCCESS' if status == 0 else 'FAILURE'
        if (status not in (0, 1) or status != receipt['exit'][arm]
                or not re.match(rf'target={line} uid=\d+ platform=linux/aarch64 goals={goals}$', log, re.M)
                or log.count('\ntarget=')
                or re.findall(r'^\[INFO\] BUILD (\S+)$', log, re.M) != [result]):
            raise ValueError(f'{line} {arm}: Linux 로그·종료 코드 불일치')
        source = directory / 'source'
        projects = repeat_build.projects(source, settings['root_pom_sha256'])
        build['poms'] = extraction(source, archive_files, projects, poms_only=True)
        build.update(executions(line, log, projects, Path('/tmp/source')))
        rows = repeat_build.selected(projects, None)
        for row, saved, original in zip(rows, receipt['comparison']['jars'], originals, strict=True):
            if (row.gav != saved['gav'] or row.gav != original['gav'] or row.pom_sha256 != saved['pom_sha256']
                    or row.pom_sha256 != original['pom_sha256'] or (row.target is None) != (saved[side] is None)):
                raise ValueError(f'{line} {arm}: 모듈·POM 또는 기본 JAR 유무 불일치')
            paths[row.gav][arm] = source / row.path / row.target['path'] if row.target else None
        builds[arm] = {'exit': status, **build}
    if builds['a']['log_sha256'] == builds['b']['log_sha256']:
        raise ValueError(f'{line}: 독립 Linux 로그 미확인')
    return paths, receipt['comparison']['jars'], {'goals': goals, 'builds': builds, 'inputs': receipt['inputs'],
                                                 'image': receipt['image']}


def repack_inputs(work, receipt, compile_record, pins):
    # 초기 재포장 기록에는 mode가 없었다. 포장 전용 로그와 고정 원본 기록을 모두 요구한다.
    if (receipt.get('mode', 'repack') != 'repack' or 'compilation' in receipt or 'source' in receipt
            or receipt['original_record_sha256'] != repro51.RECORD_SHA256
            or repeat_build.sha256(repro51.RECORD) != repro51.RECORD_SHA256
            or any(receipt[k] != compile_record[k] for k in ('tag', 'commit', 'image', 'source_date_epoch', 'umasks'))
            or receipt['umasks'] != {'a': '022', 'b': '022'} or not receipt['source_date_epoch']):
        raise ValueError('Beta-2 고정 시각 재포장 대조군 불일치')
    original, = (r for r in jar_metadata.record(repro51.RECORD)['lines'] if r['tag'] == repro51.TAG)
    source = {r['gav']: r for r in original['modules'] if r['packaging'] == 'jar'}
    groups = receipt['modules']
    if source.keys() != pins.keys() or any(groups[k].keys() != pins.keys() for k in (*ARMS, 'a_vs_b', 'original')):
        raise ValueError('Beta-2 재포장 좌표 불일치')
    for arm in ARMS:
        log = (work / f'{arm}.log').read_text(encoding='utf-8')
        check_repack_log(log, pins)
    return source


def check_repack_log(log, pins):
    goals = re.findall(r'^\[INFO\] --- (\S+) \(\S+\) @ (\S+) ---$', log, re.M)
    if (sorted(goals) != sorted(('jar:3.4.1:jar', p.gav[1]) for p in pins.values())
            or re.findall(r'^\[INFO\] BUILD (\S+)$', log, re.M) != ['SUCCESS']):
        raise ValueError('재포장 전용 로그 아님')


def check_controls(gav, jars, source, row, compile_work, compilation, repack):
    project = row['path']
    baseline = jar_compare.inventory(repro51.SOURCE / project / row['target']['path'])
    groups = repack['modules']
    if (baseline.summary['sha256'] != row['target']['sha256']
            or baseline.summary != groups['original'][gav]['rebuilt']):
        raise ValueError(f'{gav}: 재포장 전 원본 불일치')
    java = ['/tmp/tree/' + p.relative_to(source).as_posix()
            for p in (source / project / 'src/main/java').rglob('*.java')]
    for arm, side in (('a', 'official'), ('b', 'rebuilt')):
        compiled = jars[f'compile_{arm}']
        compiler = compile_work / 'jars' / arm / 'compiler' / project
        if (compiled.summary != compilation['modules'][arm][gav]['rebuilt']
                or repro51.check_compilation(compiler, java, compiled) != compilation['compilation'][arm][gav]):
            raise ValueError(f'{gav}: 독립 컴파일 기록 불일치')
        repro51.check_time(compiled, compilation['source_date_epoch'])
        packed = jars[f'repack_{arm}']
        if (packed.summary != groups[arm][gav]['rebuilt'] or packed.summary != groups['a_vs_b'][gav][side]
                or groups[arm][gav]['official'] != jars['center'].summary):
            raise ValueError(f'{gav}: 재포장 기록 불일치')
        repro51.check_copy(baseline, packed, repack['source_date_epoch'])


def observe(path, expected, seen, known):
    if path is None:
        return None
    info = path.stat()
    key = info.st_dev, info.st_ino
    if key in seen or path.resolve() != path or not path.is_file() or info.st_size > cache.MAX_JAR:
        raise ValueError(f'{path.name}: JAR 재사용 또는 경로·크기 오류')
    seen.add(key)
    # 같은 좌표에서 해시가 같은 파일은 ZIP을 다시 풀지 않는다.
    digest = repeat_build.sha256(path)
    if digest not in known:
        known[digest] = jar_compare.inventory(path)
    jar = known[digest]
    if jar.summary['sha256'] != digest or (expected is not None and jar.summary != expected):
        raise ValueError(f'{path.name}: 기본 JAR과 기록 불일치')
    return jar


def compare(x, y):
    if x is None or y is None:
        return None
    same = x.summary['sha256'] == y.summary['sha256']
    changed = [] if same else [k for k in jar_compare.KINDS if x.files[k] != y.files[k]]
    result = {'identical': same, 'changed_payloads': changed,
              'bytecode_match': bool(x.summary['classes']) and 'classes' not in changed}
    if not same:
        result['zip'] = repro_profile.zip_delta(x, y)
    return result


def module_result(jars, pairs):
    full = [jars[f'{t}_{arm}'] for t in ('mac', 'linux') for arm in ARMS]
    comparisons = {}
    # a·b가 같은 경우 센터 및 대조군과의 ZIP 차이도 한 번만 계산한다.
    deltas = {}
    for left, right in pairs:
        x, y = jars[left], jars[right]
        key = (x.summary['sha256'] if x else None, y.summary['sha256'] if y else None)
        if key not in deltas:
            deltas[key] = compare(x, y)
        comparisons[f'{left}_vs_{right}'] = deltas[key]
    return {'outputs': {k: v.summary if v else None for k, v in jars.items()},
            'full_identical': all(full) and len({j.summary['sha256'] for j in full}) == 1,
            'comparisons': comparisons}


def summarize(modules, success):
    totals = {}
    for key in next(iter(modules.values()))['comparisons']:
        pairs = [m['comparisons'][key] for m in modules.values() if m['comparisons'][key] is not None]
        totals[key] = {'compared': len(pairs), 'identical': sum(p['identical'] for p in pairs),
                       'payload_match': sum(not p['changed_payloads'] for p in pairs),
                       'bytecode_match': sum(p['bytecode_match'] for p in pairs)}
    same = sum(m['full_identical'] for m in modules.values())
    return {'expected': len(modules), 'full_identical': same, 'full_pass': success and same == len(modules),
            'comparisons': totals}


def report(line, mac_work, linux_work, repository, pins, *, compile_work=None, repack_work=None):
    mac_paths = {}
    mac = repro_profile.profile(line, mac_work, repository, pins, paths=mac_paths)
    record = jar_metadata.record(mac_work / 'result.json')
    files = mac_inputs(line, mac_work, record, mac['builds'])
    linux_paths, rows, linux = linux_full(line, linux_work, mac['settings'], record['jars'], archive_files=files)
    linux['retained_inputs'] = {'source': 'poms-and-fingerprint', 'repository': 'fingerprint-only'}
    trials = {'mac': mac_paths, 'linux': linux_paths}
    conditions = {'mac': {'goals': 'clean package', 'builds': mac['builds'], 'source': record['source'],
                          'seed': record['seed'], 'retained_inputs': {'source': 'archive-and-copies',
                                                                      'repository': 'copies'}},
                  'linux': linux}
    edges = [('mac', 'linux')]
    if line == 'line51':
        trials['compile'] = jar_metadata.linux_pairs(compile_work, repository)
        compilation = jar_metadata.record(compile_work / 'report.json')
        if compilation['source']['archive_sha256'] != record['source']['archive_sha256']:
            raise ValueError('Beta-2 macOS·Linux 컴파일 원본 아카이브 불일치')
        repack = jar_metadata.record(repack_work / 'report.json')
        inputs = repack_inputs(repack_work, repack, compilation, pins)
        trials['repack'] = {gav: {arm: repack_work / 'jars' / arm / pin.relative.name for arm in ARMS}
                            for gav, pin in pins.items()}
        conditions['compile'] = {'goals': 'clean compile jar:jar', 'containers': compilation['containers']}
        conditions['repack'] = {'goals': 'jar:jar', 'original_record_sha256': repack['original_record_sha256']}
        edges.extend([('mac', 'compile'), ('linux', 'compile'), ('compile', 'repack')])
    pairs = [(f'{t}_a', f'{t}_b') for t in trials]
    pairs.extend((f'{x}_{arm}', f'{y}_{arm}') for x, y in edges for arm in ARMS)
    pairs.extend(('center', f'{t}_{arm}') for t in trials for arm in ARMS)
    modules = {}
    seen = set()
    for original, saved in zip(record['jars'], rows, strict=True):
        gav = original['gav']
        known = {}
        jars = {'center': observe(mac_paths[gav]['center'], None, seen, known)}
        if jars['center'].summary['sha256'] != pins[gav].sha256:
            raise ValueError(f'{gav}: 센터 JAR 변경')
        for trial, paths in trials.items():
            for arm, side in SIDES.items():
                expected = original[side] if trial == 'mac' else saved[side] if trial == 'linux' else None
                jar = observe(paths[gav][arm], expected, seen, known)
                if gav == repro_profile.VALIDATION and jar and jar.summary['classes']:
                    raise ValueError(f'{trial} {arm}: 원본 validation에 클래스 보충')
                jars[f'{trial}_{arm}'] = jar
        if line == 'line51':
            check_controls(gav, jars, mac_work / 'a/source', inputs[gav], compile_work, compilation, repack)
        modules[gav] = module_result(jars, pairs)
    success = all(b['exit'] == 0 for b in (*mac['builds'], *linux['builds'].values()))
    return {'tag': record['source']['tag'], 'conditions': conditions, 'summary': summarize(modules, success),
            'modules': modules}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ('mac43', 'linux43', 'mac51', 'linux51', 'compile51', 'repack51', 'repository', 'output'):
        parser.add_argument('--' + key, required=True, type=Path)
    parser.add_argument('--strict', action='store_true', help='원본 전체 빌드 네 번의 성공·일치 미충족 시 종료 1')
    args = parser.parse_args(argv)
    try:
        roots = {k: v.resolve() for k, v in vars(args).items() if isinstance(v, Path) and k != 'output'}
        output = args.output.resolve()
        if (args.output.is_symlink() or output.suffix != '.json' or output.exists()
                or not output.is_relative_to(phase2.ROOT / 'build')
                or any(output.is_relative_to(p) for p in roots.values())):
            parser.error('입력과 분리된 build/ 아래 새 JSON 파일이 필요합니다.')
        pins = cache.runtime_pins(phase2.ROOT)
        result = {}
        for n, versions in (('43', ('4.3.2', '0.9')), ('51', ('5.1.0',))):
            selected = {':'.join(p.gav): p for p in pins if p.suffix == '.jar' and p.gav[2] in versions}
            result['line' + n] = report('line' + n, roots['mac' + n], roots['linux' + n], roots['repository'],
                                       selected, compile_work=roots['compile51'], repack_work=roots['repack51'])
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write('\n')
    except (OSError, ValueError, KeyError, TypeError, csv.Error, BadZipFile, ET.ParseError, zlib.error,
            tarfile.TarError, RuntimeError, EOFError) as exc:
        parser.exit(2, f'독립 산출물 대조 실패: {exc}\n')
    for name, row in result.items():
        print(name, row['summary']['full_identical'], '/', row['summary']['expected'])
    return int(args.strict and not all(r['summary']['full_pass'] for r in result.values()))


if __name__ == '__main__':
    raise SystemExit(main())
