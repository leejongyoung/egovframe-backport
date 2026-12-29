"""Beta-2 네 스타터의 기준 실행, 무수정 컴파일, 임시 이행 후 실행을 분리한다."""

import argparse
from collections import Counter
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import mkdtemp, TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from tools import phase2, provenance, reactor51, upgrade_compatibility as upgrade
from tools.repeat_build import sha256
from verification.maven.run import check_versions, session

HERE = Path(__file__).resolve().parent
BASE = phase2.ROOT / 'build/phase12/starters'
REVISION = '617153f5854ed707b93a3783f2b95743035460b1'
# git archive <REVISION> Boot 의 모듈별 src 아래 모든 일반 파일. 상대 경로 순으로 고정한다.
SOURCES = {
    'access': 'd210de91f7d85ad579c51ece3b4a99a3e7a4c894430bd1f9363982b814d2d20f',
    'security': '7bc1e09339c36f9c3489d9e0139ffa4b8f196a2bbb17fc6261f0c251632b586a',
    'logging': '7babfbce11a323b02225e2be9dee7476005466a80bae604c59b1c9eda39413a3',
    'crypto': '360ff9189935d2874185326c87743708f6c83627a116184319f7e1ef783d2744',
}
PHASES = {'baseline': '3.5.16', 'unchanged': '4.1.4', 'migrated': '4.1.4'}
CLASSPATH = 'org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath'


def tree_digest(root):
    files = {}
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('스타터 입력에 심볼릭 링크가 있습니다.')
        if path.is_file():
            files[path.relative_to(root).as_posix()] = sha256(path)
    manifest = ''.join(f'{digest}  {path}\n' for path, digest in sorted(files.items()))
    return hashlib.sha256(manifest.encode()).hexdigest()


def check_source(src, name):
    if tree_digest(src) != SOURCES[name]:
        raise ValueError(f'{name}: Beta-2 고정 src와 다릅니다.')


def parent_pom(boot):
    pom = (HERE.parent / 'pom.xml').read_bytes()
    default = b'<boot.version>4.1.4</boot.version>'
    if pom.count(default) != 1:
        raise ValueError('전환 부모 POM의 기본 Boot 버전이 변경되었습니다.')
    return pom.replace(default, f'<boot.version>{boot}</boot.version>'.encode())


def prepare(src, name, phase, module):
    shutil.copytree(src, module / 'src')
    template = HERE / name
    shutil.copyfile(template / 'pom.xml', module / 'pom.xml')
    tests = template / 'src/test'
    if tests.is_dir():
        for file in tests.rglob('*'):
            if file.is_file():
                dest = module / 'src/test' / file.relative_to(tests)
                if dest.exists():
                    raise ValueError(f'{name}: 원본 시험을 덮어쓸 수 없습니다.')
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, dest)
    if phase == 'migrated' and (template / 'migrate.py').exists():
        import_module(f'{__package__}.{name}.migrate').migrate(module)


def inventory(src):
    # 여기서 쓰는 Jupiter 단일 메서드 시험만 허용한다. 파라미터 시험은 별도 명세가 필요하다.
    expected = set()
    for file in src.rglob('*Test.java'):
        text = file.read_text(encoding='utf-8')
        methods = re.findall(r'^\s*@Test\s+(?:public\s+)?void\s+(\w+)\s*\(\s*\)', text, re.M)
        if not methods or len(methods) != len(re.findall(r'^\s*@Test\b', text, re.M)):
            raise ValueError(f'{file.name}: 지원하지 않는 시험 선언')
        classname = '.'.join(file.relative_to(src).with_suffix('').parts)
        expected.update((classname, method) for method in methods)
    if not expected:
        raise ValueError('스타터 시험 목록이 비었습니다.')
    return expected


