"""무수정 4.2.1 등록 키 검증 — 소스만 수정하고 등록 키를 원본으로 두면 후처리기가 등록되지 않는다.

무수정 4.2.1의 컴파일은 패키지 이동(import 경로 교체)만으로도 통과한다.
그러나 `META-INF/spring.factories`의 등록 키가 구 경로
(`org.springframework.boot.env.EnvironmentPostProcessor`)를 참조하면
실행 시 후처리기가 등록되지 않는다. 이 스크립트는 소스만 수정한
무수정 사본으로 기동 시험을 실행해 등록 키 수정이 필요함을 확인한다.
"""

import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'verification'))

from tools import upgrade_compatibility as upgrade

run = importlib.import_module('verification.transition.starters.run')

EXTENDED_SHA = {
    ('spring-boot-dependencies', '4.2.1'): '51074f504e637e0d27d455581f6c92b17f6cd72f8539e8a1b79c0ff7baad6b2a',
    ('spring-boot-autoconfigure', '4.2.1'): '7d4ee86a4419b322bf9a54fc68543f02302c5c7a247c8b2cbd7778e084e5ffcb',
    ('spring-boot-jdbc', '4.2.1'): '0976b7dbe40b8173caa6700a79b7bb6d9886a5a4ef166179c50b590d0fd7dfc3',
    ('spring-framework-bom', '7.1.1'): '51b693ab58a2bf90775c9829c8842edf7ac34dc76b465ae5fb16e133ab8cf42e',
    ('spring-core', '7.1.1'): 'a3509bf54dddca757288445a9866f60eead836685884344bc3be8419a3764b62',
    ('spring-security-bom', '7.2.1'): '8b1e76f7ed817014078cf0e84b735c223cbb78ceb7366a37b5408695988f7181',
    ('spring-security-core', '7.2.1'): '720f15562b95ca381cb338a2101ac0a068f4dce5af9b0e32d1e7345ab2b0557a',
    ('spring-security-web', '7.2.1'): 'fc5e327a70b0dbe7226342f4796b29865191b5fdc8322129a34f55ab82d173ee',
    ('spring-security-access', '7.2.1'): '968e7503001a391e3e90455900008e87036b18c3d9c12c61c04f99a1f3a7c2d0',
    ('spring-integration-bom', '7.2.1'): 'dc7a9c1420759a2822cdc9db0c900e9fbb64571e84fb1c9546e5a92e649d5223',
    ('spring-integration-core', '7.2.1'): 'd68565d3f9780bfcbba1b8c270176692a80067d2c2bdeacc5f9aca2b6d855a94',
}
upgrade.SHA256.update(EXTENDED_SHA)
upgrade.TARGETS = ('4.1.3', '4.1.4', '4.2.1')

run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.2.1'}

orig_prepare = run.prepare

def prepare_source_only(src, name, phase, module):
    """무수정 단계의 Logging 사본에 소스만 수정한다 — 등록 키는 원본으로 둔다."""
    orig_prepare(src, name, phase, module)
    if phase == 'unchanged' and name == 'logging':
        java = module / 'src/main/java/org/egovframe/boot/logging/env/EgovLoggingCorrelationEnvironmentPostProcessor.java'
        old = b'org.springframework.boot.env.EnvironmentPostProcessor'
        new = b'org.springframework.boot.EnvironmentPostProcessor'
        source = java.read_bytes()
        if source.count(b'import ' + old + b';') != 1 or source.count(old) != 1 or new in source:
            raise ValueError(f'{name}: 소스 수정 실패')
        java.write_bytes(source.replace(old, new))
        # 등록 키(spring.factories)는 수정하지 않는다 — 원본 구 경로를 유지

run.prepare = prepare_source_only

orig_reader = upgrade.reader
def reader_with_extra(repositories, online):
    extra = Path(__file__).resolve().parents[3] / 'build/phase12/starters/boot421-repo'
    return orig_reader(list(repositories) + [extra], online)
upgrade.reader = reader_with_extra

def main():
    import argparse
    import os
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    args.module = ['logging']
    args.online = True
    if os.environ.get('JAVA_HOME', '').find('temurin-17') < 0:
        os.environ['JAVA_HOME'] = str(Path.home() / '.local/share/mise/installs/java/temurin-17.0.21.1+2')

    data = run.run(args)
    for row in data['runs']:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in data['runs']))

if __name__ == '__main__':
    raise SystemExit(main())
