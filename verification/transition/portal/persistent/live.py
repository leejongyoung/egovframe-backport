"""한 DB에서 두 포털을 겹쳐 기동하고 이행판 승인 직후 JVM을 중단해 기준판에서 대조한다."""

import argparse
from http.client import HTTPException
from itertools import product
from pathlib import Path
import re
import secrets
import signal
from subprocess import SubprocessError
from time import monotonic_ns

from tools import phase2, provenance
from tools.repeat_build import sha256
from . import (backup, concurrent_requests, continuity, drain, engine, failover, flow, instances,
               ledger, matrix, reconnect, relogin, resources, restore_guard, schema_pair, switchover, war, warm)
from .flow import require
from .run import ENGINES, digest, read

BASE = phase2.ROOT / 'build/phase16/live'
MATRIX = tuple(product(matrix.JDKS, ENGINES))
SERVERS = {'blue': ('baseline', False), 'reader': ('migrated', True), 'green': ('migrated', False)}
READS = {'instances': instances, 'relogin': relogin, 'drain': drain}


def reopen(blue, demo, recovered):
    editor = flow.Session(blue, demo, 'editor', flow.BOOTS['before'])
    # 자동 재전송이 아니라 장애 복귀를 확인한 뒤 처음 보내는 새 신청이다.
    item = editor.request('api/apply', 201, form={'title': flow.TITLE, 'requestKey': 'after-recovery-01'})
    number = flow.applied(item, recovered['rows'][0]['id'])
    return {'item': item, 'rows': editor.request('api/requests'),
            'audit': editor.request(f'api/requests/{number}/audit')}


def check_reopened(result, recovered):
    flow.applied(result['item'], recovered['rows'][0]['id'])
    require(result['rows'] == [result['item'], *recovered['rows']], '복귀 후 신청 누락 또는 기존 승인 변경')
    flow.audit_matches(result['audit'], ('APPLY',))


def exercise_pair(obs, blue, green, demo, active, standby, fingerprint):
    before = obs['before']
    for name, probe in READS.items():
        obs[name] = probe.exercise(blue, green, demo, before)
    obs['resources'] = resources.exercise(blue, green, demo, active.pid, standby.pid)
    obs['readback'] = fingerprint()
    require(obs['readback'] == obs['baseline'], '전환 전 조회 과정에서 원본 DB가 바뀌었습니다.')
    obs['parallel'] = concurrent_requests.exercise(blue, green, demo, before)
    # 전환 대조는 승인 직후 커밋을 기록한다. 이 시점부터는 쓰기를 요청하지 않는다.
    approver = flow.Session(green, demo, 'approver', flow.BOOTS['switch'])
    obs['approved'] = approver.request('api/approve', form={'id': before['id']})
    obs['committed'] = ledger.capture(approver, before['id'])
    obs['checkpoint'] = fingerprint()
    started = monotonic_ns()
    obs['exit'] = standby.crash()
    obs['fallback'] = failover.exercise(blue, green, demo, before)
    obs['elapsed_ns'] = monotonic_ns() - started
    restored = flow.Session(blue, demo, 'approver', flow.BOOTS['before'])
    obs['recovered'] = ledger.capture(restored, before['id'])
    obs['resumed'] = fingerprint()
    check_commit(obs)
    obs['new'] = reopen(blue, demo, obs['recovered'])


def trial(work, key, jdk, launches, hashes):
    major, name = key
    adapter = ENGINES[name]
    folder = work / f'{major}-{name}'
    folder.mkdir()
    print(f'JDK {major} · {name} · 기준판과 이행판 동시 기동', flush=True)
    demo = secrets.token_hex(24)
    active, standby = war.Control(), war.Control()
    with engine.isolated(adapter) as (container, port, password, image):
        db = (adapter, container, password)
        url = adapter.jdbc(port, 'portal')
        obs = {'jdk': major, 'engine': name, 'version': adapter.version(container, password),
               'image': image, 'war_sha256': hashes}

        def fingerprint():
            return backup.fingerprint(*db, 'portal')

        with war.deploy(launches['baseline'], folder / 'blue', jdk, url, password, demo, control=active) as blue:
            before = obs['before'] = flow.exercise(blue, demo, 'before', {})
            obs['baseline'] = fingerprint()
            obs['schema'] = schema_pair.snapshot(*db)
            obs['restore'] = restore_guard.exercise(*db, obs['baseline'], backup.capture(*db))
            obs['reconnect'] = reconnect.exercise(*db, blue, demo, before)
            reader = secrets.token_hex(24)
            with adapter.reader(container, password, reader):
                # 쓰기중지 기동도 쓰기 계정으로 기동한다. 대기 기록은 INSERT가 필요하기 때문이다.
                with war.deploy(launches['migrated'], folder / 'reader', jdk, url, password, demo,
                                paused=True) as http:
                    obs['warm'] = warm.exercise(blue, http, demo, before)
            with war.deploy(launches['migrated'], folder / 'green', jdk, url, password, demo, control=standby) as green:
                exercise_pair(obs, blue, green, demo, active, standby, fingerprint)
            obs['schema_after'] = schema_pair.snapshot(*db)
    obs['logs'] = {name: sha256(folder / name / 'server.log') for name in SERVERS}
    (folder / 'observation.json').write_bytes(provenance.encode(obs))


