"""포털 4.2.1 쓰기중지·복귀 검증 — 파생 스타터 하네스 상수를 주입해 실행한다.

원본 쓰기중지 하네스(freeze)의 입력 검증 체인(binding → parity.compare →
portal.verify → starters.verify)은 스타터 PHASES 원본 상수(migrated=4.1.4)로
재대조한다. 파생 스타터 시험이 생성한 4.2.1 POM은 이 체인을 통과하지 못한다.
이 파생 스크립트는 스타터 파생 상수를 모듈 스코프에 주입한 뒤 동일 하네스를
실행해 4.2.1 이행판의 쓰기중지·복귀 검증을 수행한다.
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

# 쓰기중지 하네스 임포트: 위 확장 상수를 주입한 portal 모듈을 그대로 참조한다
from verification.transition.portal.persistent import freeze
from verification.transition.portal.persistent import flow as persistent_flow
from verification.transition.portal.persistent import war as persistent_war
from verification.transition.portal import rollback

# 파생 기동 도구: 4.2.1 매핑을 추가한 WarServer421을 기동 도구로 사용한다
# javac는 public 클래스 파일명을 요하므로 WarServer421/WarServer.java 구조로 둔다.
persistent_war.SOURCE = persistent_war.SOURCE.parent / 'WarServer421' / 'WarServer.java'

# flow.BOOTS는 모듈 스코프에서 portal.PHASES를 복사한다 — 파생 PHASES로 재바인딩한다.
persistent_flow.BOOTS = {stage: portal_run.PHASES[phase] for stage, phase in rollback.STAGES}

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--exercise', action='store_true')
    action.add_argument('--verify', type=Path)
    parser.add_argument('--jdk', type=int, choices=freeze.JDKS)
    parser.add_argument('--engine', choices=tuple(freeze.ENGINES))
    parser.add_argument('--cut', choices=freeze.CUTS)
    args = parser.parse_args()
    if args.verify and (args.jdk or args.engine or args.cut):
        parser.error('--verify는 보관한 모든 조합을 재검사합니다.')
    run_path = args.run.resolve(strict=True)
    # 파생 BUILD(run_boot421.py)는 포털 시험 저장소를 파생 BASE에 두었다.
    # 파생 실행 폴더(run-…)의 상위 디렉터리가 그 파생 BASE이므로 BASE를 거기 맞춘다.
    if run_path.parent.name.startswith('phase13-portal-421-'):
        portal_run.BASE = run_path.parent
    try:
        if args.verify:
            result = freeze.verify(args.verify, run_path)
        else:
            result = freeze.exercise(run_path, (args.jdk,) if args.jdk else freeze.JDKS,
                                     (args.engine,) if args.engine else tuple(freeze.ENGINES),
                                     (args.cut,) if args.cut else freeze.CUTS)
    except Exception:
        import traceback
        traceback.print_exc()
        return 2
    for row in result['trials']:
        print(f"JDK {row['jdk']} · {row['engine']} · {row['cut']} · 복구 {row['recovery_ns'] / 1e9:.3f}초 · "
              f"중지 {row['window_ns'] / 1e9:.3f}초 · 손실 {row['lost']} · 중복 {row['duplicates']}")
    print(f"복귀 {len(result['trials'])}/{len(freeze.MATRIX)} · 배포 보류")
    return int(not result['complete'])

if __name__ == '__main__':
    raise SystemExit(main())
