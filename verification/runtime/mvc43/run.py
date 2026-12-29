"""4.3.2 MVC 원본 실패를 validation 보충 리액터 또는 외부 의존성 두 대조군과 비교한다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import mkdtemp
from zipfile import BadZipFile

from tools import cache, jar_compare, reactor43, recovery43, validation_inputs as validation
from tools.phase2 import ROOT
from tools.validation_inputs import MVC, BINARY, POM, fingerprint
from verification.runtime.fieldchecks import assemble, check
from verification.runtime.validation.assembly import trace

BUILD = ROOT / 'build'
MODULE = Path('Presentation') / MVC
JAR = f'{MVC}-4.3.2.jar'
MAIN_SHA256 = 'dbfd79d53eea5e9b33e8546064fa27563b47e3b8807d4525a85d7b523237d104'
PROJECTS = {reactor43.ROOT: 'pom', 'org.egovframe.rte.fdl.logging': 'jar',
            'org.egovframe.rte.fdl.cmmn': 'jar', validation.NAME: 'jar', MVC: 'jar'}
COMPILE = 'Compiling 26 source files with javac [debug parameters release 8] to target/classes'


def check_mvc_inputs(source, pins):
    for path, key in validation.GIT_POMS.items():
        validation.checked(source / path, pins[key])
    root = source / MODULE
    digest = hashlib.sha256()
    paths = sorted(path.relative_to(root).as_posix() for path in (root / 'src/main').rglob('*') if path.is_file())
    for name in paths:
        validation.update_tree(digest, name, fingerprint((root / name).read_bytes())['sha256'])
    if digest.hexdigest() != MAIN_SHA256:
        raise ValueError('원본 MVC src/main 파일 목록 또는 SHA-256 불일치')


def validation_inputs(source):
    files = validation.module_files(source / validation.MODULE)
    pom = files.pop('pom.xml')
    resources = {name.removeprefix('src/main/resources/'): data for name, data in files.items()}
    return pom, resources


def original_failure(text, status):
    # 전체 -fae 로그와 달리 선택 빌드는 MVC에서 끝나므로 verify의 후속 모듈 조건은 적용하지 않는다.
    body, sep, summary = text.partition('[INFO] Reactor Summary:\n')
    if (status != 1 or not sep or text.count('[INFO] Reactor Summary') != 1 or
            re.findall(r'^\[INFO] BUILD (\w+)$', text, re.M) != ['FAILURE'] or
            text.count('[ERROR] Failed to execute goal') != 1 or not reactor43.FAILURE.search(summary) or
            '[INFO] 2 errors' not in body):
        raise ValueError('원본 MVC RteFieldChecks.java:21,43의 FieldChecks 누락과 다른 결과')
    rows = reactor43.summary_rows(summary, PROJECTS.keys(), False)
    expected = {name: 'FAILURE' if name == MVC else 'SUCCESS' for name in PROJECTS}
    if rows != expected or list(rows) != list(PROJECTS) or [m[1] for m in reactor43.BUILD.finditer(body)] != list(PROJECTS):
        raise ValueError('원본 validation 선행 성공·MVC 단독 실패 필요')
    return {'build': 'FAILURE', 'projects': rows, 'diagnostic': 'RteFieldChecks.java:21,43 FieldChecks'}


def validation_copy(text, expected):
    # 다른 선행 모듈의 복사·컴파일 로그를 validation의 기록으로 세지 않는다.
    start = f'[INFO] Building {validation.NAME} 0.9 '
    block = text.partition(start)[2].partition('[INFO] Building ')[0]
    copies = re.findall(r'^\[INFO] Copying (\d+) resources from src/main/resources to target/classes$', block, re.M)
    if copies != [str(expected)] or '[INFO] No sources to compile\n' not in block:
        raise ValueError(f'validation의 리소스 {expected}개 복사·Java 소스 없음 기록 불일치')


def subset(directory):
    data = validation.checked(directory / assemble.JAR, assemble.SUBSET)
    raw = (directory / 'fieldchecks.json').read_bytes()
    receipt = json.loads(raw)
    if (receipt.get('kind') != 'local-fieldchecks-subset' or receipt.get('baseline_mvc') != assemble.BASELINE or
            receipt.get('assembly_sha256') != check.ASSEMBLY_SHA256 or
            receipt.get('jar') != {'name': assemble.JAR, **assemble.SUBSET}):
        raise ValueError('FieldChecks 부분 조립 JAR과 영수증 불일치')
    return data, {'kind': receipt['kind'], **assemble.SUBSET, 'receipt_sha256': fingerprint(raw)['sha256'],
                  'assembly_sha256': check.ASSEMBLY_SHA256, 'classes': len(assemble.MEMBERS)}


def dependency(arm, args, local, pins):
    pom = validation.checked(args.center / POM, pins[POM])
    if arm == 'center':
        data = validation.checked(args.center / BINARY, pins[BINARY])
        evidence = {'kind': 'center', **pins[BINARY]}
    else:
        data, evidence = subset(args.fieldchecks)
    (local / BINARY.parent).mkdir(parents=True)
    (local / BINARY).write_bytes(data)
    (local / POM).write_bytes(pom)
    return {**evidence, 'pom': pins[POM]}


def mvc_jar(source, jar, center):
    files, _ = validation.unpack(jar.read_bytes())
    module = source / MODULE
    pom = f'META-INF/maven/{validation.GROUP}/{MVC}/pom.xml'
    if (files.get(pom) != (module / 'pom.xml').read_bytes() or
            files.get('META-INF/taglib.tld') != (module / 'src/main/resources/META-INF/taglib.tld').read_bytes()):
        raise ValueError('MVC 내장 POM 또는 taglib.tld 불일치')
    classes = module / 'target/classes'
    names = {p.relative_to(classes).as_posix() for p in classes.rglob('*.class')}
    if names != {name for name in files if name.endswith('.class')} or any(
            files[name] != (classes / name).read_bytes() for name in names):
        raise ValueError('MVC 컴파일 출력과 JAR 클래스 불일치')
    pair = jar_compare.compare(center, jar)
    diff = pair['differences']['classes']
    if recovery43.CONSUMER_CLASS not in names or len(names) != 29 or diff['official_only'] or diff['rebuilt_only']:
        raise ValueError('센터 MVC와 재빌드 클래스 경로 불일치')
    return pair


def package(args, work, arm, pins):
    source = recovery43.workspace(work / arm, args.objects, args.center, args.cache)
    local = source.parent / 'maven'
    check_mvc_inputs(source, pins)
    original = arm == 'original'
    reconstructed = arm == 'reconstructed'
    if reconstructed:
        supplement, pom, resources, classes = recovery43.overlay(
            source, args.center, args.assembly / BINARY.name, args.assembly / 'receipt.json')
    else:
        pom, resources = validation_inputs(source)
        classes = {}
    shutil.copytree(args.cache, local, ignore=recovery43.isolated_copy)
    if original or reconstructed:
        selection = ['-pl', ':' + MVC, '-am']
    else:
        validation_input = dependency(arm, args, local, pins)
        selection = ['-pl', ','.join(':' + name for name in PROJECTS if name != validation.NAME)]
    env = {key: os.environ[key] for key in ('JAVA_HOME', 'HOME', 'PATH', 'TMPDIR') if key in os.environ}
    env.update(MAVEN_SKIP_RC='1', MAVEN_BASEDIR=str(source), TZ='UTC',
               MAVEN_OPTS='-Duser.language=en -Duser.country=US -Dfile.encoding=UTF-8')
    version = subprocess.check_output(['mvn', '-B', '-v'], cwd=source, env=env, text=True)
    if not re.search(r'^Apache Maven 3\.9\.16 ', version, re.M) or not re.search(r'^Java version: 1\.8\.0_514,', version, re.M):
        raise ValueError('Maven 3.9.16·JDK 8u514 필요')
    settings = recovery43.SETTINGS
    command = ['mvn', '-o', '-B', '-ntp', '-s', settings, '-gs', settings, f'-Dmaven.repo.local={local}',
               '-Dmaven.test.skip=true', '-Dmaven.javadoc.skip=true', '-Dmaven.source.skip=true',
               *selection, 'clean', 'package']
    log = source.parent / 'maven.log'
    with log.open('xb') as stream:
        status = subprocess.run(command, cwd=source, env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
    raw = log.read_bytes()
    text = raw.decode()
    result = {'exit': status, 'log': fingerprint(raw), 'selection': selection, 'mvc': None}
    jar = source / MODULE / 'target' / JAR
    if original:
        result.update(original_failure(text, status))
        if jar.exists():
            raise ValueError('실패한 원본 빌드에서 MVC JAR 발견')
    else:
        if status:
            raise ValueError(f'{arm} Maven 종료 {status}: {log}')
        result.update(reactor43.verify(text, PROJECTS, control=not reconstructed, recovered=reconstructed))
    if original or reconstructed:
        recovery43.clean_cache(local)
        check_mvc_inputs(source, pins)
        validation_copy(text, len(resources) + len(classes))
        packaged = trace(source, pom, resources, classes, classes.keys())
        result['validation'] = {'kind': 'overlay' if reconstructed else 'git', **packaged}
        if reconstructed:
            result['supplement'] = supplement
            result['added_under'] = (validation.MODULE / recovery43.RESOURCES).as_posix()
    else:
        if (source / validation.MODULE / 'target').exists():
            raise ValueError(f'{arm} 대조군에서 validation 모듈 빌드: {log}')
        result['validation'] = validation_input
    if not original:
        pin, = (p for p in cache.runtime_pins(ROOT) if p.relative.name == JAR)
        pair = mvc_jar(source, jar, args.center / pin.relative)
        if pair['official']['sha256'] != pin.sha256:
            raise ValueError('비교용 센터 MVC JAR SHA-256 불일치')
        result['mvc'] = pair
    if COMPILE not in text.split(f'Building {MVC} 4.3.2')[-1]:
        raise ValueError('MVC Java 26개 컴파일 기록 누락')
    (source.parent / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(arm, result['build'], status, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--objects', type=Path, default=BUILD / 'phase5/runtime/objects.git')
    parser.add_argument('--cache', type=Path, required=True, help='validation 0.9가 없는 Maven 캐시')
    parser.add_argument('--center', type=Path, default=BUILD / 'phase7/center')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fieldchecks', type=Path, help='부분 조립 JAR 및 fieldchecks.json 디렉터리')
    mode.add_argument('--assembly', type=Path, help='javac 전체 조립 JAR 및 receipt.json 디렉터리')
    args = parser.parse_args()
    base = BUILD / ('phase14/12' if args.assembly else 'phase13/10')
    base.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=base, prefix='run-'))
    print(work, flush=True)
    try:
        pins = validation.pins(ROOT)
        arms = ('original', 'reconstructed') if args.assembly else ('original', 'center', 'subset')
        results = {arm: package(args, work, arm, pins) for arm in arms}
        report = {'commit': recovery43.COMMIT, 'mvc_main_sha256': MAIN_SHA256, 'maven': '3.9.16',
                  'java': '1.8.0_514', 'tests': 'skipped', 'decision': 'HOLD', 'runs': results}
        if args.assembly:
            report.update(original_restored=False, derived_reactor_success=True)
        else:
            jars = [work / arm / 'source43' / MODULE / 'target' / JAR for arm in ('center', 'subset')]
            comparison = jar_compare.compare(*jars)
            if not comparison['bytecode_match']:
                raise ValueError('센터 의존성과 조립 의존성 사용 시 MVC 클래스 바이트 차이')
            report.update(controls_bytecode_match=True, controls_jar_identical=comparison['identical'])
        (work / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    except (OSError, ValueError, subprocess.CalledProcessError, BadZipFile) as exc:
        parser.exit(1, f'MVC 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
