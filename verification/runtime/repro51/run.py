"""Beta-2 독립 재컴파일 또는 기존 출력 재포장 두 번을 서로, 또 센터와 대조한다."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from zipfile import BadZipFile

from tools import cache, jar_compare, jar_delta, jar_times, phase2, rebuild_report, repeat_build

ROOT = phase2.ROOT
BUILD = ROOT / 'build'
SOURCE = BUILD / 'phase8/05/source51'
RECORD = BUILD / 'phase8/12/original.json'
CENTER = BUILD / 'phase7/center'
OBJECTS = BUILD / 'phase5/runtime/objects.git'
CACHES = {'dependencies': BUILD / 'phase7/maven51', 'plugins': BUILD / 'phase7/cache-jdk17-51'}
TAG = 'v5.1.0-Beta-2'
RECORD_SHA256 = 'a570935ba5d0746d42e7e20eed0c3db8f052b11870f55a61efc623796bd10139'


def center_projects(rows):
    pins = {':'.join(p.gav): p for p in cache.runtime_pins(ROOT)
            if p.suffix == '.jar' and p.gav[2] == '5.1.0'}
    projects = {}
    for row in rows:
        if row.packaging == 'pom':
            continue
        pin = pins.pop(row.gav, None)
        if not pin:
            raise ValueError(f'{row.gav}: 센터 기본 JAR 원장 누락')
        cache.check(CENTER, pin, None)
        projects[row.path] = pin
    if pins or not projects:
        raise ValueError('센터 원장의 기본 JAR 대조 누락')
    return projects


def compile_inputs(work):
    archive = work / 'source.tar'
    source, files = repeat_build.archive_source('line51', OBJECTS, archive)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        tree = Path(tmp) / 'source'
        repeat_build.extract(archive, tree, files)
        rows = repeat_build.projects(tree, source['root_pom_sha256'])
        for repository in CACHES.values():
            repeat_build.check_seed(repository, rows, tree)
        projects = center_projects(rows)
    java = {project: [] for project in projects}
    for name in files:
        project, sep, relative = name.partition('/src/main/java/')
        if sep and relative.endswith('.java'):
            if project not in java:
                raise ValueError(f'컴파일 대상에서 빠진 원본: {name}')
            java[project].append('/tmp/tree/' + name)
    return source, projects, java


def inputs():
    raw = RECORD.read_bytes()
    if hashlib.sha256(raw).hexdigest() != RECORD_SHA256:
        raise ValueError('Phase 8 원본 재빌드 기록 변경')
    record, = (line for line in json.loads(raw)['lines'] if line['tag'] == TAG)
    releases = ROOT / 'artifacts/releases.csv'
    digest = phase2.releases(releases)[TAG]
    commit, = (r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256')) if r['tag'] == TAG)
    if record['reference_commit'] != commit or record['root_pom_sha256'] != digest:
        raise ValueError('원본 재빌드와 릴리스 원장의 기준 불일치')
    rows = rebuild_report.reactor(SOURCE, digest, CENTER, {}, False)
    projects = center_projects(rows)
    original = {}
    for row, saved in zip(rows, record['modules'], strict=True):
        if any(getattr(row, key) != saved[key] for key in ('path', 'gav', 'packaging', 'pom_sha256')):
            raise ValueError(f'{row.path}: 원본 POM 기록 불일치')
        if row.packaging == 'pom':
            continue
        pin = projects[row.path]
        if not row.target or Path(row.target['path']).name != pin.relative.name:
            raise ValueError(f'{row.gav}: 원본 기본 JAR 누락')
        module = SOURCE / row.path
        classes = module / 'target/classes'
        if not classes.is_dir() or classes.is_symlink() or any(p.is_symlink() for p in classes.rglob('*')):
            raise ValueError(f'{row.gav}: 컴파일 출력 누락 또는 심볼릭 링크')
        pair = jar_delta.compare(CENTER / pin.relative, module / row.target['path'])
        if (pair['official']['sha256'] != pin.sha256 or
                pair['rebuilt']['sha256'] != saved['target']['sha256']):
            raise ValueError(f'{row.gav}: 센터 또는 원본 JAR 기록 불일치')
        original[row.gav] = pair
    return commit, projects, original


def source_epoch(commit):
    # 센터 ZIP 시각이나 작업 트리 mtime이 아니라 고정 커밋의 committer 시각을 쓴다.
    return int(subprocess.check_output([
        'git', '--no-replace-objects', '--no-lazy-fetch', f'--git-dir={OBJECTS}',
        'show', '-s', '--format=%ct', commit,
    ], text=True))


def package(work, projects, image, label, mask, epoch, archive_sha256):
    args = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64',
            '--user', f'{os.getuid()}:{os.getgid()}', '--network', 'none', '--read-only',
            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,nodev,nosuid,size=512m,mode=1777', '--entrypoint', '/bin/bash']
    mode = 'compile' if archive_sha256 else 'repack'
    mounts = dict(CACHES, input=work / 'source.tar' if archive_sha256 else SOURCE)
    mounts['settings.xml'] = repeat_build.SETTINGS
    mounts['package.sh'] = Path(__file__).with_name('package.sh')
    expected = {pin.relative.name for pin in projects.values()}
    if archive_sha256:
        args.extend(['--cpus=2', '--memory=2g', '--cidfile', str(work / f'{label}.cid'),
                     '--env', f'ARCHIVE_SHA256={archive_sha256}'])
        expected.add('compiler')
    for mount, path in mounts.items():
        args.extend(['--mount', f'type=bind,src={path},dst=/{mount},readonly'])
    output = work / 'jars' / label
    output.mkdir(parents=True)
    if epoch is not None:
        args.extend(['--env', f'SOURCE_DATE_EPOCH={epoch}'])
    args.extend(['--mount', f'type=bind,src={output},dst=/output', image, '/package.sh', mode, mask, *projects])
    with (work / f'{label}.log').open('xb') as log:
        subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, check=True)
    if {p.name for p in output.iterdir()} != expected:
        raise ValueError(f'{label}: 생성 JAR 목록과 원장 불일치')
    return output


def check_build(work, label, projects):
    container = (work / f'{label}.cid').read_text().strip()
    if not re.fullmatch('[a-f0-9]{64}', container):
        raise ValueError(f'{label}: 컨테이너 ID 오류')
    log = (work / f'{label}.log').read_text()
    modules = sorted(pin.gav[1] for pin in projects.values())
    for goal in ('clean:3.2.0:clean', 'compiler:3.16.0:compile', 'jar:3.4.1:jar'):
        actual = re.findall(rf'^\[INFO\] --- {re.escape(goal)} \(\S+\) @ (\S+) ---$', log, re.M)
        if sorted(actual) != modules:
            raise ValueError(f'{label}: {goal} 실행 모듈 불일치')
    return container


def check_compilation(receipt, java, jar):
    inputs = (receipt / 'inputFiles.lst').read_text().splitlines()
    if not java or sorted(java) != sorted(inputs):
        raise ValueError('Git 원본과 컴파일 입력 불일치')
    created = (receipt / 'createdFiles.lst').read_text().splitlines()
    classes = [name for name in created if name.endswith('.class')]
    if not classes or sorted(classes) != sorted(jar.files['classes']):
        raise ValueError('컴파일 생성 클래스와 기본 JAR 불일치')
    payloads = {}
    for line in (receipt / 'classes.sha256').read_text().splitlines():
        digest, name = line.split('  ./', 1)
        payloads[name] = digest
    if payloads != jar.files['classes'] | jar.files['resources']:
        raise ValueError('새 target/classes와 JAR 내용 불일치')
    return {'java': len(inputs), 'classes': len(classes), 'resources': len(jar.files['resources'])}


def check_time(copy, epoch):
    expected = datetime.fromtimestamp(epoch - epoch % 2, UTC).replace(tzinfo=None)
    for name, entry in copy.entries.items():
        if (datetime(*entry.date_time) != expected or
                jar_times.local_time(copy.local[name].local_date_time) != expected):
            raise ValueError(f'{name}: 고정 시각 불일치')


def check_copy(original, copy, epoch):
    """내용·실행 비트의 기준은 센터가 아닌 원본 재빌드다."""
    if original.entries.keys() != copy.entries.keys():
        raise ValueError('원본 재빌드와 ZIP 경로 불일치')
    for kind, files in original.files.items():
        for name, digest in files.items():
            if name != jar_compare.MANIFEST and digest != copy.files[kind][name]:
                raise ValueError(f'{name}: 원본 재빌드와 파일 내용 불일치')
    if epoch is None:
        return
    check_time(copy, epoch)
    for name, entry in copy.entries.items():
        executable = original.entries[name].external_attr >> 16 & 0o111
        mode = 0o755 if entry.is_dir() or executable else 0o644
        if entry.create_system != 3 or (entry.external_attr >> 16 & 0o7777) != mode:
            raise ValueError(f'{name}: 고정 권한 불일치')


def summary(pairs):
    result = jar_delta.summarize(pairs.values())
    result['common_entries'] = sum(p['zip']['common_entries'] for p in pairs.values())
    result['manifest_equal'] = sum(p['manifest_equal'] for p in pairs.values())
    result['sha256_equal'] = sum(p['identical'] for p in pairs.values())
    for key in ('central_order_changed', 'local_order_changed'):
        result[key] = sum(p['zip'][key] for p in pairs.values())
    result['jars_with_attr_delta'] = sum(bool(p['zip']['changed_counts']['external_attr'])
                                         for p in pairs.values())
    return result


def run(masks, compile_source):
    root = BUILD / ('phase13/34' if compile_source else 'phase12/36')
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root, prefix='jar-'))
    print(work, flush=True)
    groups = {}
    if compile_source:
        source, projects, java = compile_inputs(work)
        commit = source['commit']
        report = dict(mode='compile', source=source, settings_sha256=repeat_build.sha256(repeat_build.SETTINGS))
    else:
        commit, projects, groups['original'] = inputs()
        report = dict(mode='repack', original_record_sha256=RECORD_SHA256)
    epoch = None if masks else source_epoch(commit)
    trials = {'077': '077', '022': '022'} if masks else {'a': '022', 'b': '022'}
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image):
        raise ValueError('로컬 이미지 ID 형식 오류')
    outputs = {label: package(work, projects, image, label, mask, epoch,
                              source['archive_sha256'] if compile_source else None)
               for label, mask in trials.items()}
    left, right = trials
    if compile_source:
        ids = {label: check_build(work, label, projects) for label in trials}
        if ids[left] == ids[right]:
            raise ValueError('같은 컨테이너 재사용')
        report['containers'] = ids
        report['compilation'] = {label: {} for label in trials}
    cross = f'{left}_vs_{right}'
    groups.update({left: {}, right: {}, cross: {}})
    for project, pin in projects.items():
        gav = ':'.join(pin.gav)
        name = pin.relative.name
        if not compile_source:
            baseline = jar_compare.inventory(SOURCE / project / 'target' / name)
            if baseline.summary != groups['original'][gav]['rebuilt']:
                raise ValueError(f'{gav}: 대조 중 원본 재빌드 변경')
        for label, output in outputs.items():
            path = output / name
            copy = jar_compare.inventory(path)
            if compile_source:
                check_time(copy, epoch)
                report['compilation'][label][gav] = check_compilation(output / 'compiler' / project, java[project], copy)
            else:
                check_copy(baseline, copy, epoch)
            pair = jar_delta.compare(CENTER / pin.relative, path)
            if pair['official']['sha256'] != pin.sha256 or pair['rebuilt'] != copy.summary:
                raise ValueError(f'{gav}: 대조 중 센터 또는 사본 변경')
            groups[label][gav] = pair
        pair = jar_delta.compare(outputs[left] / name, outputs[right] / name)
        if pair['official'] != groups[left][gav]['rebuilt'] or pair['rebuilt'] != groups[right][gav]['rebuilt']:
            raise ValueError(f'{gav}: 사본 간 대조 중 JAR 변경')
        groups[cross][gav] = pair
    totals = {label: summary(pairs) for label, pairs in groups.items()}
    report.update(tag=TAG, commit=commit, source_date_epoch=epoch, umasks=trials,
                  image=image, summary=totals, modules=groups)
    with (work / 'report.json').open('x') as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(totals, indent=2))
    return 0 if masks or totals[cross]['sha256_equal'] == len(projects) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--masks', action='store_true', help='시각을 고정하지 않고 기존 077·022 대조만 실행')
    modes.add_argument('--compile', action='store_true', help='고정 Git 원본에서 독립적으로 두 번 컴파일·포장')
    args = parser.parse_args(argv)
    try:
        return run(args.masks, args.compile)
    except (OSError, ValueError, BadZipFile, tarfile.TarError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Beta-2 포장 대조 실패: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
