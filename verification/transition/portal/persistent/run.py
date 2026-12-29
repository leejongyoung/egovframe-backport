"""시험 DB에 신청을 남긴 뒤 실제 WAR를 전환하고 별도 DB에 백업을 복원한다."""

import argparse
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import mkdtemp

from tools import phase2, provenance
from tools.repeat_build import sha256
from .. import parity, rollback, run as portal
from . import backup, engine, flow, postgres, war
from .mysql import mariadb, mysql

ENGINES = {'postgres': postgres, 'mysql': mysql, 'mariadb': mariadb}
BASE = phase2.ROOT / 'build/phase14/persistent'


def read(path):
    if path.is_symlink():
        raise ValueError('다른 실행의 근거를 연결할 수 없습니다.')
    return json.loads(path.read_bytes(), object_pairs_hook=provenance.unique_object)


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None


def binding(root):
    evidence = parity.compare(root)
    return {row['phase']: row['war_sha256'] for row in evidence['runs']}


def exercise(name, work, launches, jdk):
    adapter = ENGINES[name]
    demo = secrets.token_hex(24)
    state, stages = {}, []
    with engine.isolated(adapter) as (container, port, password, image):
        version = adapter.version(container, password)
        for stage, phase in rollback.STAGES:
            print(f'{name} {version} · {stage} · Boot {portal.PHASES[phase]}', flush=True)
            database = 'restored' if stage == 'restore' else 'portal'
            if stage == 'restore':
                recovered = backup.recover(adapter, container, password, dump)
                if recovered['restored_sha256'] != baseline:
                    raise ValueError(f'{name}: 기준판 백업과 복귀 DB 내용 불일치')
            step = work / stage
            with war.deploy(launches[phase], step, jdk, adapter.jdbc(port, database), password, demo) as http_port:
                state = flow.exercise(http_port, demo, stage, state)
            fingerprint = backup.fingerprint(adapter, container, password, database)
            if stage == 'before':
                baseline = fingerprint
                dump = backup.capture(adapter, container, password)
            stages.append({'stage': stage, 'boot': portal.PHASES[phase], 'database': database,
                           'war_sha256': launches[phase][1], 'after': fingerprint, 'flow': state,
                           'log_sha256': sha256(step / 'server.log')})
    return {'engine': name, 'version': version, 'image': image, 'stages': stages, 'backup': recovered}


def check(observation, name, hashes, folder):
    proof = observation['backup']
    if (observation['engine'] != name or not isinstance(observation['version'], str)
            or not observation['version'].strip() or not re.fullmatch(r'sha256:[0-9a-f]{64}', observation['image'])
            or not digest(proof['dump_sha256']) or type(proof['dump_bytes']) is not int or proof['dump_bytes'] <= 0):
        raise ValueError(f'{name}: DB 서버 또는 백업 근거 오류')
    steps = observation['stages']
    for (stage, phase), row in zip(rollback.STAGES, steps, strict=True):
        database = 'restored' if stage == 'restore' else 'portal'
        log = folder / stage / 'server.log'
        if (row['stage'] != stage or row['boot'] != portal.PHASES[phase] or row['database'] != database
                or row['war_sha256'] != hashes[phase] or not digest(row['after']) or log.is_symlink()
                or sha256(log) != row['log_sha256'] or not re.search(rb'^PORTAL_READY=\d+\r?$', log.read_bytes(), re.M)):
            raise ValueError(f'{name}: {stage} 기동·입력·업무 결과 불일치')
    flow.check([row['flow'] for row in steps])
    before, switched, restored = (row['after'] for row in steps)
    if proof['restored_sha256'] != before or proof['switched_sha256'] != switched or before in (switched, restored):
        raise ValueError(f'{name}: 전환·복원·재작성 지문 불일치')
    return {'engine': name, 'version': observation['version'], 'stages': [row['stage'] for row in steps],
            'passed': True, 'restored': True}


def collect(path, root, hashes):
    engines, records = [], {}
    for name in ENGINES:
        folder = path / name
        if not folder.exists():
            continue
        if folder.is_symlink():
            raise ValueError('DB 실행 경로 오류')
        observation = folder / 'observation.json'
        engines.append(check(read(observation), name, hashes, folder))
        records[name] = sha256(observation)
    if not engines:
        raise ValueError('DB별 복귀 기록 누락')
    return {'run': root.name, 'war_sha256': hashes, 'engines': engines, 'complete': len(engines) == len(ENGINES),
            'records': records, 'release': 'HOLD'}


def verify(path, run):
    try:
        root = run.resolve(strict=True)
        result = collect(path, root, binding(root))
        if provenance.encode(read(path / 'receipt.json')) != provenance.encode(result):
            raise ValueError('DB 실행 영수증과 재집계 불일치')
        return result
    except (OSError, KeyError, TypeError, IndexError) as exc:
        raise ValueError(f'DB 실행 증거를 확인할 수 없습니다: {exc}') from exc


def run_all(root, names):
    root = root.resolve(strict=True)
    hashes = binding(root)
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    BASE.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix='run-', dir=BASE))
    print(work, flush=True)
    launches = war.prepare(root, work, jdk, hashes)
    for name in names:
        folder = work / name
        folder.mkdir()
        observation = exercise(name, folder, launches, jdk)
        (folder / 'observation.json').write_bytes(provenance.encode(observation))
    result = collect(work, root, hashes)
    (work / 'receipt.json').write_bytes(provenance.encode(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--engine', choices=(*ENGINES, 'all'))
    action.add_argument('--verify', type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            result = verify(args.verify, args.run)
        else:
            result = run_all(args.run, ENGINES if args.engine == 'all' else (args.engine,))
    except (ValueError, OSError, KeyError, HTTPException, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(f"기준 → 이행 → 백업 복귀 {len(result['engines'])}/{len(ENGINES)} · 배포 보류")
    return 0 if result['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