def check_commit(obs):
    before = obs['before']
    require(obs['approved'] == flow.item(before['id'], flow.TITLE, 'APPROVED'), '이행판 승인 응답 불일치')
    require(obs['exit'] == -signal.SIGKILL, '이행판 강제 중단 기록 불일치')
    require(digest(obs['checkpoint']) and obs['checkpoint'] != obs['baseline']
            and obs['checkpoint'] == obs['resumed'], '장애 전후 업무·이력·발급 번호 지문 불일치')
    committed = obs['committed']
    counts = continuity.compare(committed, obs['recovered'], before)
    require(committed['rows'][0]['id'] == before['id'], '원신청과 승인 원장 불일치')
    return counts


def check(folder, key, hashes):
    major, name = key
    source = folder / 'observation.json'
    obs = read(source)
    require((obs['jdk'], obs['engine']) == key and obs['war_sha256'] == hashes
            and isinstance(obs['version'], str) and obs['version'].strip()
            and re.fullmatch('sha256:[0-9a-f]{64}', obs['image']) and obs['logs'].keys() == SERVERS.keys(),
            f'{folder.name}: DB·JDK·WAR 불일치')
    ports = {}
    for stage, (phase, paused) in SERVERS.items():
        log = folder / stage / 'server.log'
        require(not log.parent.is_symlink() and not log.is_symlink() and sha256(log) == obs['logs'][stage],
                f'{stage} 기동 로그 불일치')
        ports[stage] = war.check_log(log, major, phase, paused)
    require(ports['blue'] not in (ports['reader'], ports['green']), '동시에 기동한 포털의 포트가 같습니다.')
    before = obs['before']
    flow.check_stage('before', before, {})
    require(digest(obs['baseline']) and obs['readback'] == obs['baseline'], '전환 전 업무 지문 불일치')
    restore_guard.check(obs['restore'], obs['baseline'])
    reconnect.check(obs['reconnect'], before)
    warm.check(obs['warm'], before)
    for stage, probe in READS.items():
        probe.check(obs[stage], before)
    resources.check(obs['resources'])
    concurrent_requests.check(obs['parallel'], before)
    schema_pair.compare(obs['schema'], obs['schema_after'])
    failover.check(obs['fallback'], before)
    require(type(obs['elapsed_ns']) is int and obs['elapsed_ns'] > 0, '장애 감지 시간 기록 오류')
    counts = check_commit(obs)
    check_reopened(obs['new'], obs['recovered'])
    return {'jdk': major, 'engine': name, 'sha256': sha256(source), 'recovery_ns': obs['elapsed_ns'],
            'read_ns': obs['warm']['read_ns'], 'resources': resources.summary(obs['resources']),
            **{field: counts[field] for field in ('lost', 'duplicates', 'changed')}}


def collect(path, root, hashes):
    rows = []
    for key in MATRIX:
        folder = path / '{}-{}'.format(*key)
        require(not folder.is_symlink(), '다른 전환 실행을 연결할 수 없습니다.')
        if folder.exists():
            rows.append(check(folder, key, hashes))
    require(rows, '공유 DB 전환·장애 복귀 근거가 없습니다.')
    return {'run': root.name, 'war_sha256': hashes, 'trials': rows, 'complete': len(rows) == len(MATRIX),
            'release': 'HOLD'}


def verify(path, run):
    return matrix.verify(path, run, collect)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--exercise', action='store_true')
    action.add_argument('--verify', type=Path)
    parser.add_argument('--jdk', type=int, choices=matrix.JDKS)
    parser.add_argument('--engine', choices=ENGINES)
    args = parser.parse_args(argv)
    if args.verify and (args.jdk or args.engine):
        parser.error('--verify는 보관한 모든 조합을 재검사합니다.')
    try:
        if args.verify:
            result = verify(args.verify, args.run)
        else:
            result = matrix.exercise(args.run, (args.jdk,) if args.jdk else matrix.JDKS,
                                     (args.engine,) if args.engine else ENGINES, base=BASE, trial=trial, collect=collect)
    except (OSError, ValueError, KeyError, HTTPException, SubprocessError) as exc:
        parser.error(str(exc))
    for row in result['trials']:
        print(f"JDK {row['jdk']} · {row['engine']} · 이행판 중단 → 기준판 조회 {row['recovery_ns'] / 1e6:.3f}ms · "
              f"손실 {row['lost']} · 중복 {row['duplicates']} · 변경 {row['changed']}")
    print(f"공유 DB 복귀 {len(result['trials'])}/{len(MATRIX)} · 배포 보류")
    return int(not result['complete'])


if __name__ == '__main__':
    raise SystemExit(main())
