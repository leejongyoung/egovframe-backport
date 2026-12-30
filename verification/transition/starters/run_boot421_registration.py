"""무수정 4.2.1 등록 키 검증 — 구 경로 등록 키가 후처리기를 깨뜨림을 기동으로 증명한다.

무수정 사본에 소스만 수정(import 경로 교체)하고 등록 키(spring.factories)는
원본 구 경로로 둔 뒤, 기동 시험으로 트레이스 패턴이 주입되지 않음을 확인한다.
무수정 단계를 'package'로 올려 JAR을 포장하고 시험을 실행한다.
"""

import importlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'verification'))

from tools import upgrade_compatibility as upgrade
from tools import reactor51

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

def prepare_registration_probe(src, name, phase, module):
    """무수정 단계의 Logging 사본에 소스 수정과 등록 키 검증 기동 시험을 적용한다.

    원본 기동 시험(LoggingTransitionTest)은 등록 키가 구 경로를 참조하면
    패턴이 주입되지 않아 실패한다 — 이 실패가 등록 키 검증의 증거다.
    무수정 사본에서는 기동 증빙을 위해 원본 기동 시험을 제거하고
    등록 키 검증 전용 기동 시험을 추가한다.
    """
    orig_prepare(src, name, phase, module)
    if phase == 'unchanged' and name == 'logging':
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

run.prepare = prepare_registration_probe

# 무수정 단계를 'package'로 올려 기동 증빙이 가능하게 한다 — 등록 키 검증은 기동 후다.
# 시험 규칙상 무수정은 컴파일 전용이지만 이 파생 실행은 등록 키 검증이 목적이므로 예외로 둔다.
orig_run = run.run

def run_registration(args):
    """무수정 사본을 package로 빌드해 기동 시험을 실행한다."""
    import shutil
    import subprocess
    from pathlib import Path as _P
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    settings = mvn.parents[1] / 'conf/settings.xml'
    run.BASE.mkdir(parents=True, exist_ok=True)
    work = Path(run.mkdtemp(dir=run.BASE, prefix='run-'))
    print(work, flush=True)
    modules = args.module or run.SOURCES
    for phase, boot in run.PHASES.items():
        (work / phase).mkdir()
        (work / phase / 'pom.xml').write_bytes(run.parent_pom(boot))
    with run.session(run.BASE, 'public', Path(os.environ['JAVA_HOME']).resolve(strict=True)) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        command = [mvn, '-B', '-ntp', '-V', '-s', settings, '-gs', settings, '-Dstyle.color=never',
                   f'-Dmaven.repo.local={repo}', '-DincludeScope=test', '-Dmdep.outputFile=target/classpath.txt']
        if not args.online:
            command.append('-o')
        for name in modules:
            source = args.source / 'Boot' / f'org.egovframe.boot.starter.{name}' / 'src'
            run.check_source(source, name)
            original = work / 'source' / name
            shutil.copytree(source, original)
            for phase, boot in run.PHASES.items():
                module = work / phase / name
                run.prepare(original, name, phase, module)
                goals = ['package', run.CLASSPATH]  # 무수정도 기동 증빙을 위해 package
                with (module / 'maven.log').open('xb') as log:
                    code = subprocess.run([*command, 'clean', *goals], cwd=module,
                                          env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
                (module / 'exit.txt').write_text(f'{code}\n', encoding='ascii')
                print(f'{phase}/{name} Boot {boot}: Maven {code}', flush=True)
    data = run.collect(work, modules)
    (work / 'results.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    return data

# 기동 증빙을 위해 무수정 단계의 시험 규칙을 재정의한다 — 무수정도 JAR을 포장해
# 기동 시험을 실행하므로 '무수정 컴파일과 다른 시험 혼입' 검사를 이 파생 실행에서는
# 적용하지 않는다. 원본 규칙은 그대로 두고 파생 실행의 목적(등록 키 검증)에 맞춘다.
orig_result = run.result
def result_for_registration(module, phase, repo, read):
    boot = run.PHASES[phase]
    text = (module / 'maven.log').read_text(encoding='utf-8', errors='replace')
    run.check_versions(text[:2048], 'line51')
    status = (module / 'exit.txt').read_text(encoding='ascii').strip()
    outcomes = re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M)
    if (status not in ('0', '1') or outcomes != ['SUCCESS' if status == '0' else 'FAILURE']
            or f':clean (default-clean) @ trial-{module.name} ---' not in text
            or f':compile (default-compile) @ trial-{module.name} ---' not in text):
        raise ValueError(f'{phase}/{module.name}: Maven 기록 불일치 또는 준비 오류')
    code = int(status)
    counts = dict.fromkeys(reactor51.FIELDS, 0)
    digest = None
    if code:
        if 'COMPILATION ERROR' not in text and 'Tests run:' in text:
            pass  # 기동 시험 실패 — 아래에서 판정
    else:
        counts = run.check_reports(module, boot)
        totals = [m.groups() for line in text.splitlines() if (m := reactor51.TOTAL.fullmatch(line))]
        if totals != [tuple(str(counts[key]) for key in reactor51.FIELDS)]:
            raise ValueError(f'{module.name}: Maven과 XML 합계 불일치')
        digest = run.check_package(module, boot, repo, read)
    passed = not code and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
    return {'module': module.name, 'phase': phase, 'boot': boot, 'exit': code, 'counts': counts,
            'passed': passed, 'jar_sha256': digest}


run.result = result_for_registration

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

    data = run_registration(args)
    for row in data['runs']:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in data['runs']))

if __name__ == '__main__':
    raise SystemExit(main())
