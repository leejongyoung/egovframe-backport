"""Run the same test JDKs as CI, keeping one fresh evidence directory per run."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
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


def run(integrations, offline=False, cache_dir=None):
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        plan = [row for row in csv.DictReader(stream) if row['scope'] != 'excluded']
    cache = Cache.select(cache_dir)
    if offline:
        cache.require_dependencies(plan)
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
    args = parser.parse_args()
    try:
        run(args.integrations, args.offline, args.cache_dir)
    except (ValueError, OSError, ET.ParseError, subprocess.CalledProcessError) as exc:
        sys.exit(f'검증 실행 실패: {exc}')
