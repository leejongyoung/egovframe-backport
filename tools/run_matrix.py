"""Run the same test JDKs as CI, keeping one fresh evidence directory per run."""

import argparse
import csv
import os
import shutil
import stat
import subprocess
import sys
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from xml.etree import ElementTree as ET

from . import jdks, provenance, sbom

PROJECT = jdks.MATRIX.parent
ROOT = PROJECT.parent
BUILD = ROOT / 'build' / 'verification'
GRADLE_HOME = BUILD / 'gradle'
INTEGRATIONS = ('tomcat', 'database', 'sample')
CACHE_COLUMNS = ['tool', 'path', 'bytes', 'sha256']


def cache_files(directory):
    # Unlike a recursive glob, fail on unreadable subdirectories and links.
    for path in sorted(directory.iterdir(), key=lambda p: p.name):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode) and not path.is_junction():
            yield from cache_files(path)
        elif stat.S_ISREG(info.st_mode):
            yield path, info.st_size
        else:
            raise ValueError(f'캐시 링크 또는 특수 파일: {path.name}')


@dataclass(frozen=True)
class Cache:
    repository: Path
    gradle: Path
    samples: Path

    @classmethod
    def select(cls, directory):
        if directory is None:
            return cls(Path.home() / '.m2/repository', GRADLE_HOME, PROJECT / 'sample/target')
        root = directory.resolve()
        return cls(root / 'repository', root / 'gradle', root / 'samples')

    def require_dependencies(self, plan):
        # Probe one mandatory coordinate per profile and tool, not the whole
        # repository. The offline resolvers still check the full dependency graph.
        modules = self.gradle / 'caches/modules-2'
        seen = set()
        for row in plan:
            key = row['scope'], row['servlet_api']
            if key in seen:
                continue
            seen.add(key)
            group, name, version = row['servlet_api'].split(':')
            jar = f'{name}-{version}.jar'
            if row['scope'] == 'baseline':
                if not self.repository.joinpath(*group.split('.'), name, version, jar).is_file():
                    raise ValueError(f'{row["profile"]}: Maven 캐시 누락: {jar}')
            else:
                folder = modules / 'files-2.1' / group / name / version
                if not any(path.is_file() for path in folder.glob(f'*/{jar}')):
                    raise ValueError(f'{row["profile"]}: Gradle 캐시 누락: {jar}')
        if any(scope == 'exploratory' for scope, _ in seen):
            if not any(path.is_file() for path in modules.glob('metadata-*/module-metadata.bin')):
                raise ValueError('Gradle 캐시 메타데이터 누락')

    def inventory(self):
        modules = self.gradle / 'caches/modules-2'
        for folder in (self.repository, self.gradle, modules.parent, modules):
            if folder.is_symlink() or folder.is_junction():
                raise ValueError(f'캐시 링크: {folder.name}')
        for tool, root in (('maven', self.repository), ('gradle', modules)):
            for path, size in cache_files(root):
                relative = path.relative_to(root).as_posix()
                if tool == 'gradle' and relative in ('modules-2.lock', 'gc.properties'):
                    continue
                yield [tool, relative, str(size), sbom.sha256(path)]

    def record(self, destination):
        path = destination.parent.resolve() / destination.name
        if any(path.is_relative_to(root.resolve()) for root in (self.repository, self.gradle, self.samples)):
            raise ValueError('캐시 목록은 캐시 밖에 저장하세요.')
        if path.exists():
            raise FileExistsError(f'기존 캐시 목록을 덮어쓸 수 없습니다: {path.name}')
        path.parent.mkdir(parents=True, exist_ok=True)
        counts = Counter()
        with TemporaryDirectory(dir=path.parent) as staging:
            candidate = Path(staging) / 'inventory.csv'
            with candidate.open('x', encoding='utf-8', newline='') as stream:
                writer = csv.writer(stream, lineterminator='\n')
                writer.writerow(CACHE_COLUMNS)
                for row in self.inventory():
                    writer.writerow(row)
                    counts[row[0]] += 1
            # Publish only complete inventories, without replacing a concurrent writer.
            os.link(candidate, path)
        return counts

    def verify(self, source):
        # Compare in canonical order. Never use paths from the ledger for filesystem access.
        counts = Counter()
        with source.open(encoding='utf-8', newline='') as stream:
            reader = csv.reader(stream, strict=True)
            if next(reader, None) != CACHE_COLUMNS:
                raise ValueError('캐시 목록 헤더 오류')
            for current in self.inventory():
                expected = next(reader, None)
                if expected != current:
                    if expected is None or expected[:2] != current[:2]:
                        raise ValueError(f'캐시 파일 누락·추가 또는 순서 변경: {expected and expected[:2]!r} → {current[:2]!r}')
                    raise ValueError(f'{current[0]} {current[1]}: 캐시 크기 또는 SHA-256 불일치')
                counts[current[0]] += 1
            if (extra := next(reader, None)) is not None:
                raise ValueError(f'캐시 파일 누락 또는 목록 초과: {extra[:2]!r}')
        return counts


