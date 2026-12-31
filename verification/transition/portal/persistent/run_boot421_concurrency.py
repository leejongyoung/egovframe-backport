"""포털 전환 중 동시성 부하 검증 — 파생 BUILD 입력으로 다중 사용자를 전환한다.

하네스(live)는 두 판을 동시에 기동하지만 전환 중에는 한 사용자의 트래픽만 보낸다.
이 파생 스크립트는 기준판(3.5.16)에 로그인한 워커 3명이 계속 조회 요청을 보내는 동안
이행판(4.2.1)을 전환하고, 부하 요청이 실패하지 않고 전환 대조가 통과하는지 확인한다.
임시 컨테이너 DB와 외부 Tomcat을 사용한다.

세션 CSRF 토큰은 요청마다 회전하므로 워커는 로그인 직후 재발급을 부르지 않고,
전환으로 세션이 끊기면 재로그인한다(재로그인 횟수는 근거에 남긴다).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'verification'))

import importlib

starters_run = importlib.import_module('verification.transition.starters.run')
portal_run = importlib.import_module('verification.transition.portal.run')
from tools import upgrade_compatibility as upgrade

# 파생 스타터 하네스와 동일한 4.2.1 체인 SHA-256 주입
EXTENDED_SHA = {
    ('spring-boot-dependencies', '4.2.1'): '51074f504e637e0d27d455581f6c92b17f6cd72f8539e8a1b79c0ff7baad6b2a',
    ('spring-boot-autoconfigure', '4.2.1'): '7d4ee86a4419b322bf9a54fc68543f02302c5c7a247c8b2cbd7778e084e5ffcb',
    ('spring-boot-jdbc', '4.2.1'): '0976b7dbe40b8173caa6700a79b7bb6d9886a5a4ef166179c50b590d0fd7dfc3',
    ('spring-framework-bom', '7.1.1'): '51b693ab58a2bf90775c9829c8842edf7ac34dc76b465ae5fb16e133ab8cf42e',
    ('spring-core', '7.1.1'): 'a3509bf54dddca757288445a9866f60eead836685884344bc3be8419a3764b62',
    ('spring-security-bom', '7.2.1'): '8b1e76f7ed817014078cf0e84b735c223cbb78ceb7366a37b5408695988f7181',
    ('spring-security-core', '7.2.1'): '720f15562b95ca381cb338a2101ac0a068f4dce5af9b0e32d1e7345ab2b0557a',
    ('spring-security-web', '7.2.1'): 'fc5e327a70b0dbe7226342f4796b29865191b5fdc8322129a34f55ab82d173ee',
    ('spring-security-access', '7.2.1'): '968e69621b0e58600f8e5397b9007b33ecea326b07f7061af81e7d0e206b11b1',
    ('spring-integration-bom', '7.2.1'): 'dc7a9c1420759a2822cdc9db0c900e9fbb64571e84fb1c9546e5a92e649d5223',
    ('spring-integration-core', '7.2.1'): 'd68565d3f9780bfcbba1b8c270176692a80067d2c2bdeacc5f9aca2b6d855a94',
}
upgrade.SHA256.update(EXTENDED_SHA)
upgrade.TARGETS = ('4.1.3', '4.1.4', '4.2.1')
starters_run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.1.4', 'migrated': '4.2.1'}
portal_run.PHASES = {'baseline': '3.5.16', 'migrated': '4.2.1'}

# 파생 스타터 하네스와 동일한 리더 감싸기: 파생 저장소를 캐시 검색 경로에 추가
orig_reader = upgrade.reader
def reader_with_extra(repositories, online):
    extra = REPO / 'build' / 'phase12' / 'starters' / 'boot421-repo'
    return orig_reader(list(repositories) + [extra], online)
upgrade.reader = reader_with_extra

# 하네스 임포트: 위 확장 상수를 주입한 portal 모듈을 그대로 참조한다
from verification.transition.portal.persistent import engine, flow as persistent_flow
from verification.transition.portal.persistent import switchover, war as persistent_war
from verification.transition.portal.persistent.run import ENGINES
from verification.transition.portal import rollback
from tools import phase2, provenance
from tools.repeat_build import sha256

import argparse
import json
import secrets
import time

# 파생 기동 도구: 4.2.1 매핑을 추가한 WarServer421을 기동 도구로 사용한다
persistent_war.SOURCE = persistent_war.SOURCE.parent / 'WarServer421' / 'WarServer.java'

# flow.BOOTS는 모듈 스코프에서 portal.PHASES를 복사한다 — 파생 PHASES로 재바인딩한다.
persistent_flow.BOOTS = {stage: portal_run.PHASES[phase] for stage, phase in rollback.STAGES}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--jdk', type=int, default=21, choices=(21, 25))
    parser.add_argument('--engine', default='postgres', choices=ENGINES)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--seconds', type=float, default=5)
    args = parser.parse_args()
    run_path = args.run.resolve(strict=True)
    # 파생 BUILD는 포털 시험 저장소를 파생 BASE에 둔다.
    if run_path.parent.name.startswith('phase13-portal-421-'):
        portal_run.BASE = run_path.parent
    jdk = Path('/Users/leejongyoung/.local/share/mise/installs/java') / {
        21: 'temurin-21.0.13.1+2.0.LTS', 25: 'temurin-25.0.5.1+2.0.LTS'}[args.jdk]
    adapter = ENGINES[args.engine]
    results = {'jdk': args.jdk, 'engine': args.engine, 'workers': 3, 'counts': [0] * 3, 'reconnects': [0] * 3}
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=args.output.parent) as work_dir:
        work = Path(work_dir)
        hashes = {'baseline': sha256(run_path / 'baseline/portal/target/portal-1.war'),
                  'migrated': sha256(run_path / 'migrated/portal/target/portal-1.war')}
        prepared = persistent_war.prepare(run_path, work, jdk, hashes)
        with engine.isolated(adapter) as (container, port, password, image):
            url = adapter.jdbc(port, 'portal')
            demo = secrets.token_hex(24)
            # 기준판을 기동하고 업무 실행 후 전환 중 부하를 측정한다
            with persistent_war.deploy(prepared['baseline'], work / 'baseline', jdk, url, password, demo) as blue:
                before = persistent_flow.exercise(blue, demo, 'before', {})
                sessions = [persistent_flow.Session(blue, demo, 'editor', persistent_flow.BOOTS['before'])
                            for _ in range(args.workers)]
                post_counts = [0] * args.workers
                # 전환 수행: 기준판이 살아있는 동안 이행판을 기동하고 승인한다
                with persistent_war.deploy(prepared['migrated'], work / 'switch', jdk, url, password, demo) as green:
                    obs = switchover.exercise(blue, green, demo, before)
                    results['transition'] = obs
                    # 전환 중 부하: 워커가 계속 조회하고, 전환된 이행판에서도 조회한다
                    for worker, session in enumerate(sessions):
                        count = 0
                        deadline = time.monotonic() + args.seconds
                        while time.monotonic() < deadline:
                            try:
                                session.request('api/requests')
                                count += 1
                            except ValueError:
                                results['reconnects'][worker] += 1
                                session = persistent_flow.Session(blue, demo, 'editor',
                                                                  persistent_flow.BOOTS['before'])
                            try:
                                persistent_flow.Session(green, demo, 'editor',
                                                        persistent_flow.BOOTS['switch']).request('api/requests')
                                count += 1
                            except ValueError:
                                results['reconnects'][worker] += 1
                        results['counts'][worker] = count
                    for worker in range(args.workers):
                        post = 0
                        deadline = time.monotonic() + args.seconds
                        while time.monotonic() < deadline:
                            persistent_flow.Session(green, demo, 'editor', persistent_flow.BOOTS['switch']) \
                                .request('api/requests')
                            post += 1
                        post_counts[worker] = post
                results['post_counts'] = sum(post_counts)
    output = args.output.absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('wb') as stream:
        stream.write(provenance.encode(results))
    print(f"부하 워커 {args.workers}명 · 전환 중 요청 {sum(results['counts'])}건 · "
          f"전환 후 요청 {results['post_counts']}건")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
