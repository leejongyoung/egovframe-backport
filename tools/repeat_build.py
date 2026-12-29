"""같은 릴리스의 Git 아카이브를 두 번 풀어 오프라인 패키징하고 기본 JAR을 대조한다."""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tarfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from verification.runtime.validation import build as validation_build
from . import checksums, jar_compare, phase2, rebuild_report, recovery43, validation_inputs

ROOT = phase2.ROOT
SETTINGS = ROOT / 'verification/web-sample/settings.xml'
TAGS = {'line43': 'v4.3.2-Final', 'line51': 'v5.1.0-Beta-2'}
TIMESTAMP = '2026-01-01T00:00:00Z'
COMPILER_STATUS = Path('target/maven-status/maven-compiler-plugin/compile/default-compile')


def projects(source, digest):
    # 빈 핀 목록: 센터 JAR이나 소스 JAR은 이 비교의 입력이 아니다.
    rows = rebuild_report.reactor(source, digest, None, {}, False)
    if any(not row.gav for row in rows):
        raise ValueError('모듈 POM 누락')
    return rows


def selected(rows, module):
    jars = [row for row in rows if row.packaging == 'jar' and
            (module is None or row.gav.split(':')[1] == module)]
    if not jars or (module is not None and len(jars) != 1):
        raise ValueError('비교할 기본 JAR이 없거나 모듈 선택이 모호합니다.')
    return jars


def observe(source, row, seen):
    if row.target is None:
        return None
    path = source / row.path / row.target['path']
    info = path.stat()
    key = info.st_dev, info.st_ino
    if key in seen:
        raise ValueError(f'{row.gav}: 같은 JAR 재사용')
    seen.add(key)
    jar = jar_compare.inventory(path)
    group, name, _ = row.gav.split(':')
    embedded = f'META-INF/maven/{group}/{name}/pom.xml'
    if jar.files['metadata'].get(embedded) != row.pom_sha256:
        raise ValueError(f'{row.gav}: 내장 POM 누락 또는 불일치')
    return jar


def compare(line, left, right, module=None, *, root=ROOT):
    """두 소스 루트의 POM에서 분모를 구한다. 실행·소스 출처 확인은 호출자 몫이다."""
    left, right = left.resolve(), right.resolve()
    if left.is_relative_to(right) or right.is_relative_to(left):
        raise ValueError('서로 독립된 두 소스 경로를 지정하세요.')
    digest = phase2.releases(root / 'artifacts/releases.csv')[TAGS[line]]
    a, b = projects(left, digest), projects(right, digest)
    return _compare(left, right, a, b, module)


def _compare(left, right, a, b, module=None, *, verify_outputs=None):
    if [(r.path, r.gav, r.pom_sha256) for r in a] != [(r.path, r.gav, r.pom_sha256) for r in b]:
        raise ValueError('두 빌드의 모듈 목록 또는 POM 해시 불일치')
    jars = []
    seen = set()
    for first, second in zip(selected(a, module), selected(b, module), strict=True):
        x, y = observe(left, first, seen), observe(right, second, seen)
        if verify_outputs:
            verify_outputs(left, first, x)
            verify_outputs(right, second, y)
        row = {'gav': first.gav, 'pom_sha256': first.pom_sha256,
               'left': x.summary if x else None, 'right': y.summary if y else None}
        if x is None or y is None:
            row['status'] = 'missing-both' if x is y else 'missing-left' if x is None else 'missing-right'
        elif x.summary['sha256'] == y.summary['sha256']:
            row['status'] = 'identical'
        else:
            row['status'] = 'different'
            row['changed_payloads'] = [kind for kind in jar_compare.KINDS if x.files[kind] != y.files[kind]]
            changes = jar_compare.zip_changes(x, y)
            row['zip_changes'] = {key: changes[key] for key in
                                  ('changed_counts', 'central_order_changed', 'local_order_changed', 'comment_changed')}
        jars.append(row)
    same = sum(r['status'] == 'identical' for r in jars)
    different = sum(r['status'] == 'different' for r in jars)
    return {'expected': len(jars), 'compared': same + different, 'identical': same,
            'different': different, 'missing': len(jars) - same - different, 'jars': jars}


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _git(objects, *args, **kwargs):
    git = ['git', '--no-replace-objects', '-C', objects, '-c', 'core.autocrlf=false', '-c', 'core.eol=lf']
    return subprocess.check_output([*git, *args], env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}, **kwargs)


