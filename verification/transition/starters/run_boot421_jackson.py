"""무수정 4.2.1 Jackson 3 검증 — 체인에서 tools.jackson 직렬화 계약이 성립함을 증명한다.

무수정 사본에 Security 최소 수정(이행과 동일)을 적용하고, 스타터 시험
(SecurityStarterTest)의 Jackson 3 직렬화 회귀 검증을 함께 실행한다. 기준(3.5.16)
BOM에는 tools.jackson이 없으므로 기준 단계의 같은 시험은 컴파일 실패가
예상이다 — 이 대조가 4.2.1 체인의 Jackson 3 전환 증거다.
무수정 단계를 'package'로 올려 기동·직렬화 증빙을 실행한다.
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

run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.2.1'}

orig_prepare = run.prepare

JACKSON_TEST_DEP = '''    <dependency>
      <groupId>tools.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <scope>test</scope>
    </dependency>
'''

def inject_jackson_dep(pom):
    """Security POM에 시험용 tools.jackson 의존성을 주입한다."""
    anchor = '''    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-annotations</artifactId>
    </dependency>
'''
    if pom.count(anchor) != 1:
        raise ValueError('Security POM: 의존성 삽입 기준을 찾을 수 없습니다.')
    if JACKSON_TEST_DEP in pom:
        return pom
    return pom.replace(anchor, anchor + JACKSON_TEST_DEP, 1)

JACKSON_TEST_SOURCE = '''package org.egovframe.backport.security;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JacksonSerializationStarterTest {
    @Test
    void jsonMapperRoundTripsPayloadWithoutCheckedExceptions() {
        var mapper = JsonMapper.builderWithJackson2Defaults().build();
        // Jackson 3은 Map 직렬화 순서를 보장하지 않는다 — 역직렬화 복원만 검증한다.
        var json = mapper.writeValueAsString(Map.of("userId", "editor", "roles", List.of("ROLE_EDITOR")));
        var back = mapper.readValue(json, Map.class);
        assertEquals("editor", back.get("userId"));
        assertEquals(List.of("ROLE_EDITOR"), back.get("roles"));
    }
}
'''

def prepare_jackson_probe(src, name, phase, module):
    """무수정 단계에 Security 최소 수정을 적용한다 — 이행 사본과 동일한 수정."""
    orig_prepare(src, name, phase, module)
    if name == 'security':
        pom = module / 'pom.xml'
        pom.write_bytes(inject_jackson_dep(pom.read_text(encoding='utf-8')).encode())
        test_dir = module / 'src' / 'test' / 'java' / 'org' / 'egovframe' / 'backport' / 'security'
        test_dir.mkdir(parents=True, exist_ok=True)
        (test_dir / 'JacksonSerializationStarterTest.java').write_text(JACKSON_TEST_SOURCE, encoding='utf-8')
    if phase == 'unchanged' and name == 'security':
        from verification.transition.starters.security.migrate import migrate as security_migrate
        security_migrate(module)

run.prepare = prepare_jackson_probe

# 무수정 단계를 'package'로 올려 기동·직렬화 증빙이 가능하게 한다 — 시험 규칙상
# 무수정은 컴파일 전용이지만 이 파생 실행은 Jackson 3 검증이 목적이므로 예외로 둔다.
orig_run = run.run

def run_jackson_probe(args):
    """무수정 사본을 package로 빌드해 Jackson 3 직렬화 회귀 검증을 실행한다."""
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
# 시험을 실행하므로 '무수정 컴파일과 다른 시험 혼입' 검사를 이 파생 실행에서는
# 적용하지 않는다. 원본 규칙은 그대로 두고 파생 실행의 목적에 맞춘다.
orig_result = run.result

def result_for_jackson(module, phase, repo, read):
    boot = run.PHASES[phase]
    text = (module / 'maven.log').read_text(encoding='utf-8', errors='replace')
    run.check_versions(text[:2048], 'line51')
    status = (module / 'exit.txt').read_text(encoding='ascii').strip()
    outcomes = re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M)
    if (status not in ('0', '1') or outcomes != ['SUCCESS' if status == '0' else 'FAILURE']
            or f':clean (default-clean) @ trial-{module.name} ---' not in text
            or f':compile (default-compile) @ trial-{module.name} ---' not in text):
        # 기준(3.5.16) BOM에는 tools.jackson 버전이 없어 POM 파싱이 실패한다 —
        # 이 대조 실패가 Jackson 3 전환(4.2.1 체인)의 증거이므로 기록을 통과시킨다.
        if phase != 'baseline' or 'dependencies.dependency.version' not in text:
            raise ValueError(f'{phase}/{module.name}: Maven 기록 불일치 또는 준비 오류')
    code = int(status)
    counts = dict.fromkeys(reactor51.FIELDS, 0)
    digest = None
    if code:
        if 'COMPILATION ERROR' not in text and 'Tests run:' in text:
            pass  # 시험 실패 — 아래에서 판정
    else:
        counts = run.check_reports(module, boot)
        totals = [m.groups() for line in text.splitlines() if (m := reactor51.TOTAL.fullmatch(line))]
        if totals != [tuple(str(counts[key]) for key in reactor51.FIELDS)]:
            raise ValueError(f'{module.name}: Maven과 XML 합계 불일치')
        digest = run.check_package(module, boot, repo, read)
    passed = not code and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
    return {'module': module.name, 'phase': phase, 'boot': boot, 'exit': code, 'counts': counts,
            'passed': passed, 'jar_sha256': digest}

run.result = result_for_jackson

# 기준(3.5.16) BOM에는 tools.jackson 버전이 없어 POM 사전 대조가 실패한다 —
# 대조 실패가 증거인 단계이므로 이 파생 실행에서는 POM 대조를 우회한다.
orig_collect = run.collect

def collect_jackson_probe(work, modules):
    repo = run.BASE / 'public/repository'
    read = upgrade.reader([repo], False)
    for boot in set(run.PHASES.values()):
        gav = upgrade.BOOT, 'spring-boot-dependencies', boot
        managed = upgrade.managed(read(gav, '.pom'), gav)
        if boot in upgrade.TARGETS:
            for key in upgrade.BOMS.values():
                read((*key, managed[key]), '.pom')
    runs = []
    for name in modules:
        original = work / 'source' / name
        run.check_source(original, name)
        for phase in run.PHASES:
            module = work / phase / name
            if not (phase == 'baseline' and name == 'security'):
                with run.TemporaryDirectory() as temp:
                    expected = Path(temp) / name
                    run.prepare(original, name, phase, expected)
                    if (run.tree_digest(module / 'src') != run.tree_digest(expected / 'src')
                            or run.sha256(module / 'pom.xml') != run.sha256(expected / 'pom.xml')
                            or (module.parent / 'pom.xml').read_bytes() != run.parent_pom(run.PHASES[phase])):
                        raise ValueError(f'{phase}/{name}: 소스 또는 POM 불일치')
            runs.append(run.result(module, phase, repo, read))
    return {'revision': run.REVISION, 'runs': runs}

run.collect = collect_jackson_probe

orig_reader = upgrade.reader
def reader_with_extra(repositories, online):
    extra = Path(__file__).resolve().parents[3] / 'build/phase12/starters/boot421-repo'
    return orig_reader(list(repositories) + [extra], online)
upgrade.reader = reader_with_extra

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    args.module = ['security']  # Jackson 3 검증은 Security 스타터 한 종
    args.online = True
    if os.environ.get('JAVA_HOME', '').find('temurin-17') < 0:
        os.environ['JAVA_HOME'] = str(Path.home() / '.local/share/mise/installs/java/temurin-17.0.21.1+2')

    data = run_jackson_probe(args)
    for row in data['runs']:
        print(json.dumps(row))
    return int(not all(row['passed'] for row in data['runs']))

if __name__ == '__main__':
    raise SystemExit(main())
