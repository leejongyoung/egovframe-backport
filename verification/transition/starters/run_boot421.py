"""Boot 4.2.1 스타터 시험 — 하네스 상수를 런타임에 확장해 실행한다.

원본 하네스는 Boot 4.1.4 체인만 고정 SHA로 검증한다. 이 파생 스크립트는
4.2.1 체인 좌표를 추가 SHA-256 등록하고 PHASES에 4.2.1 단계를 넣어
동일한 3단계(기준·무수정·이행) 시험을 실행한다. 저장소의 시험 규칙과
출처 검증 로직은 그대로 재사용한다.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent  # 저장소 루트 (verification/transition/starters의 3단계 위)
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "verification"))

from tools import upgrade_compatibility as upgrade
from verification.transition import starters  # 패키지 초기화 확인

# 하네스 모듈을 직접 로드 (verification.transition.starters는 패키지)
import importlib
run = importlib.import_module("verification.transition.starters.run")

# 4.2.1 체인 좌표 — 공개 Maven Central 원문 SHA-256 (2026-12-31 조회)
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

# 기존 딕셔너리에 병합 (원본은 건드리지 않음)
upgrade.SHA256.update(EXTENDED_SHA)
upgrade.TARGETS = ('4.1.3', '4.1.4', '4.2.1')
run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.1.4', 'migrated': '4.2.1'}

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify', type=Path, help='기존 실행 디렉터리 대조')
    mode.add_argument('--maven', type=Path)
    parser.add_argument('--source', type=Path)
    args = parser.parse_args()
    if args.verify:
        data = run.verify(args.verify)
        for row in data['runs']:
            print(json.dumps(row))
        return int(not all(row['passed'] for row in data['runs']))
    if not args.maven or not args.source:
        parser.error('--maven과 --source가 필요합니다')

    import os
    if os.environ.get('JAVA_HOME', '').find('temurin-17') < 0:
        os.environ['JAVA_HOME'] = str(Path.home() / '.local/share/mise/installs/java/temurin-17.0.21.1+2')
    args.module = None  # 파생 실행은 전체 4종
    args.online = True  # Boot 4.2.1 BOM의 서드파티 import 체인을 내려받기 위해 온라인

    # 하네스 리더를 감싼다: 캐시 미스 좌표는 파생 저장소에서 검색한다
    original_run = run.run
    def patched_run(args):
        return original_run(args)
    # 리더 감싸기: run.run 내부의 collect가 upgrade.reader를 호출하므로
    # upgrade.reader 자체를 패치한다 — repositories 리스트에 파생 캐시를 추가
    orig_reader = upgrade.reader
    def reader_with_extra(repositories, online):
        extra = Path(__file__).resolve().parents[3] / 'build/phase12/starters/boot421-repo'
        return orig_reader(list(repositories) + [extra], online)
    upgrade.reader = reader_with_extra

    # 하네스는 전용 Maven 세션 저장소를 만든다. 세션 생성 전에 4.2.1 좌표를
    # 세션 저장소 경로(public/repository)로 하드링크한다 — 오프라인 실행 허용.
    extra = Path(__file__).resolve().parents[3] / 'build/phase12/starters/boot421-repo'
    session_repo = run.BASE / 'public/repository'
    session_repo.mkdir(parents=True, exist_ok=True)
    for src in extra.rglob('*'):
        if src.is_file():
            dst = session_repo / src.relative_to(extra)
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                os.link(src, dst)

    data = run.run(args)
    for row in data['runs']:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in data['runs']))

if __name__ == '__main__':
    raise SystemExit(main())