def git_source(line, objects):
    """릴리스 원장과 로컬 Git 객체에서 아카이브 생성 전의 입력 명세를 구한다."""
    releases = ROOT / 'artifacts/releases.csv'
    tag = TAGS[line]
    digest = phase2.releases(releases)[tag]
    commit = next(r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256')) if r['tag'] == tag)
    tree = _git(objects, 'rev-parse', commit + '^{tree}', text=True).strip()
    listing = _git(objects, 'ls-tree', '-rz', commit)
    files = {}
    for record in listing.rstrip(b'\0').split(b'\0'):
        header, path = record.split(b'\t', 1)
        mode, kind, oid = header.split()
        name = path.decode()
        if kind != b'blob' or mode not in (b'100644', b'100755') or 'target' in Path(name).parts:
            raise ValueError(f'원본 소스 파일이 아닌 항목: {name}')
        files[name] = (mode == b'100755', oid.decode())
    return {'tag': tag, 'commit': commit, 'tree': tree, 'files': len(files), 'root_pom_sha256': digest}, files


def archive_source(line, objects, archive):
    identity, files = git_source(line, objects)
    _git(objects, 'archive', '--format=tar', '-o', archive, identity['commit'])
    identity['archive_sha256'] = sha256(archive)
    return identity, files


def extract(archive, source, files):
    source.mkdir(parents=True)
    with tarfile.open(archive) as stream:
        for entry in stream:
            if not (entry.isdir() or entry.isfile() and entry.name in files):
                raise ValueError(f'Git 아카이브 항목 오류: {entry.name}')
            # Windows의 stat은 Git 실행 비트를 표현할 수 없어 추출 전에도 대조한다.
            if entry.isfile() and bool(entry.mode & 0o100) != files[entry.name][0]:
                raise ValueError(f'Git 원본과 아카이브 실행 권한 불일치: {entry.name}')
            stream.extract(entry, source, filter='data')
    verify_source(source, files)


def verify_source(source, files, *, built=False):
    """빌드 후에도 Git의 POM 바로 옆 target 외에는 파일 추가·제거·변경을 허용하지 않는다."""
    count = 0
    for directory, dirs, names in source.walk():
        relative = directory.relative_to(source)
        if built and 'target' in dirs and (relative / 'pom.xml').as_posix() in files:
            dirs.remove('target')
        for filename in names:
            name = (relative / filename).as_posix()
            path = directory / filename
            info = path.lstat()
            if name not in files or not stat.S_ISREG(info.st_mode):
                raise ValueError(f'Git 원본에 없는 파일 또는 링크: {name}')
            executable, oid = files[name]
            # Git의 blob 식별자는 헤더를 포함한다. 줄바꿈 변환도 허용하지 않는다.
            digest = hashlib.sha1(f'blob {info.st_size}\0'.encode())
            with path.open('rb') as stream:
                hashlib.file_digest(stream, lambda: digest)
            if digest.hexdigest() != oid or (os.name != 'nt' and bool(info.st_mode & 0o100) != executable):
                raise ValueError(f'Git 원본과 추출 파일 불일치: {name}')
            count += 1
    if count != len(files):
        raise ValueError(f'Git 원본 파일 누락: {count}/{len(files)}')


def check_seed(repository, rows, source):
    for row in rows:
        group, artifact, version = row.gav.split(':')
        if os.path.lexists(repository / checksums.jar_path(group, artifact, version).parent):
            raise ValueError(f'원본 전용 캐시에 빌드 대상 좌표가 있습니다: {row.gav}')
    version = ET.parse(source / 'pom.xml').findtext('properties/spring.framework.version', namespaces=phase2.NS)
    core = checksums.jar_path('org.springframework', 'spring-core', version)
    checked = set()
    for _, path, status, digest, size in checksums.entries(checksums.MANIFEST):
        if status == 'found' and (repository / path).is_file():
            if checksums.compare(repository, path, digest, size) != 'match':
                raise ValueError(f'원장과 캐시 불일치: {path}')
            checked.add(path)
    if core not in checked:
        raise ValueError(f'원장 또는 캐시 누락: {core}')
    return len(checked)


def copy_seed(repository, dest):
    dest.mkdir()
    digest = hashlib.sha256()
    count = 0
    for path in sorted(repository.rglob('*')):
        relative = path.relative_to(repository)
        target = dest / relative
        if path.is_symlink():
            raise ValueError(f'캐시 심볼릭 링크: {relative}')
        if path.is_dir():
            target.mkdir()
        elif path.is_file():
            shutil.copyfile(path, target)
            digest.update(relative.as_posix().encode() + b'\0' + bytes.fromhex(sha256(target)))
            count += 1
        else:
            raise ValueError(f'캐시 일반 파일 아님: {relative}')
    return {'files': count, 'sha256': digest.hexdigest()}


def package(line, run, module):
    source = run / 'source'
    home, tmp = run / 'home', run / 'tmp'
    home.mkdir()
    tmp.mkdir()
    env = {key: os.environ[key] for key in ('PATH', 'JAVA_HOME') if key in os.environ}
    env.update(HOME=str(home), TMPDIR=str(tmp), TZ='UTC', LANG='en_US.UTF-8', MAVEN_SKIP_RC='1',
               MAVEN_BASEDIR=str(source), MAVEN_OPTS='-Duser.timezone=UTC -Dfile.encoding=UTF-8',
               JAVA_TOOL_OPTIONS=f'"-Duser.home={home}" "-Djava.io.tmpdir={tmp}"')
    args = ['mvn', '-o', '-B', '-V', '-ntp', '-fae', '-s', SETTINGS, '-gs', SETTINGS,
            f'-Dmaven.repo.local={run / "repository"}', '-Dmaven.test.skip=true', '-Dmaven.javadoc.skip=true',
            f'-Dproject.build.outputTimestamp={TIMESTAMP}']
    if module:
        args += ['-pl', ':' + module]
    log = run / 'package.log'
    with log.open('xb') as output:
        result = subprocess.run([*args, 'clean', 'package'], cwd=source, env=env, umask=0o022,
                                stdout=output, stderr=subprocess.STDOUT)
    with log.open(encoding='utf-8', errors='replace') as stream:
        banner = ''.join(stream.readline() for _ in range(12))
    java = re.search(r'^Java version: ([\d._]+),', banner, re.M)
    if (not re.search(r'^Apache Maven 3\.9\.16 ', banner, re.M) or not java or
            not java[1].startswith('1.8.' if line == 'line43' else '17.')):
        raise ValueError(f'{line}: Maven 3.9.16 및 계열별 JDK 버전을 확인하세요. ({log})')
    return {'maven': '3.9.16', 'java': java[1], 'exit': result.returncode}


def rebuild_validation(directory, center, dependencies):
    work = directory / 'validation'
    work.mkdir()
    copy_seed(dependencies, work / 'deps')
    source = directory / 'source'
    validation_build.build(source, center, work, fetch=False)
    evidence, _, _, _ = recovery43.overlay(
        source, center, work / validation_inputs.BINARY.name, work / 'receipt.json')
    return evidence


def _compiler_outputs(source, row, jar):
    """Maven이 사용한 절대 입력 경로와 target/classes의 실제 바이트를 확인한다."""
    from .artifact_pairs import separate_file

    module = source / row.path
    target = module / 'target'
    classes = target / 'classes'
    payloads = {}
    for directory, _, names in target.walk():
        for name in names:
            path = directory / name
            separate_file(path)
            if path.is_relative_to(classes):
                payloads[path.relative_to(classes).as_posix()] = sha256(path)
    java = sorted(str(path) for path in (module / 'src/main/java').rglob('*.java'))
    status = module / COMPILER_STATUS
    created = []
    if java:
        if sorted((status / 'inputFiles.lst').read_text('utf-8').splitlines()) != java:
            raise ValueError(f'{row.gav}: 다른 트리의 컴파일 입력 또는 원본 Java 누락')
        created = (status / 'createdFiles.lst').read_text('utf-8').splitlines()
    elif status.exists():
        raise ValueError(f'{row.gav}: Java 원본 없는 모듈의 컴파일 기록')
    # Beta-2의 주석 처리기가 만든 메타데이터도 createdFiles에 들어간다.
    if (sorted(n for n in created if n.endswith('.class')) != sorted(n for n in payloads if n.endswith('.class'))
            or any(n not in payloads for n in created)):
        raise ValueError(f'{row.gav}: 컴파일 생성 목록과 target/classes 불일치')
    if jar and payloads != jar.files['classes'] | jar.files['resources']:
        raise ValueError(f'{row.gav}: target/classes와 기본 JAR 내용 불일치')


def _dependencies(source, rows):
    # compiler 3.16.0이 보관한 클래스 경로는 같은 실행의 캐시 또는 reactor 기본 JAR이어야 한다.
    repository = source.parent / 'repository'
    targets = {source / row.path / row.target['path'] for row in rows if row.target}
    for row in rows:
        status = source / row.path / COMPILER_STATUS
        entries = (status / 'dependencies.lst').read_text('utf-8').splitlines()
        for entry in entries:
            match = re.fullmatch(r'classpath:(.+\.jar)\t(\d+):\d+', entry)
            if not match:
                raise ValueError(f'{row.gav}: 컴파일 의존성 기록 오류')
            path = Path(match[1])
            if ('..' in path.parts or not (path.is_relative_to(repository) or path in targets)
                    or not path.is_file() or path.stat().st_size != int(match[2])):
                raise ValueError(f'{row.gav}: 다른 빌드의 컴파일 의존성 또는 파일 불일치')
        if not entries:
            raise ValueError(f'{row.gav}: 컴파일 의존성 누락')


def verify_existing(line, work):
    """두 macOS 원본 전체 빌드의 보관본만 읽는다. 파생본이나 단일 모듈은 받지 않는다."""
    from . import artifact_pairs, jar_metadata, repro_profile

    work = work.resolve(strict=True)
    receipt = work / 'result.json'
    artifact_pairs.separate_file(receipt)
    record = jar_metadata.record(receipt)
    settings = repro_profile.settings(line, work, record)
    files = artifact_pairs.source_inventory(line, work, record)
    sources = [work / arm / 'source' for arm in artifact_pairs.ARMS]
    reactors = []
    builds = []
    for source, saved in zip(sources, record['builds'], strict=True):
        run = source.parent
        rows = projects(source, settings['root_pom_sha256'])
        reactors.append(rows)
        count = artifact_pairs.extraction(source, files, rows)
        repository = run / 'repository'
        artifact_pairs.repository_copy(repository, record['seed'])
        if check_seed(repository, rows, source) != record['seed']['pinned_jars']:
            raise ValueError(f'{line}: 원장 대조 캐시 수 불일치')
        log = run / 'package.log'
        artifact_pairs.separate_file(log)
        text = log.read_bytes().decode()
        options = f'Picked up JAVA_TOOL_OPTIONS: "-Duser.home={run}/home" "-Djava.io.tmpdir={run}/tmp"'
        agents = re.findall(r'^\[INFO\] argLine set to -javaagent:([^=]+)=destfile=(.+)$', text, re.M)
        if (not text.startswith(options + '\n') or not agents
                or any(not agent.startswith(f'{repository}/') or not dest.startswith(f'{source}/')
                       for agent, dest in agents)
                or any(not (run / d).is_dir() or (run / d).is_symlink() for d in ('home', 'tmp'))):
            raise ValueError(f'{line}: 실행별 홈·임시 경로 또는 캐시·출력 경로 불일치')
        jars = selected(rows, None)
        build = repro_profile.toolchain(line, text, saved, jars)
        build.update(artifact_pairs.executions(line, text, rows, source), source_files=count)
        if line == 'line51':
            _dependencies(source, jars)
        builds.append(build)
    result = _compare(*sources, *reactors, verify_outputs=_compiler_outputs)
    passed = all(build['exit'] == 0 for build in builds) and result['expected'] == result['identical']
    if record['passed'] is not passed or any(record[k] != v for k, v in result.items()):
        raise ValueError(f'{line}: 보관한 반복 판정·JAR과 실물 불일치')
    unmatched = {r['gav']: r['status'] for r in result['jars'] if r['status'] != 'identical'}
    return {'line': line, 'comparison': record['comparison'], 'source': record['source'], 'seed': record['seed'],
            'builds': builds, 'passed': passed, 'unmatched': unmatched, **result}


def run(args):
    work = args.work.resolve()
    objects = args.objects.resolve(strict=True)
    repository = args.repository.resolve(strict=True)
    inputs = [objects, repository]
    if args.rebuild_validation:
        inputs.extend([args.rebuild_validation.resolve(strict=True), args.center.resolve(strict=True)])
    if (ROOT / 'build' not in work.parents or
            any(work.is_relative_to(path) or not path.is_dir() for path in inputs)):
        raise ValueError('입력과 분리된 build/ 아래 새 작업 경로와 전용 Maven 캐시가 필요합니다.')
    work.mkdir(parents=True)
    archive = work / 'source.tar'
    identity, files = archive_source(args.line, objects, archive)
    first, second = work / 'a', work / 'b'
    for directory in (first, second):
        extract(archive, directory / 'source', files)
    rows = projects(first / 'source', identity['root_pom_sha256'])
    selected(rows, args.module)
    checked = check_seed(repository, rows, first / 'source')
    seeds = [copy_seed(repository, directory / 'repository') for directory in (first, second)]
    if seeds[0] != seeds[1]:
        raise ValueError('두 Maven 캐시의 초기 파일 불일치')
    supplements = []
    if args.rebuild_validation:
        supplements = [rebuild_validation(directory, args.center, args.rebuild_validation)
                       for directory in (first, second)]
    builds = [package(args.line, directory, args.module) for directory in (first, second)]
    result = compare(args.line, first / 'source', second / 'source', args.module)
    passed = (all(b['exit'] == 0 for b in builds) and builds[0] == builds[1] and
              result['expected'] == result['identical'])
    receipt = {'schema_version': 1, 'comparison': 'independent-builds', 'line': args.line,
               'module': args.module, 'source': identity, 'seed': {**seeds[0], 'pinned_jars': checked},
               'settings_sha256': sha256(SETTINGS), 'outputTimestamp': TIMESTAMP, 'timezone': 'UTC',
               'umask': '022', 'tests': 'skipped', 'builds': builds, 'passed': passed, **result}
    if supplements:
        receipt.update(comparison='derived-validation-builds', validation=supplements,
                       passed=passed and supplements[0] == supplements[1])
    rebuild_report.save(work / 'result.json', receipt)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=TAGS, required=True)
    parser.add_argument('--objects', type=Path, default=ROOT / 'build/phase5/runtime/objects.git')
    parser.add_argument('--repository', type=Path, help='복사할 오프라인 Maven 캐시')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--work', type=Path, help='build/ 아래 새 작업 경로')
    mode.add_argument('--verify-existing', type=Path, help='macOS 전체 원본 반복 빌드 경로(읽기 전용)')
    parser.add_argument('--module', help='단일 기본 JAR의 artifactId (생략 시 전체)')
    parser.add_argument('--rebuild-validation', type=Path, metavar='DEPS',
                        help='4.3.2 파생 실험: 두 트리에서 각각 0.9 Java를 다시 컴파일할 의존성 캐시')
    parser.add_argument('--center', type=Path, default=ROOT / 'build/phase7/center',
                        help='파생 실험용 0.9 소스와 대조용 센터 원본')
    args = parser.parse_args(argv)
    if args.verify_existing and (args.module or args.rebuild_validation or args.repository):
        parser.error('--verify-existing에는 모듈·파생본·입력 캐시를 지정할 수 없습니다.')
    if args.work and not args.repository:
        parser.error('--work에는 --repository가 필요합니다.')
    if args.rebuild_validation and (args.line != 'line43' or args.module is not None):
        parser.error('validation 재컴파일은 4.3.2 전체 파생 빌드 전용입니다.')
    try:
        receipt = verify_existing(args.line, args.verify_existing) if args.verify_existing else run(args)
    except (OSError, ValueError, KeyError, TypeError, csv.Error, ET.ParseError, tarfile.TarError,
            subprocess.SubprocessError, BadZipFile, zlib.error) as exc:
        parser.error(str(exc))
    print(json.dumps({key: value for key, value in receipt.items() if key != 'jars'}, indent=2))
    return int(not receipt['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