def check_reports(module, boot):
    expected = inventory(module / 'src/test/java')
    counts = Counter(dict.fromkeys(reactor51.FIELDS, 0))
    seen = set()
    for xml in (module / 'target/surefire-reports').glob('TEST-*.xml'):
        counts.update(reactor51.suite_counts(xml, []))
        suite = ET.parse(xml)
        version = suite.find("properties/property[@name='boot.version']")
        if version is None or version.get('value') != boot:
            raise ValueError(f'{module.name}: Boot 시험 버전 불일치')
        for case in suite.iterfind('testcase'):
            item = case.get('classname'), case.get('name').removesuffix('()')
            if item not in expected or item in seen:
                raise ValueError(f'{module.name}: 알 수 없거나 중복된 시험')
            seen.add(item)
    if seen != expected:
        raise ValueError(f'{module.name}: 시험 누락 {len(expected - seen)}건')
    return dict(counts)


def check_package(module, boot, repo, read):
    target = module / 'target'
    jar = target / f'trial-{module.name}-1.jar'
    with ZipFile(jar) as archive:
        root = f'org/egovframe/boot/{module.name}'
        config = f'{root}/Egov{module.name.capitalize()}Configuration.class'
        imports = 'META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports'
        pom = f'META-INF/maven/org.egovframe.backport/trial-{module.name}/pom.xml'
        if (config not in archive.namelist() or archive.read(pom) != (module / 'pom.xml').read_bytes()
                or archive.read(imports) != (module / 'src/main/resources' / imports).read_bytes()):
            raise ValueError(f'{module.name}: 시험 JAR 설정·POM 불일치')
    paths = (target / 'classpath.txt').read_text(encoding='utf-8').strip().split(os.pathsep)
    jars = [Path(path).resolve(strict=True) for path in paths]
    if len(set(jars)) != len(jars) or any(not j.is_relative_to(repo) or j.suffix != '.jar' for j in jars):
        raise ValueError(f'{module.name}: 시험 클래스 경로 중복 또는 전용 캐시 밖의 파일')
    autoconfig = 'spring-boot-autoconfigure'
    matches = [p for p in jars if p.name.startswith(autoconfig + '-') and 'processor' not in p.name]
    if len(matches) != 1 or matches[0].read_bytes() != read((upgrade.BOOT, autoconfig, boot), '.jar'):
        raise ValueError(f'{module.name}: Boot 자동설정 버전 불일치')
    return sha256(jar)


def result(module, phase, repo, read):
    boot = PHASES[phase]
    name = module.name
    text = (module / 'maven.log').read_text(encoding='utf-8', errors='replace')
    check_versions(text[:2048], 'line51')
    status = (module / 'exit.txt').read_text(encoding='ascii').strip()
    outcomes = re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M)
    if (status not in ('0', '1') or outcomes != ['SUCCESS' if status == '0' else 'FAILURE']
            or f':clean (default-clean) @ trial-{name} ---' not in text
            or f':compile (default-compile) @ trial-{name} ---' not in text):
        raise ValueError(f'{phase}/{name}: Maven 기록 불일치 또는 준비 오류')
    code = int(status)
    counts = dict.fromkeys(reactor51.FIELDS, 0)
    digest = None
    if phase == 'unchanged':
        if (bool(code) != ('COMPILATION ERROR' in text) or 'Tests run:' in text
                or (module / 'target/surefire-reports').exists()
                or (not code and ':testCompile (default-testCompile)' not in text)):
            raise ValueError(f'{name}: 무수정 컴파일과 다른 시험 혼입')
    elif not code or 'Tests run:' in text:
        counts = check_reports(module, boot)
        totals = [m.groups() for line in text.splitlines() if (m := reactor51.TOTAL.fullmatch(line))]
        if totals != [tuple(str(counts[key]) for key in reactor51.FIELDS)]:
            raise ValueError(f'{name}: Maven과 XML 합계 불일치')
        if not code:
            digest = check_package(module, boot, repo, read)
    elif 'COMPILATION ERROR' not in text:
        raise ValueError(f'{phase}/{name}: 시험 이외의 빌드 오류')
    passed = not code and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
    return {'module': name, 'phase': phase, 'boot': boot, 'exit': code, 'counts': counts,
            'passed': passed, 'jar_sha256': digest}


