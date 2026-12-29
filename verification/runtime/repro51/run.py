"""5.1 Beta-2 원본과 동일한 컴파일 출력을 두 마스크로 포장해 센터와 대조한다."""

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from tools import cache, jar_delta, phase2, rebuild_report

ROOT = phase2.ROOT
BUILD = ROOT / 'build'
SOURCE = BUILD / 'phase8/05/source51'
RECORD = BUILD / 'phase8/12/original.json'
CENTER = BUILD / 'phase7/center'
TAG = 'v5.1.0-Beta-2'


def inputs():
    raw = RECORD.read_bytes()
    record, = (line for line in json.loads(raw)['lines'] if line['tag'] == TAG)
    digest = phase2.releases(ROOT / 'artifacts/releases.csv')[TAG]
    rows = rebuild_report.reactor(SOURCE, digest, CENTER, {}, False)
    pins = {':'.join(p.gav): p for p in cache.runtime_pins(ROOT)
            if p.suffix == '.jar' and p.gav[2] == '5.1.0'}
    projects = {}
    original = {}
    for row, saved in zip(rows, record['modules'], strict=True):
        if any(getattr(row, key) != saved[key] for key in ('path', 'gav', 'packaging', 'pom_sha256')):
            raise ValueError(f'{row.path}: 원본 POM 기록 불일치')
        if row.packaging == 'pom':
            continue
        pin = pins.pop(row.gav)
        cache.check(CENTER, pin, None)
        if not row.target or Path(row.target['path']).name != pin.relative.name:
            raise ValueError(f'{row.gav}: 원본 기본 JAR 누락')
        pair = jar_delta.compare(CENTER / pin.relative, SOURCE / row.path / row.target['path'])
        if (pair['official']['sha256'] != pin.sha256 or
                pair['rebuilt']['sha256'] != saved['target']['sha256']):
            raise ValueError(f'{row.gav}: 센터 또는 원본 JAR 기록 불일치')
        projects[row.path] = pin
        original[row.gav] = pair
    if pins or not projects:
        raise ValueError('센터 원장의 기본 JAR 대조 누락')
    return hashlib.sha256(raw).hexdigest(), projects, original


def package(work, projects):
    image = (BUILD / 'phase9/12/line51-arm64.iid').read_text().strip()
    args = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64',
            '--user', f'{os.getuid()}:{os.getgid()}', '--network', 'none', '--read-only',
            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,nodev,nosuid,size=512m,mode=1777', '--entrypoint', '/bin/bash']
    for path, mount in ((SOURCE, 'input'), (BUILD / 'phase7/maven51', 'dependencies'),
                        (BUILD / 'phase7/cache-jdk17-51', 'plugins'),
                        (ROOT / 'verification/web-sample/settings.xml', 'settings.xml'),
                        (Path(__file__).with_name('package.sh'), 'package.sh')):
        args.extend(['--mount', f'type=bind,src={path},dst=/{mount},readonly'])
    output = work / 'jars'
    output.mkdir()
    args.extend(['--mount', f'type=bind,src={output},dst=/output', image, '/package.sh', *projects])
    with (work / 'package.log').open('xb') as log:
        subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, check=True)
    return image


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


def main():
    record, projects, original = inputs()
    root = BUILD / 'phase11/34'
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root, prefix='jar-'))
    print(work, flush=True)
    image = package(work, projects)
    groups = {'original': original}
    for mask in ('077', '022'):
        pairs = {}
        for pin in projects.values():
            gav = ':'.join(pin.gav)
            pair = jar_delta.compare(CENTER / pin.relative, work / 'jars' / mask / pin.relative.name)
            if pair['official']['sha256'] != pin.sha256:
                raise ValueError(f'{gav}: 대조 중 센터 JAR 변경')
            pairs[gav] = pair
        groups[mask] = pairs
    totals = {label: summary(pairs) for label, pairs in groups.items()}
    # 여기서만 왼쪽은 센터가 아닌 077이다. 두 사본의 순서가 대응해야 필드별 바이트를 센다.
    totals['077_vs_022'] = summary({
        name: jar_delta.compare(work / 'jars/077' / name, work / 'jars/022' / name)
        for name in (pin.relative.name for pin in projects.values())
    })
    report = dict(tag=TAG, original_record_sha256=record, image=image, summary=totals, modules=groups)
    with (work / 'report.json').open('x') as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(totals, indent=2))


if __name__ == '__main__':
    main()
