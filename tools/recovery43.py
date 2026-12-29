"""Git 원본과 분리한 4.3.2 전체 빌드: validation에 명시한 클래스만 보충한다.

원본 34c80d0f의 validation 모듈에는 리소스만 있고 MVC에서 FieldChecks를 찾지
못한다. 원본 실패와 validation 제외 대조군의 판정은 tools.reactor43을 사용한다.

JDK 8·Maven 3.9.16, 저장소 루트에서 두 파생본을 별도 실행한다.
  python3 -m tools.recovery43 --assembly build/phase9/03/spring-modules-validation-0.9.jar \\
    --receipt build/phase9/03/receipt.json --work build/phase9/04/rebuilt
  python3 -m tools.recovery43 --center-classes --work build/phase9/04/control

각 새 작업 폴더에 Git 아카이브와 오프라인 캐시를 분리한다. POM과 리소스 10개를
유지하고 src/main/resources에 .class만 추가한다. 실행 후 해당 작업 폴더만 버리면
된다. prepared.json은 입력 기록이다. result.json은 clean package의 프로젝트 31개와
기본 JAR 28개를 확인한 뒤에만 쓴다. 시험은 생략한다. 조립 영수증 대조는 서명
검증이나 출처 증명이 아니며, 어느 경우도 원본 빌드 성공으로 세지 않는다.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tarfile
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from verification.runtime.validation import build as assembly_build
from . import phase2, reactor43, validation_inputs as validation

ROOT = phase2.ROOT
COMMIT = '34c80d0f2c1dd6aaa491481e27a9961fa7222fb9'
SETTINGS = ROOT / 'verification/web-sample/settings.xml'
RESOURCES = Path('src/main/resources')
MVC_SOURCE = Path('Presentation') / validation.MVC / 'src/main/java'
CONSUMER_CLASS = validation.CONSUMER.relative_to(MVC_SOURCE).with_suffix('.class').as_posix()


def clean_cache(cache):
    if os.path.lexists(cache / validation.BINARY.parent):
        raise ValueError('validation 0.9가 없는 원본 빌드 전용 Maven 캐시가 필요합니다.')


def isolated_copy(directory, names):
    if any((Path(directory) / name).is_symlink() for name in names):
        raise ValueError('Maven 캐시의 심볼릭 링크는 복사하지 않습니다.')
    return ()


def workspace(work, objects, repository, cache):
    work = work.resolve()
    if ROOT / 'build' not in work.parents or any(work.is_relative_to(path.resolve())
                                                 for path in (objects, repository, cache)):
        raise ValueError('입력과 분리된 build/ 아래 새 작업 경로를 지정하세요.')
    clean_cache(cache)
    work.mkdir(parents=True)
    source = work / 'source43'
    source.mkdir()
    command = ['git', '--no-replace-objects', '-C', objects.resolve(), '-c', 'core.autocrlf=false',
               'archive', '--format=tar', COMMIT]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode='r|') as archive:
            archive.extractall(source, filter='data')
        if process.wait():
            raise ValueError('4.3.2 Git 아카이브 생성 실패')
    return source


def check_assembly(data, receipt, git, center, pins):
    files, _ = validation.unpack(data)
    # 고정된 센터 클래스 경로·major와 Git 리소스 경로·바이트를 모두 대조한 뒤에만 쓴다.
    inventory = assembly_build.compare(files, center, git)
    if inventory['identical_classes'] == inventory['classes']:
        raise ValueError('센터 클래스 전체와 같은 바이트는 별도 대조군에서만 사용하세요.')
    classes = {name: raw for name, raw in files.items() if name.endswith('.class')}
    evidence = {'kind': 'javac', **validation.fingerprint(data),
                'source_sha256': pins[validation.SOURCES]['sha256'], 'module_sha256': validation.MODULE_SHA256,
                'center_sha256': pins[validation.BINARY]['sha256'],
                **{key: inventory[key] for key in ('classes', 'resources', 'tree_sha256', 'field_checks',
                                                    'identical_classes', 'field_checks_identical')}}
    expected = {**evidence, 'dependencies': {gav: sha for gav, _, sha in assembly_build.DEPENDENCIES},
                'source_java': sum('$' not in name for name in classes),
                'class_major': {str(k): v for k, v in inventory['class_major'].items()}}
    if (not isinstance(receipt, dict) or not re.fullmatch(r'1\.8\.0_\d+', str(receipt.get('javac'))) or
            any(receipt.get(key) != value for key, value in expected.items())):
        raise ValueError('조립 영수증과 JAR·소스·Git 입력 불일치')
    return classes, {**evidence, 'javac': receipt['javac']}


def overlay(source, repository, assembly, receipt):
    pins = validation.pins(ROOT)
    for path, key in validation.GIT_POMS.items():
        validation.checked(source / path, pins[key])
    if validation.fingerprint((source / validation.CONSUMER).read_bytes())['sha256'] != validation.CONSUMER_SHA256:
        raise ValueError('MVC RteFieldChecks.java 불일치')
    module = source / validation.MODULE
    inputs = validation.module_files(module)
    pom = inputs.pop('pom.xml')
    git = {name.removeprefix(RESOURCES.as_posix() + '/'): raw for name, raw in inputs.items()}
    binary = validation.BINARY
    center, _ = validation.unpack(validation.checked(repository / binary, pins[binary]))
    if assembly:
        receipt_data = receipt.read_bytes()
        classes, evidence = check_assembly(assembly.read_bytes(), json.loads(receipt_data), git, center, pins)
        evidence['receipt_sha256'] = validation.fingerprint(receipt_data)['sha256']
    else:
        inventory = validation.inventory(center, False)
        if validation.resources(center) != git or center[validation.EMBEDDED] != pom:
            raise ValueError('센터 배포본과 Git POM·리소스 불일치')
        classes = {name: raw for name, raw in center.items() if name.endswith('.class')}
        evidence = {'kind': 'pinned-center', 'sha256': pins[binary]['sha256'],
                    'module_sha256': validation.MODULE_SHA256,
                    **{key: inventory[key] for key in ('classes', 'resources', 'tree_sha256')}}
    # target/classes는 clean에서 지워진다. Git 리소스에 덮어쓰지 않고 별도 트리에만 추가한다.
    for name, raw in classes.items():
        destination = module / RESOURCES / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('xb') as output:
            output.write(raw)
    return evidence, pom, git, classes


def package(source, cache):
    env = {key: os.environ[key] for key in ('PATH', 'JAVA_HOME', 'HOME', 'LANG', 'TMPDIR') if key in os.environ}
    if home := env.get('JAVA_HOME'):
        env['PATH'] = os.pathsep.join((str(Path(home) / 'bin'), env['PATH']))
    env.update(MAVEN_SKIP_RC='1', MAVEN_BASEDIR=str(source), TZ='UTC')
    version = subprocess.check_output(['mvn', '-B', '-v'], cwd=source, env=env, text=True)
    java = re.search(r'^Java version: (1\.8\.0_\d+),', version, re.M)
    if not java or not re.search(r'^Apache Maven 3\.9\.16 ', version, re.M):
        raise ValueError('Maven 3.9.16·JDK 8을 지정하세요.')
    args = ['mvn', '-o', '-B', '-ntp', '-fae', '-s', SETTINGS, '-gs', SETTINGS,
            f'-Dmaven.repo.local={cache}', '-Dmaven.test.skip=true', 'clean', 'package']
    log = source.parent / 'package.log'
    with log.open('xb') as stream:
        result = subprocess.run(args, cwd=source, env=env, stdout=stream, stderr=subprocess.STDOUT)
    clean_cache(cache)
    if result.returncode:
        raise ValueError(f'Maven 종료 {result.returncode}: {log}')
    statuses = reactor43.verify(log.read_text(encoding='utf-8'), reactor43.projects(source / 'pom.xml'),
                                recovered=True)
    return {'maven': '3.9.16', 'java': java[1], 'tests': 'skipped', **statuses}


def check_validation(data, pom, git, classes):
    files, _ = validation.unpack(data)
    if (files.get(validation.EMBEDDED) != pom or validation.resources(files) != git or
            files.keys() - validation.METADATA != classes.keys() | git.keys() or
            any(files[name] != raw for name, raw in classes.items())):
        raise ValueError('최종 validation JAR의 POM·리소스·클래스 불일치')


def artifacts(source, pom, git, classes):
    jars = {}
    for node in ET.parse(source / 'pom.xml').findall('modules/module', phase2.NS):
        path = Path(node.text.strip())
        if path.parent.name == 'Parent':
            continue
        jar = source / path / 'target' / f'{path.name}-{reactor43.project_version(path.name)}.jar'
        data = jar.read_bytes()
        jars[path.name] = validation.fingerprint(data)
        if path == validation.MODULE:
            check_validation(data, pom, git, classes)
            continue
        with ZipFile(BytesIO(data)) as archive:
            poms = [name for name in archive.namelist() if name.startswith('META-INF/maven/')
                    and name.endswith(f'/{path.name}/pom.xml')]
            if len(poms) != 1 or archive.read(poms[0]) != (source / path / 'pom.xml').read_bytes():
                raise ValueError(f'{jar.name}: 내장 POM 누락 또는 불일치')
            if path.name == validation.MVC and CONSUMER_CLASS not in archive.namelist():
                raise ValueError('최종 MVC JAR에서 RteFieldChecks.class 누락')
    return jars


def run(args):
    source = workspace(args.work, args.objects, args.repository, args.cache)
    evidence, pom, git, classes = overlay(source, args.repository, args.assembly, args.receipt)
    cache = source.parent / 'maven43'
    shutil.copytree(args.cache, cache, ignore=isolated_copy)
    report = {'commit': COMMIT, 'derived': True, 'supplement': evidence}
    (source.parent / 'prepared.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if not args.prepare_only:
        report['reactor'] = package(source, cache)
        report['jars'] = artifacts(source, pom, git, classes)
        (source.parent / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--objects', type=Path, default=ROOT / 'build/phase5/runtime/objects.git')
    parser.add_argument('--repository', type=Path, default=ROOT / 'build/phase7/center', help='센터 원본 대조용')
    parser.add_argument('--cache', type=Path, default=ROOT / 'build/phase7/maven43', help='원본 전용 Maven 캐시')
    parser.add_argument('--work', type=Path, required=True, help='build/ 아래 존재하지 않는 작업 경로')
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--assembly', type=Path, help='별도 javac 조립본')
    choice.add_argument('--center-classes', action='store_true', help='센터 클래스만 쓰는 별도 대조군')
    parser.add_argument('--receipt', type=Path, help='조립본의 영수증 JSON')
    parser.add_argument('--prepare-only', action='store_true', help='파생 트리·전용 캐시만 준비하고 Maven 실행 생략')
    args = parser.parse_args(argv)
    if bool(args.assembly) != bool(args.receipt):
        parser.error('--assembly와 --receipt는 함께 지정하세요.')
    try:
        print(json.dumps(run(args), indent=2))
    except (OSError, ValueError, BadZipFile, tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'4.3.2 파생 빌드 실패: {exc}\n')


if __name__ == '__main__':
    main()