def copy_results(reports, destination):
    destination.mkdir()
    for xml in reports.glob('TEST-*.xml'):
        shutil.copyfile(xml, destination / xml.name)
    if not any(destination.iterdir()):
        raise ValueError(f'{destination.name}: 새 시험 XML 누락')


def prepare_project(source, work, integrations):
    # Only inputs enter this run. In particular, sample's target also contains old test results.
    for name in ('', *INTEGRATIONS) if integrations else ('',):
        project = work / name
        project.mkdir(exist_ok=True)
        shutil.copyfile(source / name / 'pom.xml', project / 'pom.xml')
        shutil.copytree(source / name / 'src', project / 'src')
    for name in ('build.gradle', 'settings.gradle'):
        shutil.copyfile(source / name, work / name)


def copy_samples(project, source, destination, plan):
    pom = ET.parse(project / 'sample/pom.xml')
    ns = {'': 'http://maven.apache.org/POM/4.0.0'}
    for row in plan:
        if row['scope'] != 'baseline':
            continue
        profile = row['profile']
        properties = pom.find(f'profiles/profile[id="{profile}"]/properties', ns)
        if properties is None:
            raise ValueError(f'{profile}: 공식 예제 프로필 누락')
        filename = properties.findtext('sample.file', '', ns)
        if not filename.endswith('.java') or Path(filename).name != filename:
            raise ValueError(f'{profile}: 공식 예제 파일명 오류')
        relative = Path(profile) / f'{filename}.download'
        if not (source / relative).is_file():
            raise ValueError(f'{profile}: 공식 예제 캐시 누락. 온라인에서 --integrations를 먼저 실행하세요.')
        cached = destination / relative
        cached.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=cached.parent) as staging:
            candidate = Path(staging) / cached.name
            shutil.copyfile(source / relative, candidate)
            if sbom.sha256(candidate) != properties.findtext('sample.sha256', '', ns):
                raise ValueError(f'{profile}: 공식 예제 캐시 SHA-256 불일치')
            candidate.replace(cached)


def run(integrations, offline=False, cache_dir=None, *, record_cache=None, verify_cache=None):
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        plan = [row for row in csv.DictReader(stream) if row['scope'] != 'excluded']
    cache = Cache.select(cache_dir)
    if offline or record_cache or verify_cache:
        cache.require_dependencies(plan)
    if record_cache:
        if cache_dir and record_cache.resolve().is_relative_to(cache_dir.resolve()):
            raise ValueError('캐시 목록은 --cache-dir 밖에 저장하세요.')
        counts = cache.record(record_cache)
        print(f'캐시 목록 저장: Maven {counts["maven"]}, Gradle {counts["gradle"]}')
        return
    if verify_cache:
        counts = cache.verify(verify_cache)
        print(f'캐시 목록 일치: Maven {counts["maven"]}, Gradle {counts["gradle"]}')
        if not offline:
            return
    required = {int(row['test_jdk']) for row in plan}
    homes = {}
    for major, _, path in jdks.discover(required):
        homes.setdefault(major, path)
    if missing := required - homes.keys():
        raise ValueError(f'필요한 JDK 미설치: {sorted(missing)}')

    BUILD.mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix='run-', dir=BUILD))
    print(f'결과: {output.relative_to(ROOT)}', flush=True)
    isolated = offline or cache_dir is not None
    with TemporaryDirectory(dir=output) if isolated else nullcontext() as folder:
        project = Path(folder) if isolated else PROJECT
        if isolated:
            prepare_project(PROJECT, project, integrations)
        if offline and integrations:
            copy_samples(project, cache.samples, project / 'sample/target', plan)
        execute(plan, homes, project, output, integrations, offline, cache)
        if integrations and cache_dir is not None and not offline:
            copy_samples(project, project / 'sample/target', cache.samples, plan)
    module, filename = ('tools.verification_summary', 'summary.md') if integrations else ('tools.matrix', 'matrix.md')
    subprocess.run([sys.executable, '-m', module, '--input', output,
                    '--output', output / filename], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'tools.classpath_parity', '--input', output], cwd=ROOT, check=True)
    print(f'검증 보고서: {(output / filename).relative_to(ROOT)}')


