"""4.3.2 원본 두 번과 validation을 각각 새로 조립한 파생본 두 번을 좌표별로 대조한다."""

import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from tools import jar_compare, manifest_build, provenance, reactor43, recovery43, repeat_build, repro_profile
from tools import validation_inputs as vi
from verification.runtime.validation import assembly, build

from . import whole
from .build import BUILD, OBJECTS, ROOT
from .repeat import CENTER

RETAINED = {'original': BUILD / 'phase13/10/run-j3a_jdve/original/source43',
            'overlay': BUILD / 'phase9/04/rebuilt/source43'}
ASSEMBLY = BUILD / 'phase9/03'


def read_record(path):
    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=provenance.unique_object), hashlib.sha256(raw).hexdigest()


def independent(paths):
    seen = set()
    for path in paths:
        stat = path.stat()
        key = stat.st_dev, stat.st_ino
        if path.is_symlink() or key in seen:
            raise ValueError(f'별도 생성 파일이 아님: {path}')
        seen.add(key)


def control(record):
    """외부 JSON의 조립 요약만 떼어 쓰지 않고 그 원본·보충본까지 다시 읽는다."""
    saved, digest = read_record(record)
    pins = vi.pins(ROOT)
    vi.checked(CENTER / vi.SOURCES, pins[vi.SOURCES])
    actual = assembly.report(RETAINED['original'], RETAINED['overlay'], CENTER, ASSEMBLY)
    if provenance.encode(saved) != provenance.encode(actual):
        raise ValueError('보관 원본·재조립본과 별도 대조 기록 불일치')
    return actual['assembly'], digest


def overlay_tree(original, run, files, reference):
    source = run / 'source'
    work = run / 'validation'
    # 영수증뿐 아니라 조립물 → 리소스 → target/classes → JAR을 검사한다.
    trace = assembly.report(original, source, CENTER, work)
    if trace['assembly'] != reference:
        raise ValueError(f'{run.name}: 별도 조립 결과 불일치')
    contents, _ = vi.unpack((work / vi.BINARY.name).read_bytes())
    allowed = files.copy()
    for name, data in contents.items():
        if name.endswith('.class'):
            blob = hashlib.sha1(f'blob {len(data)}\0'.encode())
            blob.update(data)
            allowed[(vi.MODULE / recovery43.RESOURCES / name).as_posix()] = (False, blob.hexdigest())
    repeat_build.verify_source(source, allowed, built=True)
    return trace


def verify_overlay(work, baseline, reference):
    original, overlay = work / 'original', work / 'overlay'
    initial, digest = read_record(original / 'result.json')
    receipt, receipt_sha = read_record(overlay / 'result.json')
    shared = ('schema_version', 'line', 'module', 'source', 'seed', 'settings_sha256', 'outputTimestamp',
              'timezone', 'umask', 'tests')
    if (digest != baseline['receipt_sha256'] or receipt['comparison'] != 'derived-validation-builds' or
            any(receipt[k] != initial[k] for k in shared) or
            repeat_build.sha256(overlay / 'source.tar') != initial['source']['archive_sha256']):
        raise ValueError('원본과 파생본의 빌드 조건 불일치')
    runs = [overlay / arm for arm in whole.ARMS]
    assemblies = [ASSEMBLY, *(run / 'validation' for run in runs)]
    independent(path for folder in assemblies for path in build.dependencies(folder / 'deps', fetch=False))
    for name in (vi.BINARY.name, 'receipt.json'):
        independent(folder / name for folder in assemblies)
    _, files = repeat_build.git_source('line43', OBJECTS)
    modules = reactor43.projects(original / 'a/source/pom.xml')
    builds, traces = [], {}
    for run, saved, supplement in zip(runs, receipt['builds'], receipt['validation'], strict=True):
        trace = overlay_tree(original / run.name / 'source', run, files, reference)
        traces[run.name] = trace
        if trace['assembly'] != supplement or supplement['javac'] != saved['java']:
            raise ValueError(f'{run.name}: 파생 조립 기록 불일치')
        rows = repeat_build.selected(repeat_build.projects(run / 'source', initial['source']['root_pom_sha256']), None)
        raw = (run / 'package.log').read_bytes()
        log = raw.decode('utf-8')
        result = repro_profile.toolchain('line43', log, saved, rows)
        result['package_log_sha256'] = hashlib.sha256(raw).hexdigest()
        result['reactor'] = reactor43.verify(log, modules, recovered=True)
        whole.compile_inputs(log, baseline['java_sources'])
        targets = {row.gav.split(':')[1]: run / 'source' / row.path / row.target['path'] for row in rows if row.target}
        manifest_build.executions(log.splitlines(), repro_profile.JAR_PLUGIN, targets)
        builds.append(result)
    actual = repeat_build.compare('line43', *(run / 'source' for run in runs))
    if (any(receipt[key] != value for key, value in actual.items()) or
            receipt['passed'] is not (actual['identical'] == actual['expected'])):
        raise ValueError('파생 반복 기록과 실제 JAR 불일치')
    report = {'receipt_sha256': receipt_sha, 'builds': builds, 'assembly': reference,
              'summary': {k: v for k, v in actual.items() if k != 'jars'}}
    return report, actual['jars'], {r.gav: r.path for r in rows}, traces


