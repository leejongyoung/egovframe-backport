"""무수정 4.2.1 Logging 보정 측정 — 패키지 이동을 반영한 최소 소스 수정이 통하는지 확인한다.

무수정 4.2.1 실패의 원인은 핵심 JAR 의존성 누락이 아니라 패키지 이동이다:
`EnvironmentPostProcessor`·`ConfigDataEnvironmentPostProcessor`가
`org.springframework.boot.env`에서 `org.springframework.boot`로 옮겨갔다.
이행 사본은 이 import 경로 교체와 등록 키 수정으로 통과한다. 이 스크립트는
무수정 단계의 사본에 동일한 수정을 적용해 최소 수정만으로 통함을 확인한다.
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

# 무수정 단계만 4.2.1로
run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.2.1'}

orig_prepare = run.prepare

def prepare_with_package_move(src, name, phase, module):
    """무수정 단계의 Logging 사본에 패키지 이동을 반영한 최소 수정을 적용한다."""
    orig_prepare(src, name, phase, module)
    if phase == 'unchanged' and name == 'logging':
        java = module / 'src/main/java/org/egovframe/boot/logging/env/EgovLoggingCorrelationEnvironmentPostProcessor.java'
        factories = module / 'src/main/resources/META-INF/spring.factories'
        old = b'org.springframework.boot.env.EnvironmentPostProcessor'
        new = b'org.springframework.boot.EnvironmentPostProcessor'
        source = java.read_bytes()
        registration = factories.read_bytes()
        if source.count(b'import ' + old + b';') != 1 or source.count(old) != 1 \
                or not registration.startswith(old + b'=') or registration.count(old) != 1 \
                or new in source or new in registration:
            raise ValueError(f'{name}: 무수정 보정 적용 실패 — 소스 구조가 기대와 다릅니다')
        java.write_bytes(source.replace(old, new))
        factories.write_bytes(registration.replace(old, new))

run.prepare = prepare_with_package_move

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
    args.module = None  # 파생 실행은 전체 4종 — 무수정 단계는 compile만 수행
    args.online = True  # Boot 4.2.1 BOM의 서드파티 import 체인을 위해 온라인
    if os.environ.get('JAVA_HOME', '').find('temurin-17') < 0:
        os.environ['JAVA_HOME'] = str(Path.home() / '.local/share/mise/installs/java/temurin-17.0.21.1+2')

    data = run.run(args)
    for row in data['runs']:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in data['runs']))

if __name__ == '__main__':
    raise SystemExit(main())
