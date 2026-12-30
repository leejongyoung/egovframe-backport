"""무수정 4.2.1 스타터 동시 기동 검증 — 스타터 4종이 한 컨텍스트에 기동함을 증명한다.

coexist 모듈(템플릿)은 스타터 4종(trial-access·crypto·logging·security)에 의존한다.
각 체인(기준 3.5.16·무수정 4.2.1 최소 수정·이행 4.2.1)에서:
1. 스타터 4종을 `install`로 체인 리포에 설치한다(부모 POM과 함께).
2. 같은 체인 리포에서 coexist 모듈을 실행한다 — 스타터 4종이 한 컨텍스트에 기동한다.
"""

import importlib
import json
import os
import re
import shutil
import subprocess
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

run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.2.1', 'migrated': '4.2.1'}

STARTERS = ('access', 'crypto', 'logging', 'security')

orig_prepare = run.prepare

def prepare_minimal_fix(src, name, phase, module):
    """무수정 단계에 이행과 동일한 최소 수정을 적용한다(최소 수정 검증 스크립트와 동일)."""
    orig_prepare(src, name, phase, module)
    if phase == 'unchanged' and name == 'access':
        source = module / 'src/main/java/org/egovframe/boot/access/EgovAccessConfiguration.java'
        data = source.read_bytes()
        old = b'import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;'
        new = b'import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;'
        if data.count(old) != 1 or new in data:
            raise ValueError(f'{name}: 최소 수정 적용 실패')
        source.write_bytes(data.replace(old, new))
    elif phase == 'unchanged' and name == 'security':
        from verification.transition.starters.security.migrate import migrate as security_migrate
        security_migrate(module)
    elif phase == 'unchanged' and name == 'logging':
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
    # 원본 하네스 prepare가 이미 이행 단계에서 migrate.py를 호출한다 — 중복 호출 불필요.

run.prepare = prepare_minimal_fix

JACKSON_TEST_DEP = (
    '    <dependency>\n'
    '      <groupId>tools.jackson.core</groupId>\n'
    '      <artifactId>jackson-databind</artifactId>\n'
    '      <scope>test</scope>\n'
    '    </dependency>\n'
)

def strip_tools_jackson(pom):
    """기준(3.5.16) BOM에는 tools.jackson 버전이 없다 — 시험 의존성을 제거한다.

    이 의존성은 Security 스타터 POM(4종 중 하나)에만 있으므로 나머지 POM은
    그대로 통과한다. Security POM에서만 의존성이 제거된다.
    """
    if JACKSON_TEST_DEP in pom:
        if pom.count(JACKSON_TEST_DEP) != 1:
            raise ValueError('기준 POM에서 시험용 tools.jackson 의존성이 중복됨')
        return pom.replace(JACKSON_TEST_DEP, '')
    return pom

orig_result = run.result

def result_for_coexist(module, phase, repo, read):
    """coexist 전용 — 스타터 JAR 검사가 아니라 surefire XML 집계를 사용한다."""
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
    if code:
        if 'COMPILATION ERROR' not in text and 'Tests run:' in text:
            pass  # 시험 실패 — 아래에서 판정
    else:
        counts = run.check_reports(module, boot)
        totals = [m.groups() for line in text.splitlines() if (m := reactor51.TOTAL.fullmatch(line))]
        if totals != [tuple(str(counts[key]) for key in reactor51.FIELDS)]:
            raise ValueError(f'{module.name}: Maven과 XML 합계 불일치')
    passed = not code and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
    return {'module': module.name, 'phase': phase, 'boot': boot, 'exit': code, 'counts': counts,
            'passed': passed}

run.result = result_for_coexist

orig_reader = upgrade.reader
def reader_with_extra(repositories, online):
    extra = Path(__file__).resolve().parents[3] / 'build/phase12/starters/boot421-repo'
    return orig_reader(list(repositories) + [extra], online)
upgrade.reader = reader_with_extra

