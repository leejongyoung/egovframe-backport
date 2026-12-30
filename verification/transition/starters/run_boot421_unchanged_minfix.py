"""무수정 4.2.1 최소 수정 검증 — Access·Security도 소스 수정만 통하는지 확인한다.

무수정 단계에 이행 사본과 동일한 최소 수정만 적용한다:
- Access: JDBC 자동설정 참조 이동(import 경로 교체)
- Security: 인가 API 변경(check 제거 등) — 이행 사본의 수정과 동일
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

# 이행 사본의 최소 수정을 무수정 단계에 그대로 적용한다
orig_prepare = run.prepare

def prepare_minimal_fix(src, name, phase, module):
    """무수정 단계에 이행과 동일한 최소 수정을 적용한다."""
    orig_prepare(src, name, phase, module)
    if phase == 'unchanged' and name == 'access':
        # Access: JDBC 자동설정 참조 이동
        source = module / 'src/main/java/org/egovframe/boot/access/EgovAccessConfiguration.java'
        data = source.read_bytes()
        old = b'import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;'
        new = b'import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;'
        if data.count(old) != 1 or new in data:
            raise ValueError(f'{name}: 최소 수정 적용 실패')
        source.write_bytes(data.replace(old, new))
    elif phase == 'unchanged' and name == 'security':
        # Security: 인가 API 변경 — 이행 사본(migrate)과 동일한 수정
        from verification.transition.starters.security.migrate import migrate as security_migrate
        security_migrate(module)
    elif phase == 'unchanged' and name == 'logging':
        # Logging: 후처리기의 import 경로 교체와 등록 키 수정을 함께 적용한다 —
        # 둘 중 하나만 고치면 기동 증빙대로 패턴 주입이 유실된다.
        java = module / 'src/main/java/org/egovframe/boot/logging/env/EgovLoggingCorrelationEnvironmentPostProcessor.java'
        factories = module / 'src/main/resources/META-INF/spring.factories'
        old = b'org.springframework.boot.env.EnvironmentPostProcessor'
        new = b'org.springframework.boot.EnvironmentPostProcessor'
        source = java.read_bytes()
        registration = factories.read_bytes()
        if source.count(b'import ' + old + b';') != 1 or source.count(old) != 1 or new in source:
            raise ValueError(f'{name}: 소스 수정 실패')
        java.write_bytes(source.replace(old, new))
        if not registration.startswith(old + b'=') or registration.count(old) != 1 or new in registration:
            raise ValueError(f'{name}: 등록 키 수정 실패')
        factories.write_bytes(registration.replace(old, new))
    # Crypto: 최소 수정 없음 — 무수정으로 통과해야 한다

run.prepare = prepare_minimal_fix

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
    args.module = None  # 4종 전체 — 무수정 최소 수정 판정
    args.online = True
    if os.environ.get('JAVA_HOME', '').find('temurin-17') < 0:
        os.environ['JAVA_HOME'] = str(Path.home() / '.local/share/mise/installs/java/temurin-17.0.21.1+2')

    data = run.run(args)
    for row in data['runs']:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in data['runs']))

if __name__ == '__main__':
    raise SystemExit(main())
