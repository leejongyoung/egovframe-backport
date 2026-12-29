"""4.3.2의 JVM 교체·재컴파일과 공개판 Spring Core 교체를 분리한다. Java 8 차단도 미통과(1)다."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, mkdtemp
from zipfile import ZipFile

from tools import classpath_parity, jdk_vendors, jdks, matrix, sbom, verification_summary
from tools import upgrade_compatibility as upgrade

SOURCE = Path(__file__).with_name('VisitChoices.java')
BUILD = jdk_vendors.ROOT / 'build/phase11/25'
EXPECTED = {'original': '[월, 수, 월]', 'edited': '[수, 월, 금]', 'first': '수'}


def installations():
    found = {}
    for major, _, home in jdks.discover({8, 17}):
        if major not in found:
            found[major] = jdk_vendors.probe(home)
        if len(found) == 2:
            return found
    raise ValueError('JDK 8과 17이 모두 필요합니다.')


def major(header, expected):
    if len(header) != 8 or header[:4] != b'\xca\xfe\xba\xbe' or int.from_bytes(header[6:], 'big') != expected:
        raise ValueError(f'class 주 버전 불일치: {header.hex()} (기대 {expected})')
    return expected


def core_info(jar, version, expected):
    with ZipFile(jar) as archive, archive.open('org/springframework/util/StringUtils.class') as stream:
        return {'spring': version, 'sha256': sbom.sha256(jar), 'major': major(stream.read(8), expected)}


def target(read, boot, folder):
    gav = upgrade.BOOT, 'spring-boot-dependencies', boot
    key = upgrade.BOMS['Spring Framework']
    bom = *key, upgrade.managed(read(gav, '.pom'), gav)[key]
    core = 'org.springframework', 'spring-core'
    version = upgrade.managed(read(bom, '.pom'), bom)[core]
    jar = folder / f'spring-core-{version}.jar'
    jar.write_bytes(read((*core, version), '.jar'))
    return str(jar), core_info(jar, version, 61)


class Experiment:
    def __init__(self, work, temp):
        self.work = work
        self.temp = temp
        self.jdks = installations()
        self.count = len(verification_summary.TEST_METHOD.findall(jdk_vendors.FRAMEWORK.read_text(encoding='utf-8')))
        self.builds = {}
        self.runs = []

    def execute(self, jdk, label, tool, *args):
        home, _ = self.jdks[jdk]
        folder = self.temp / label
        folder.mkdir()
        env = {k: os.environ[k] for k in ('SystemRoot', 'LANG', 'LC_ALL') if k in os.environ}
        env.update(JAVA_HOME=str(home), HOME=str(folder), TMPDIR=str(folder), TEMP=str(folder), TMP=str(folder))
        prefix = '-J' if tool == 'javac' else ''
        opts = [prefix + '-D' + item for item in (f'user.home={folder}', f'java.io.tmpdir={folder}', 'file.encoding=UTF-8')]
        proc = subprocess.run([home / 'bin' / tool, *opts, *args], cwd=folder, env=env, timeout=20,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (self.work / (label + '.log')).write_bytes(proc.stdout)
        return proc.returncode, proc.stdout.decode('utf-8', errors='replace')

    def compile(self, graph, cp, jdk, release):
        label = f'{graph}-javac{jdk}-target{release}'
        folder = self.work / label
        folder.mkdir()
        flags = ['--release', str(release)] if jdk == 17 else ['-source', '8', '-target', '8']
        sources = [SOURCE, jdk_vendors.FRAMEWORK] if graph == '4.3.2' else [SOURCE]
        code, log = self.execute(jdk, label, 'javac', *flags, '-encoding', 'UTF-8', '-proc:none',
                                 '-XDrawDiagnostics', '-classpath', cp, '-d', folder, *sources)
        self.builds[label] = row = {'graph': graph, 'javac': jdk, 'flags': flags, 'exit': code}
        if code:
            if not (jdk == 8 and graph in upgrade.TARGETS and code == 1 and
                    'compiler.misc.wrong.version: 61, 0, 52, 0' in log and 'spring-core-' in log):
                raise ValueError(f'{label}.log: 컴파일 실패')
            row['failure'] = 'class version 61 > 52'
            return None
        row['classes'] = classes = {}
        for path in folder.rglob('*.class'):
            with path.open('rb') as stream:
                classes[path.name] = {'major': major(stream.read(8), release + 44), 'sha256': sbom.sha256(path)}
        if 'VisitChoices.class' not in classes:
            raise ValueError(f'{label}: 소비자 클래스 누락')
        return label

    def run(self, build, graph, cp, version, jdk):
        label = f'{build}-on-{graph}-java{jdk}'
        _, expected = self.jdks[jdk]
        options = ['-XshowSettings:properties', '-classpath', str(self.work / build) + os.pathsep + cp]
        code, log = self.execute(jdk, label, 'java', *options, matrix.PACKAGE + 'VisitChoices', ' 월, ,수,, 월 ')
        row = {'build': build, 'graph': graph, 'java': jdk, 'exit': code}
        self.runs.append(row)
        if jdk_vendors.properties(log) != expected:
            raise ValueError(f'{label}: JVM 불일치')
        if code:
            if not (jdk == 8 and graph in upgrade.TARGETS and code == 1 and 'UnsupportedClassVersionError' in log
                    and 'org/springframework/util/' in log.replace('.', '/') and '61.0' in log):
                raise ValueError(f'{label}.log: 실행 실패')
            row['failure'] = 'UnsupportedClassVersionError'
            return
        observed = [line for line in log.splitlines() if line.startswith(('spring=', 'original=', 'edited=', 'first='))]
        if observed != [f'{key}={value}' for key, value in {'spring': version, **EXPECTED}.items()]:
            raise ValueError(f'{label}: 신청서 처리 결과 또는 로드한 버전 불일치: {observed}')
        row['observed'] = dict(line.split('=', 1) for line in observed)
        if graph == '4.3.2':
            status, junit = self.execute(jdk, label + '-junit', 'java', *options, '-Degov.line=4.3.2',
                                         f'-Degov.framework={version}', 'org.junit.runner.JUnitCore',
                                         matrix.PACKAGE + 'FrameworkTest')
            if status:
                raise ValueError(f'{label}-junit.log: FrameworkTest 실패')
            jdk_vendors.check_junit(junit, expected, graph, self.count)
            row['framework_tests'] = self.count

    def compare(self, parity, repository):
        line = '4.3.2'
        plan, = [run for run in classpath_parity.plan() if run.line == line and run.scope == 'baseline']
        cp, version, size = jdk_vendors.dependencies(parity, plan, self.temp)
        core, = [Path(p) for p in cp.split(os.pathsep) if Path(p).name == f'spring-core-{version}.jar']
        graphs = {line: {**core_info(core, version, 52), 'jars': size}}
        original = self.compile(line, cp, 8, 8)
        for build in (original, self.compile(line, cp, 17, 8)):
            for jdk in (8, 17):
                self.run(build, line, cp, version, jdk)
        self.run(self.compile(line, cp, 17, 17), line, cp, version, 17)

        # 기존 52 바이트코드를 그대로 실행한 뒤, 같은 소스를 대상 JAR에 맞춰 다시 컴파일한다.
        read = upgrade.reader([repository], False)
        for boot in upgrade.TARGETS:
            cp, graphs[boot] = target(read, boot, self.temp)
            version = graphs[boot]['spring']
            for jdk in (8, 17):
                self.run(original, boot, cp, version, jdk)
            native = self.compile(boot, cp, 8, 8)
            if native:
                self.run(native, boot, cp, version, 8)
            for release in (8, 17):
                build = self.compile(boot, cp, 17, release)
                if release == 8:
                    self.run(build, boot, cp, version, 8)
                self.run(build, boot, cp, version, 17)

        jdks_used = {jdk: {k: v for k, v in props.items() if k != 'java.home'}
                     for jdk, (_, props) in self.jdks.items()}
        report = {'jdks': jdks_used, 'graphs': graphs, 'builds': self.builds, 'expected': EXPECTED, 'runs': self.runs}
        (self.work / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        failures = sum(bool(row['exit']) for row in self.builds.values())
        errors = sum(bool(row['exit']) for row in self.runs)
        print(f'컴파일 {len(self.builds)}건 중 실패 {failures}건 · 실행 {len(self.runs)}건 중 실패 {errors}건 · HOLD')
        return int(bool(failures or errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--parity', type=Path, required=True, help='4.3.2 기준 Maven 클래스 경로와 SBOM이 있는 공통 시험 루트')
    parser.add_argument('--repository', type=Path, required=True, help='공개 Boot·Framework BOM과 spring-core가 있는 읽기 전용 캐시')
    args = parser.parse_args()
    try:
        BUILD.mkdir(parents=True, exist_ok=True)
        work = Path(mkdtemp(dir=BUILD, prefix='run-'))
        print(work, flush=True)
        with TemporaryDirectory(dir=work) as temp:
            return Experiment(work, Path(temp)).compare(args.parity, args.repository)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