def content_delta(center, local):
    delta = {}
    for kind in jar_compare.KINDS:
        left, right = center[kind], local[kind]
        if left != right:
            delta[kind] = {'center_only': len(left.keys() - right.keys()), 'local_only': len(right.keys() - left.keys()),
                           'changed': sum(left[k] != right[k] for k in left.keys() & right.keys())}
    return delta


def validation_bytes(official, local, retained, trace, label):
    """같은 수·경로라도 최종 JAR의 클래스나 Maven 정보가 섞이면 대조를 중단한다."""
    stage = trace['original' if label == 'original' else 'reconstructed']
    source_only = retained['original']
    if (any(stage[k] != local.summary[k] for k in ('bytes', 'sha256', 'classes', 'resources')) or
            local.files != retained[label].files or source_only.files['classes'] or
            local.files['resources'] != source_only.files['resources']):
        raise ValueError(f'{label}: validation 조립 경로·보관 대조군과 최종 JAR 불일치')
    if (any(e.date_time != repro_profile.CENTRAL_TIME for e in local.entries.values()) or
            any(e.local_date_time != repro_profile.LOCAL_TIME for e in local.local.values())):
        raise ValueError(f'{label}: validation 반복 빌드 고정 시각 불일치')
    evidence = trace['assembly']
    trees, matches = {}, {}
    for kind in ('classes', 'resources'):
        files = local.files[kind]
        if files:
            digest = hashlib.sha256()
            for name in sorted(files):
                vi.update_tree(digest, name, files[name])
            trees[kind] = digest.hexdigest()
        matches[kind] = sum(official.files[kind].get(name) == sha for name, sha in files.items())
    expected = evidence['tree_sha256']
    if label == 'original':
        expected = {'resources': expected['resources']}
    if (trees != expected or official.summary['sha256'] != evidence['center_sha256'] or
            label == 'overlay' and matches['classes'] != evidence['identical_classes']):
        raise ValueError(f'{label}: validation 최종 JAR과 조립 영수증의 내용 불일치')
    result = {'retained_sha256': retained[label].summary['sha256'], 'tree_sha256': trees, 'center_identical': matches}
    if label == 'overlay':
        result.update(receipt_sha256=evidence['receipt_sha256'], assembly_sha256=evidence['sha256'],
                      source_only={'sha256': source_only.summary['sha256'], 'added_classes': local.summary['classes'],
                                   'identical_resources': local.summary['resources']})
    return result


