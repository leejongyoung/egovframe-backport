"""백업 직후 또는 조회 전용 전환 뒤에 쓰기를 재개하고, 같은 WAR·DB 복원 근거를 재검사한다."""

import argparse
from http.client import HTTPException
from itertools import product
from pathlib import Path
import re
import secrets
from subprocess import SubprocessError
from time import monotonic_ns

from tools import phase2, provenance
from tools.repeat_build import sha256
from . import backup, engine, flow, matrix, outage, pause, resume, war
from .matrix import JDKS
from .run import ENGINES, digest, read

BASE = phase2.ROOT / 'build/phase15/freeze'
CUTS = ('backup', 'switch')
MATRIX = tuple(product(JDKS, ENGINES, CUTS))


def stages(cut):
    return ('before', 'switch', 'resume') if cut == 'switch' else ('before', 'resume')


def trial(work, key, jdk, launches, hashes):
    major, name, cut = key
    adapter = ENGINES[name]
    folder = work / f'{major}-{name}-{cut}'
    folder.mkdir()
    print(f'JDK {major} · {name} · {cut}', flush=True)
    demo = secrets.token_hex(24)
    with engine.isolated(adapter) as (container, port, password, image):
        version = adapter.version(container, password)
        url = adapter.jdbc(port, 'portal')
        with war.deploy(launches['baseline'], folder / 'before', jdk, url, password, demo) as http:
            before = flow.exercise(http, demo, 'before', {})
        marks = {'stopped': monotonic_ns()}
        baseline = backup.fingerprint(adapter, container, password, 'portal')
        data = backup.capture(adapter, container, password)
        marks['captured'] = monotonic_ns()
        switched = None
        if cut == 'switch':
            reader = secrets.token_hex(24)
            with adapter.reader(container, password, reader):
                # 쓰기중지 기동도 쓰기 계정으로 기동한다. 대기 기록은 INSERT가 필요하기 때문이다.
                with war.deploy(launches['migrated'], folder / 'switch', jdk, url, password, demo,
                                paused=True) as http:
                    switched = pause.exercise(http, demo, before)
        marks['restoring'] = monotonic_ns()
        proof = backup.restore_frozen(adapter, container, password, data, baseline)
        restored = adapter.jdbc(port, 'restored')
        with war.deploy(launches['baseline'], folder / 'resume', jdk, restored, password, demo) as http:
            marks['ready'] = monotonic_ns()
            resumed = resume.exercise(http, demo, before)
            marks['verified'] = monotonic_ns()
        after = backup.fingerprint(adapter, container, password, 'restored')
        original = backup.fingerprint(adapter, container, password, 'portal')
    logs = {stage: sha256(folder / stage / 'server.log') for stage in stages(cut)}
    observation = {'jdk': major, 'engine': name, 'cut': cut, 'version': version, 'image': image,
                   'war_sha256': hashes, 'marks': marks, 'logs': logs, 'before': before, 'switch': switched,
                   'resume': resumed, 'baseline': baseline, 'backup': proof, 'original': original, 'after': after}
    (folder / 'observation.json').write_bytes(provenance.encode(observation))


def check(folder, key, hashes):
    major, name, cut = key
    source = folder / 'observation.json'
    obs = read(source)
    if ((obs['jdk'], obs['engine'], obs['cut']) != key or obs['war_sha256'] != hashes
            or not isinstance(obs['version'], str) or not obs['version'].strip()
            or not re.fullmatch(r'sha256:[0-9a-f]{64}', obs['image']) or set(obs['logs']) != set(stages(cut))):
        raise ValueError(f'{folder.name}: 복귀 조건·WAR·DB 불일치')
    for stage in stages(cut):
        log = folder / stage / 'server.log'
        if log.parent.is_symlink() or log.is_symlink() or sha256(log) != obs['logs'][stage]:
            raise ValueError(f'{folder.name}: {stage} 실행 로그 불일치')
        paused = stage == 'switch'
        war.check_log(log, major, 'migrated' if paused else 'baseline', paused)
    baseline = obs['baseline']
    backup.check_frozen(obs['backup'], baseline)
    if not digest(obs['after']) or obs['after'] == baseline or obs['original'] != baseline:
        raise ValueError(f'{folder.name}: 백업·원본·복원·재개 지문 불일치')
    before, resumed = obs['before'], obs['resume']
    flow.check_stage('before', before, {})
    if cut == 'switch':
        pause.check(obs['switch'], before)
    elif obs['switch'] is not None or (folder / 'switch').exists():
        raise ValueError('백업 직후 복귀에 이행판 실행이 포함됐습니다.')
    resume.check(resumed, before)
    metrics = outage.measure(obs['marks'], before, resumed)
    return {'jdk': major, 'engine': name, 'cut': cut, 'sha256': sha256(source),
            **{k: metrics[k] for k in ('recovery_ns', 'window_ns', 'lost', 'duplicates')}}


def collect(path, root, hashes):
    rows = []
    for key in MATRIX:
        folder = path / '{}-{}-{}'.format(*key)
        if folder.is_symlink():
            raise ValueError('다른 복귀 실행과 연결된 경로입니다.')
        if folder.exists():
            rows.append(check(folder, key, hashes))
    if not rows:
        raise ValueError('쓰기를 중지한 복귀 시험 기록이 없습니다.')
    return {'run': root.name, 'war_sha256': hashes, 'trials': rows, 'complete': len(rows) == len(MATRIX),
            'release': 'HOLD'}


def verify(path, run):
    return matrix.verify(path, run, collect)


def exercise(root, majors, names, cuts):
    return matrix.exercise(root, majors, names, base=BASE, trial=trial, collect=collect,
                           variants=tuple((cut,) for cut in cuts))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--exercise', action='store_true')
    action.add_argument('--verify', type=Path)
    parser.add_argument('--jdk', type=int, choices=JDKS)
    parser.add_argument('--engine', choices=ENGINES)
    parser.add_argument('--cut', choices=CUTS)
    args = parser.parse_args(argv)
    if args.verify and (args.jdk or args.engine or args.cut):
        parser.error('--verify는 보관한 모든 조합을 재검사합니다.')
    try:
        if args.verify:
            result = verify(args.verify, args.run)
        else:
            result = exercise(args.run, (args.jdk,) if args.jdk else JDKS, (args.engine,) if args.engine else ENGINES,
                              (args.cut,) if args.cut else CUTS)
    except (OSError, ValueError, KeyError, HTTPException, SubprocessError) as exc:
        parser.error(str(exc))
    for row in result['trials']:
        print(f"JDK {row['jdk']} · {row['engine']} · {row['cut']} · 복구 {row['recovery_ns'] / 1e9:.3f}초 · "
              f"중지 {row['window_ns'] / 1e9:.3f}초 · 손실 {row['lost']} · 중복 {row['duplicates']}")
    print(f"복귀 {len(result['trials'])}/{len(MATRIX)} · 배포 보류")
    return int(not result['complete'])


if __name__ == '__main__':
    raise SystemExit(main())
