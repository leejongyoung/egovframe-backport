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


def overlay_tree(original, run, files, reference):
    source = run / 'source'
    work = run / 'validation'
    # 영수증뿐 아니라 조립물 → 리소스 → target/classes → JAR을 검사한다.
    evidence = assembly.report(original, source, CENTER, work)['assembly']
    if evidence != reference:
        raise ValueError(f'{run.name}: 별도 조립 결과 불일치')
    contents, _ = vi.unpack((work / vi.BINARY.name).read_bytes())
    allowed = files.copy()
    for name, data in contents.items():
        if name.endswith('.class'):
            blob = hashlib.sha1(f'blob {len(data)}\0'.encode())
            blob.update(data)
            allowed[(vi.MODULE / recovery43.RESOURCES / name).as_posix()] = (False, blob.hexdigest())
    repeat_build.verify_source(source, allowed, built=True)
    return evidence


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
    independent(path for run in runs for path in build.dependencies(run / 'validation/deps', fetch=False))
    for name in (vi.BINARY.name, 'receipt.json'):
        independent(run / 'validation' / name for run in runs)
    _, files = repeat_build.git_source('line43', OBJECTS)
    modules = reactor43.projects(original / 'a/source/pom.xml')
    builds = []
    for run, saved, supplement in zip(runs, receipt['builds'], receipt['validation'], strict=True):
        if overlay_tree(original / run.name / 'source', run, files, reference) != supplement:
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
    return {'receipt_sha256': receipt_sha, 'builds': builds, 'assembly': reference,
            'summary': {k: v for k, v in actual.items() if k != 'jars'}}, actual['jars'], {r.gav: r.path for r in rows}


def content_delta(center, local):
    delta = {}
    for kind in jar_compare.KINDS:
        left, right = center[kind], local[kind]
        if left != right:
            delta[kind] = {'center_only': len(left.keys() - right.keys()), 'local_only': len(right.keys() - left.keys()),
                           'changed': sum(left[k] != right[k] for k in left.keys() & right.keys())}
    return delta


def compare_module(work, repository, path, original, derived):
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
            if sha not in result['center_delta_by_sha256']:
                local = jar_compare.inventory(file)
                if (local.summary['sha256'] != sha or
                        gav == whole.MVC and recovery43.CONSUMER_CLASS not in local.files['classes']):
                    raise ValueError(f'{gav}: 기본 JAR 또는 RteFieldChecks.class 불일치')
                result['center_delta_by_sha256'][sha] = content_delta(official.files, local.files)
            result[label][arm] = {'sha256': sha, 'classes': item['classes'], 'center_match': sha == original['center_sha256']}
    independent(paths)
    return result


def report(work, assembly_record):
    reference, digest = read_record(assembly_record)
    original = whole.witness(work / 'original')
    overlay, rows, paths = verify_overlay(work, original, reference['assembly'])
    overlay['assembly_report_sha256'] = digest
    prior = original.pop('modules')
    if paths.keys() != prior.keys():
        raise ValueError('원본·파생본·센터의 기본 JAR 대상 불일치')
    modules = {r['gav']: compare_module(work, CENTER, paths[r['gav']], prior[r['gav']], r) for r in rows}
    for arm in whole.ARMS:
        overlay['summary'][arm] = {
            'center_match': sum(m['overlay'][arm]['center_match'] for m in modules.values()),
            'classes': sum(m['overlay'][arm]['classes'] for m in modules.values()),
            'unchanged_from_original': sum(m['original'][arm] == m['overlay'][arm] for m in modules.values())}
    return {'original': original, 'overlay': overlay, 'modules': modules}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--work', type=Path, required=True, help='original·overlay 반복 작업을 담은 폴더')
    parser.add_argument('--assembly', type=Path, required=True, help='validation.assembly 별도 대조 JSON')
    args = parser.parse_args(argv)
    try:
        result = report(args.work.resolve(strict=True), args.assembly)
        output = BUILD / 'phase14/14'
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