def run_coexist(args):
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    settings = mvn.parents[1] / 'conf/settings.xml'
    run.BASE.mkdir(parents=True, exist_ok=True)
    work = Path(run.mkdtemp(dir=run.BASE, prefix='run-'))
    print(work, flush=True)
    for phase, boot in run.PHASES.items():
        (work / phase).mkdir()
        (work / phase / 'pom.xml').write_bytes(run.parent_pom(boot))
    results = []
    with run.session(run.BASE, 'public', Path(os.environ['JAVA_HOME']).resolve(strict=True)) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        command = [mvn, '-B', '-ntp', '-V', '-s', settings, '-gs', settings, '-Dstyle.color=never',
                   f'-Dmaven.repo.local={repo}', '-DincludeScope=test', '-Dmdep.outputFile=target/classpath.txt']
        if not args.online:
            command.append('-o')
        # 원본 소스를 한 번만 복사한다 — 체인별로 다시 복사하면 이미 존재한다.
        original_sources = {}
        for name in STARTERS:
            source = args.source / 'Boot' / f'org.egovframe.boot.starter.{name}' / 'src'
            run.check_source(source, name)
            original = work / 'source' / name
            shutil.copytree(source, original)
            original_sources[name] = original
        for phase, boot in run.PHASES.items():
            # 스타터 4종을 체인별로 설치한다 — coexist가 이 JAR에 의존한다.
            for name in STARTERS:
                original = original_sources[name]
                module = work / phase / name
                run.prepare(original, name, phase, module)
                # 기준(3.5.16) BOM에는 tools.jackson이 없다 — 이 단계는 coexist JAR 설치만
                # 목적하므로 스타터 시험을 통째로 빼낸다(시험 소스 삭제 + 컴파일 스킵).
                goals = ['install', run.CLASSPATH]  # coexist가 JAR에 의존하므로 설치
                if phase == 'baseline':
                    module_pom = module / 'pom.xml'
                    module_pom.write_bytes(strip_tools_jackson(module_pom.read_text(encoding='utf-8')).encode())
                    shutil.rmtree(module / 'src' / 'test', ignore_errors=True)
                    goals.insert(0, '-Dmaven.test.skip=true')
                with (module / 'maven.log').open('xb') as log:
                    code = subprocess.run([*command, 'clean', *goals], cwd=module,
                                          env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
                (module / 'exit.txt').write_text(f'{code}\n', encoding='ascii')
                print(f'{phase}/{name} Boot {boot}: Maven {code}', flush=True)
                if code:
                    raise SystemExit(f'{phase}/{name}: 스타터 설치 실패(Maven {code})')
            # 부모 POM(transition)을 체인 리포에 설치한다 — 스타터·coexist의 부모 POM.
            parent = run.parent_pom(boot)
            parent_dir = repo / 'org/egovframe/backport/transition/1'
            parent_dir.mkdir(parents=True, exist_ok=True)
            (parent_dir / 'transition-1.pom').write_bytes(parent)
            # 스타터 JAR를 체인 리포에 설치한다 — coexist의 의존성 해석에 필요하다.
            for name in STARTERS:
                jar = work / phase / name / 'target' / f'trial-{name}-1.jar'
                if not jar.is_file():
                    raise SystemExit(f'{phase}/{name}: 설치 JAR 없음')
                dst = repo / 'org/egovframe/backport' / f'trial-{name}' / '1'
                dst.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(jar, dst / f'trial-{name}-1.jar')
                shutil.copyfile(work / phase / name / 'pom.xml', dst / f'trial-{name}-1.pom')
            # coexist 모듈을 같은 체인에서 실행한다.
            coexist = work / phase / 'coexist'
            shutil.copytree(HERE / 'coexist' / 'src', coexist / 'src')
            shutil.copyfile(HERE / 'coexist' / 'pom.xml', coexist / 'pom.xml')
            with (coexist / 'maven.log').open('xb') as log:
                code = subprocess.run([*command, 'clean', 'test'], cwd=coexist,
                                      env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
            (coexist / 'exit.txt').write_text(f'{code}\n', encoding='ascii')
            print(f'{phase}/coexist Boot {boot}: Maven {code}', flush=True)
            row = run.result(coexist, phase, repo, upgrade.reader([repo], False))
            row['module'] = 'coexist'
            results.append(row)
    data = {'revision': run.REVISION, 'runs': results}
    (work / 'results.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    for row in results:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in results))

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    args.online = True
    if os.environ.get('JAVA_HOME', '').find('temurin-17') < 0:
        os.environ['JAVA_HOME'] = str(Path.home() / '.local/share/mise/installs/java/temurin-17.0.21.1+2')

    return run_coexist(args)

if __name__ == '__main__':
    raise SystemExit(main())