def collect(work, modules):
    repo = BASE / 'public/repository'
    read = upgrade.reader([repo], False)
    for boot in set(PHASES.values()):
        gav = upgrade.BOOT, 'spring-boot-dependencies', boot
        managed = upgrade.managed(read(gav, '.pom'), gav)
        if boot in upgrade.TARGETS:
            for key in upgrade.BOMS.values():
                read((*key, managed[key]), '.pom')
    runs = []
    for name in modules:
        original = work / 'source' / name
        check_source(original, name)
        for phase in PHASES:
            module = work / phase / name
            with TemporaryDirectory() as temp:
                expected = Path(temp) / name
                prepare(original, name, phase, expected)
                if (tree_digest(module / 'src') != tree_digest(expected / 'src')
                        or sha256(module / 'pom.xml') != sha256(expected / 'pom.xml')
                        or (module.parent / 'pom.xml').read_bytes() != parent_pom(PHASES[phase])):
                    raise ValueError(f'{phase}/{name}: 소스 또는 POM 불일치')
            runs.append(result(module, phase, repo, read))
    return {'revision': REVISION, 'runs': runs}


def verify(path):
    recorded = json.loads((path / 'results.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    evidence = collect(path, SOURCES)
    if json.dumps(recorded, sort_keys=True) != json.dumps(evidence, sort_keys=True):
        raise ValueError('스타터 기록과 실제 빌드 근거가 다릅니다.')
    return evidence


def run(args):
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    settings = mvn.parents[1] / 'conf/settings.xml'
    BASE.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=BASE, prefix='run-'))
    print(work, flush=True)
    modules = args.module or SOURCES
    for phase, boot in PHASES.items():
        (work / phase).mkdir()
        (work / phase / 'pom.xml').write_bytes(parent_pom(boot))
    with session(BASE, 'public', Path(os.environ['JAVA_HOME']).resolve(strict=True)) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        command = [mvn, '-B', '-ntp', '-V', '-s', settings, '-gs', settings, '-Dstyle.color=never',
                   f'-Dmaven.repo.local={repo}', '-DincludeScope=test', '-Dmdep.outputFile=target/classpath.txt']
        if not args.online:
            command.append('-o')
        for name in modules:
            source = args.source / 'Boot' / f'org.egovframe.boot.starter.{name}' / 'src'
            check_source(source, name)
            original = work / 'source' / name
            shutil.copytree(source, original)
            for phase, boot in PHASES.items():
                module = work / phase / name
                prepare(original, name, phase, module)
                goals = ['test-compile'] if phase == 'unchanged' else ['package', CLASSPATH]
                with (module / 'maven.log').open('xb') as log:
                    code = subprocess.run([*command, 'clean', *goals], cwd=module,
                                          env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
                (module / 'exit.txt').write_text(f'{code}\n', encoding='ascii')
                print(f'{phase}/{name} Boot {boot}: Maven {code}', flush=True)
    data = collect(work, modules)
    (work / 'results.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--maven', type=Path, help='Maven 3.9.16 홈')
    mode.add_argument('--verify', type=Path, help='기존 네 스타터 실행 디렉터리 대조')
    parser.add_argument('--source', type=Path, help='Beta-2 루트')
    parser.add_argument('--online', action='store_true', help='최초 실행 시 공개 Maven 의존성 조회 허용')
    parser.add_argument('--module', choices=SOURCES, nargs='+', help='부분 실행은 후보 판정 입력으로 쓸 수 없음')
    args = parser.parse_args()
    if args.verify and (args.source or args.online or args.module):
        parser.error('대조 시에는 --verify만 지정하세요.')
    if args.maven and (not args.source or args.module and len(set(args.module)) != len(args.module)):
        parser.error('--source 및 중복 없는 모듈이 필요합니다.')
    try:
        data = verify(args.verify) if args.verify else run(args)
        for row in data['runs']:
            print(json.dumps(row))
        return int(not all(row['passed'] for row in data['runs']))
    except (ValueError, OSError, KeyError, BadZipFile, ET.ParseError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