def compare_module(work, repository, path, original, derived, *, traces=None):
    gav = derived['gav']
    group, name, version = gav.split(':')
    jar = f'{name}-{version}.jar'
    center = repository / group.replace('.', '/') / name / version / jar
    official = jar_compare.inventory(center)
    if official.summary['sha256'] != original['center_sha256']:
        raise ValueError(f'{gav}: 센터 원장 불일치')
    result = {'center_sha256': original['center_sha256'], 'original': {'status': original['status']},
              'overlay': {'status': derived['status']}, 'center_delta_by_sha256': {}}
    paths = [center]
    retained = {}
    if gav == repro_profile.VALIDATION:
        for label, source in RETAINED.items():
            file = source / vi.MODULE / 'target' / vi.BINARY.name
            paths.append(file)
            retained[label] = jar_compare.inventory(file)
    for arm, side in zip(whole.ARMS, ('left', 'right'), strict=True):
        for label, item in (('original', original[arm]), ('overlay', derived[side])):
            if item is None:
                if label != 'original' or gav != whole.MVC:
                    raise ValueError(f'{gav}: 빌드 성공 후 기본 JAR 누락')
                result[label][arm] = None
                result[label]['diagnostic'] = original['diagnostic']
                continue
            file = work / label / arm / 'source' / path / 'target' / jar
            paths.append(file)
            sha = item['sha256']
            entry = {'sha256': sha, 'classes': item['classes'], 'center_match': sha == original['center_sha256']}
            if retained or sha not in result['center_delta_by_sha256']:
                local = jar_compare.inventory(file)
                if (local.summary['sha256'] != sha or
                        gav == whole.MVC and recovery43.CONSUMER_CLASS not in local.files['classes']):
                    raise ValueError(f'{gav}: 기본 JAR 또는 RteFieldChecks.class 불일치')
                if retained:
                    entry['validation'] = validation_bytes(official, local, retained, traces[arm], label)
                if sha not in result['center_delta_by_sha256']:
                    result['center_delta_by_sha256'][sha] = content_delta(official.files, local.files)
            result[label][arm] = entry
    independent(paths)
    return result


def report(work, assembly_record):
    reference, digest = control(assembly_record)
    original = whole.witness(work / 'original')
    overlay, rows, paths, traces = verify_overlay(work, original, reference)
    overlay['assembly_report_sha256'] = digest
    prior = original.pop('modules')
    if paths.keys() != prior.keys():
        raise ValueError('원본·파생본·센터의 기본 JAR 대상 불일치')
    modules = {r['gav']: compare_module(work, CENTER, paths[r['gav']], prior[r['gav']], r, traces=traces)
               for r in rows}
    for arm in whole.ARMS:
        overlay['summary'][arm] = {
            'center_match': sum(m['overlay'][arm]['center_match'] for m in modules.values()),
            'classes': sum(m['overlay'][arm]['classes'] for m in modules.values()),
            'unchanged_from_original': sum(m['original'][arm] == m['overlay'][arm] for m in modules.values())}
    return {'original': original, 'overlay': overlay, 'modules': modules,
            'original_center_command_verified': False, 'decision': 'HOLD'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--work', type=Path, required=True, help='original·overlay 반복 작업을 담은 폴더')
    parser.add_argument('--assembly', type=Path, required=True, help='validation.assembly 별도 대조 JSON')
    args = parser.parse_args(argv)
    try:
        result = report(args.work.resolve(strict=True), args.assembly)
        output = BUILD / 'phase15/10'
        output.mkdir(parents=True, exist_ok=True)
        path = Path(tempfile.mkdtemp(dir=output, prefix='comparison-')) / 'report.json'
        with path.open('xb') as stream:
            stream.write(provenance.encode(result))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, ET.ParseError, BadZipFile, RuntimeError,
            subprocess.CalledProcessError, EOFError, zlib.error) as exc:
        parser.exit(2, f'4.3.2 독립 반복 대조 실패: {exc}\n')
    print(path.relative_to(ROOT))
    for label in ('original', 'overlay'):
        print(label, json.dumps(result[label]['summary'], sort_keys=True))
    overlay = result['overlay']['summary']
    return int(not result['original']['summary']['local_pass'] or overlay['identical'] != overlay['expected'])


if __name__ == '__main__':
    raise SystemExit(main())