def execute(plan, homes, project, output, integrations, offline, cache):
    environment = os.environ
    if offline:
        print('오프라인: Maven·Gradle 의존성 캐시만 사용하고 시험은 다시 실행합니다.', flush=True)
    if project != PROJECT:
        # Do not inherit injected goals, init options or test-JDK overrides.
        environment = {key: os.environ[key] for key in ('HOME', 'USERPROFILE', 'SYSTEMROOT', 'WINDIR', 'COMSPEC',
                                                        'PATHEXT', 'TEMP', 'TMP', 'TMPDIR', 'LANG', 'LC_ALL')
                       if key in os.environ}
        environment['MAVEN_SKIP_RC'] = '1'
    settings = output / 'settings.xml'
    settings.write_text('<settings/>\n', encoding='utf-8')
    for row in plan:
        profile = row['profile']
        jdk = int(row['test_jdk'])
        home = homes[jdk]
        env = dict(environment, JAVA_HOME=str(home), PATH=str(home / 'bin') + os.pathsep + os.environ['PATH'])
        if row['scope'] == 'baseline':
            tool = 'maven'
            maven = ['mvn', '-B', '-ntp', '-s', settings, '-gs', settings, f'-P{profile}']
            if offline:
                maven.append('-o')
            if project != PROJECT:
                maven.append(f'-Dmaven.repo.local={cache.repository}')
            cmd = [*maven, 'clean', 'test', 'dependency:build-classpath']
            reports = project / 'target/surefire-reports'
            classpath = project / 'target/test-classpath.txt'
        else:
            tool = 'gradle'
            env['GRADLE_USER_HOME'] = str(cache.gradle)
            cmd = ['gradle', '--no-daemon', '--no-build-cache', f'-Dorg.gradle.java.home={home}', f'-Pline={profile}']
            if offline:
                env['GRADLE_USER_HOME'] = str(project / 'gradle-home')
                env['GRADLE_RO_DEP_CACHE'] = str(cache.gradle / 'caches')
                cmd.extend(['--offline', '-Porg.gradle.java.installations.auto-download=false'])
            cmd.extend(['clean', 'test', 'exportClasspath'])
            reports = project / 'build/test-results/test'
            classpath = project / 'build/test-classpath.txt'
        destination = output / f'{profile}-jdk{jdk}-{tool}'
        print(f'\n== {destination.name} ==', flush=True)
        subprocess.run(cmd, cwd=project, env=env, check=True)
        copy_results(reports, destination)
        shutil.copyfile(classpath, destination / classpath.name)
        if tool == 'maven':
            line = row['line']
            folder = output / 'sbom'
            source = folder / f'verification-resolved-{line}.cdx.json'
            sbom.save(folder, source.name, sbom.resolved(line, classpath, cache.repository))
            provenance.save(folder / f'receipt-{line}.json', provenance.receipt(ROOT, line, source))
            if integrations:
                for name in INTEGRATIONS:
                    target = Path('target') / profile if name == 'sample' else Path('target')
                    print(f'\n== {name}-{profile} ==', flush=True)
                    # In a fresh sample project clean would remove the only offline input.
                    goals = ['test'] if offline and name == 'sample' else ['clean', 'test']
                    subprocess.run([*maven, *goals], cwd=project / name, env=env, check=True)
                    copy_results(project / name / target / 'surefire-reports', output / f'{name}-{profile}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--integrations', action='store_true', help='기준 JVM에서 Tomcat·DB·예제도 실행하고 통합 보고서 생성')
    parser.add_argument('--offline', action='store_true', help='로컬 캐시로만 의존성과 예제 원본을 준비하고 시험은 다시 실행')
    parser.add_argument('--cache-dir', type=Path, help='Maven·Gradle·예제 전용 캐시 루트 (온라인 준비와 오프라인 재실행에 동일하게 지정)')
    ledger = parser.add_mutually_exclusive_group()
    ledger.add_argument('--record-cache', type=Path, help='시험 없이 Maven·Gradle 캐시 SHA-256 목록을 새 CSV에 저장')
    ledger.add_argument('--verify-cache', type=Path, help='캐시 목록만 대조 (--offline을 함께 주면 일치 후 시험 실행)')
    args = parser.parse_args()
    if args.record_cache and (args.offline or args.integrations):
        parser.error('--record-cache는 시험 실행과 함께 사용할 수 없습니다.')
    if args.verify_cache and args.integrations and not args.offline:
        parser.error('--verify-cache와 --integrations를 함께 쓰려면 --offline이 필요합니다.')
    try:
        run(args.integrations, args.offline, args.cache_dir, record_cache=args.record_cache, verify_cache=args.verify_cache)
    except (ValueError, OSError, csv.Error, ET.ParseError, subprocess.CalledProcessError) as exc:
        sys.exit(f'검증 실행 실패: {exc}')
