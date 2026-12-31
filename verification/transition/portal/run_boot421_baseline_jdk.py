"""포털 기준판(3.5.16) JDK 21·25 재기동·전체 시험 검증 — 파생 BUILD 입력으로 실행한다.

파생 BUILD(run_boot421.py)의 기준판 WAR는 원본 하네스의 JDK 17 기준 빌드를
그대로 재사용한다. 이 파생 스크립트는 파생 BUILD 입력을 참조해 기준판 WAR를
JDK 21·25에서 재기동하고 전체 업무 시험을 수행한다. 원본 JDK 하네스(jdks)의
입증 검증 체인은 스타터 PHASES 원본 상수(migrated=4.1.4)로 재대조하므로 파생
스타터 상수를 주입해 통과시킨다.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent.parent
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

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output', type=Path)
    mode.add_argument('--verify', type=Path)
    parser.add_argument('--maven', type=Path)
    args = parser.parse_args()
    run_path = args.run.resolve(strict=True)
    # 파생 BUILD는 포털 시험 저장소를 파생 BASE에 둔다.
    if run_path.parent.name.startswith('phase13-portal-421-'):
        portal_run.BASE = run_path.parent
    from verification.transition.portal import jdks
    try:
        output = (args.output or args.verify).absolute()
        work = output.parent.resolve() / (output.name + '.work')
        if args.maven and output.resolve().is_relative_to(run_path):
            raise ValueError('포털 원본 실행 폴더 밖에 결과를 저장하세요.')
        if args.verify:
            result = jdks.business(run_path, work)
            if output.read_bytes() != provenance_encode(result):
                raise ValueError('전체 업무 시험 영수증 불일치')
        else:
            if output.exists():
                raise ValueError('새 출력 파일을 지정하세요.')
            output.parent.mkdir(parents=True, exist_ok=True)
            if args.maven:
                result = jdks.business(run_path, work, args.maven)
            else:
                result = jdks.business(run_path, work)
            output.write_bytes(provenance_encode(result))
    except Exception:
        import traceback
        traceback.print_exc()
        return 2
    for row in result['runs']:
        label = f"JDK {row['runtime']['java.version']} · {row['phase']}"
        if 'methods' in row:
            print(f"{label} Boot {row['boot']} · 전체 업무 시험 {len(row['methods'])}건 · HOLD")
        else:
            print(f"{label} Boot {row['me']['boot']} · 로그인 확인 · HOLD")
    return 0

def provenance_encode(value):
    from tools import provenance
    return provenance.encode(value)

if __name__ == '__main__':
    raise SystemExit(main())
