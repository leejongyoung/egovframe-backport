"""두 배포판의 기준 JDK에서 Maven 공통 시험 또는 오프라인 FrameworkTest 결과를 대조합니다."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

from . import classpath_parity, jdks, matrix, sbom, sbom_diff, verification_summary

PROJECT = jdks.MATRIX.parent
ROOT = PROJECT.parent
BUILD = ROOT / 'build/phase7/23'
PARITY_BUILD = ROOT / 'build/phase10/28'
FRAMEWORK = PROJECT / 'src/test/java' / matrix.PACKAGE.replace('.', '/') / 'FrameworkTest.java'
PROPERTIES = ('java.vendor', 'java.version', 'java.runtime.version', 'java.vm.vendor', 'java.vm.name',
              'java.vm.version', 'java.home')


def environment(home):
    env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / 'bin') + os.pathsep + os.environ['PATH'],
               MAVEN_SKIP_RC='true')
    for key in ('JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS', 'JDK_JAVAC_OPTIONS',
                'MAVEN_ARGS', 'MAVEN_OPTS', 'JAVACMD'):
        env.pop(key, None)
    return env


def properties(output):
    props = {}
    for line in output.splitlines():
        key, _, value = line.strip().partition(' = ')
        if key in PROPERTIES:
            if not value or key in props:
                raise ValueError(f'JVM 속성 누락 또는 중복: {key}')
            props[key] = value
    if len(props) != len(PROPERTIES):
        raise ValueError('JVM 속성 누락')
    return props


def probe(home):
    if not home.is_absolute():
        raise ValueError('--home에는 JAVA_HOME 절대 경로가 필요합니다.')
    home = home.resolve(strict=True)
    env = environment(home)

    def version(executable, *opts):
        return subprocess.run([home / 'bin' / executable, *opts, '-version'], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors='replace', check=True, timeout=15).stdout

    props = properties(version('java', '-XshowSettings:properties'))
    major = jdks.major(props['java.version'])
    compiler = jdks.JAVAC.search(version('javac'))
    if not major or not compiler or jdks.major(compiler[1]) != major:
        raise ValueError(f'{home}: java와 javac 주 버전 불일치')
    actual = Path(props['java.home']).resolve()
    if actual != home and not (major == 8 and actual == (home / 'jre').resolve()):
        raise ValueError(f'{home}: java.home 불일치')
    return home, props


def group(installations, majors):
    groups = {major: [] for major in majors}
    for home, props in installations:
        major = jdks.major(props['java.version'])
        if major not in groups:
            raise ValueError(f'기준 JDK가 아닙니다: {major}')
        groups[major].append((home, props))
    for major, pair in groups.items():
        if len(pair) != 2 or len({props['java.vendor'].casefold() for _, props in pair}) != 2:
            raise ValueError(f'JDK {major}: 서로 다른 java.vendor 두 개가 필요합니다.')
    return groups


@dataclass(kw_only=True)
class VendorRun(matrix.Run):
    expected: dict[str, str]

    def runtime(self, suite, root):
        super().runtime(suite, root)
        for key, value in self.expected.items():
            values = [p.get('value') for p in root.findall(f"properties/property[@name='{key}']")]
            if values != [value]:
                self.issues.append(f'{suite}: {key} 누락·중복 또는 지정 JDK와 불일치')


def compare(output, row, attempts):
    lines = [f"## {row['line']} · JDK {row['test_jdk']}", '',
             '| 조합 | java.vendor | Java / 런타임 | VM 공급자 / 이름 / 버전 | 시험 | 실패 | 오류 | 건너뜀 |',
             '| --- | --- | --- | --- | ---: | ---: | ---: | ---: |']
    runs = []
    for folder, expected, status in attempts:
        result = VendorRun(**row, expected=expected)
        result.collect(output, directory=folder / 'target/surefire-reports')
        if status:
            result.issues.append(f'Maven 종료 코드 {status} · maven.log 확인')
        if runs:
            result.compare(runs[0])
        runs.append(result)
        counts = ' | '.join(str(result.counts[key]) if result.suites else '—'
                            for key in ('tests', 'failures', 'errors', 'skipped'))
        vendor, version, runtime, vm_vendor, vm, build, _ = (expected[key] for key in PROPERTIES)
        lines.append(f'| {folder.name} | {vendor} | {version} / {runtime} | {vm_vendor} / {vm} / {build} | {counts} |')
    lines.append('')
    for (folder, _, _), result in zip(attempts, runs):
        lines.extend(f'- `{folder.name}`: {issue}' for issue in result.issues)
    ok = not any(result.issues for result in runs)
    if ok:
        lines.append(f'두 시험 JVM 확인 · 같은 {len(runs[0].tests)}개 시험 모두 통과')
    else:
        lines.extend(['', '**미통과**'])
    return [*lines, ''], ok


def run(homes, offline, repository):
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        plan = [row for row in csv.DictReader(stream) if row['scope'] == 'baseline']
    groups = group(map(probe, homes), (int(row['test_jdk']) for row in plan))
    BUILD.mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix='run-', dir=BUILD))
    print(f'결과: {output.relative_to(ROOT)}', flush=True)
    settings = output / 'settings.xml'
    settings.write_text('<settings/>\n', encoding='utf-8')
    maven = ['mvn', '-B', '-ntp', '-V', '-s', settings, '-gs', settings]
    if offline:
        maven.append('-o')
    if repository:
        maven.append(f'-Dmaven.repo.local={repository.resolve()}')
    lines = ['# 기준 JDK 배포판별 공통 시험', '',
             '버전과 공급자는 지정한 java에서 읽었다. 시험 XML과 일치하지 않으면 미통과다.', '']
    passed = True
    for row in plan:
        profile = row['profile']
        attempts = []
        for index, (home, props) in enumerate(groups[int(row['test_jdk'])], start=1):
            folder = output / f'{profile}-{index}'
            print(f"== {folder.name} · {props['java.vendor']} ==", flush=True)
            folder.mkdir()
            shutil.copyfile(PROJECT / 'pom.xml', folder / 'pom.xml')
            shutil.copytree(PROJECT / 'src', folder / 'src')
            with (folder / 'maven.log').open('wb') as log:
                proc = subprocess.run([*maven, f'-P{profile}', f'-Djvm={home / "bin/java"}', 'test'],
                                      cwd=folder, env=environment(home), stdout=log, stderr=subprocess.STDOUT)
            attempts.append((folder, props, proc.returncode))
        section, ok = compare(output, row, attempts)
        lines.extend(section)
        passed &= ok
    text = '\n'.join(lines)
    (output / 'summary.md').write_text(text, encoding='utf-8', newline='\n')
    print(text)
    return passed


def dependencies(source, run, folder):
    receipts = source / 'sbom'
    if not verification_summary.receipt_row(receipts, run.line)[1]:
        raise ValueError(f'{run.line}: 검증 SBOM·배포 근거·영수증 불일치')
    bom = sbom_diff.load(receipts / f'verification-resolved-{run.line}.cdx.json')
    jars = []

    def isolate(path):
        # 두 공급자가 같은 파일을 읽도록 복사본 자체를 해시한다.
        target = folder / str(len(jars)) / path.name
        target.parent.mkdir()
        shutil.copyfile(path, target)
        jars.append(str(target))
        return sbom.sha256(target)

    data = classpath_parity.snapshot(source / run.directory / classpath_parity.CLASSPATH, [run], isolate)
    inventory = classpath_parity.modules(data)
    if run.servlet_api not in data or not classpath_parity.baseline_matches(inventory, run.line, bom):
        raise ValueError(f'{run.line}: Servlet API 또는 검증 SBOM과 JAR 좌표·SHA-256 불일치')
    framework = inventory.get(('org.springframework', 'spring-core'))
    if not framework:
        raise ValueError(f'{run.line}: spring-core 누락')
    return os.pathsep.join(jars), framework[0], len(jars)


def check_junit(output, expected, line, count):
    if properties(output) != expected:
        raise ValueError('시험 JVM과 지정한 JDK 불일치')
    lines = output.splitlines()
    markers = [s for s in lines if s.startswith('EGOV_TEST_RUNTIME ')]
    if markers != [f"EGOV_TEST_RUNTIME {line} {expected['java.version']}"]:
        raise ValueError('FrameworkTest 실행환경 또는 JVM 버전 불일치')
    # JUnitCore는 @Ignore로 빠진 시험이 있어도 OK를 출력할 수 있다.
    if not count or '.' * count not in lines or not output.rstrip().endswith(f'\nOK ({count} tests)'):
        raise ValueError('FrameworkTest 시험 수 불일치·실패 또는 생략')


def compatibility(home, expected, run, folder, classpath, framework, count):
    folder.mkdir()
    env = environment(home)
    env.update(HOME=str(folder), TMPDIR=str(folder))
    options = [f'-Duser.home={folder}', f'-Djava.io.tmpdir={folder}']

    def execute(tool, *args):
        proc = subprocess.run([home / 'bin' / tool, *args], env=env, cwd=folder, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors='replace', timeout=20)
        if proc.returncode:
            raise ValueError(f"{run.line} · {expected['java.vendor']}: {tool} 종료 코드 {proc.returncode}")
        return proc.stdout

    execute('javac', *('-J' + opt for opt in options), '-encoding', 'UTF-8', '-proc:none',
            '-classpath', classpath, '-d', folder, FRAMEWORK)
    output = execute('java', *options, '-XshowSettings:properties', f'-Degov.line={run.line}',
                     f'-Degov.framework={framework}', '-classpath', str(folder) + os.pathsep + classpath,
                     'org.junit.runner.JUnitCore', matrix.PACKAGE + 'FrameworkTest')
    check_junit(output, expected, run.line, count)
    package = folder / matrix.PACKAGE.replace('.', '/')
    return {p.name: sbom.sha256(p) for p in package.glob('FrameworkTest*.class')}


def class_differences(left, right):
    return sorted(name for name in left.keys() | right.keys() if left.get(name) != right.get(name))


def parity(homes, source):
    plan = [run for run in classpath_parity.plan() if run.scope == 'baseline']
    groups = group(map(probe, homes), (int(run.test_jdk) for run in plan))
    count = len(verification_summary.TEST_METHOD.findall(FRAMEWORK.read_text(encoding='utf-8')))
    PARITY_BUILD.mkdir(parents=True, exist_ok=True)
    passed = True
    for run in plan:
        with TemporaryDirectory(dir=PARITY_BUILD) as temp:
            work = Path(temp)
            classpath, framework, size = dependencies(source, run, work)
            print(f'## {run.line} · JDK {run.test_jdk} · Spring {framework} · 검증 JAR {size}개')
            results = []
            for i, (home, props) in enumerate(groups[int(run.test_jdk)]):
                classes = compatibility(home, props, run, work / f'jdk-{i}', classpath, framework, count)
                results.append(classes)
                print(f"- {props['java.vendor']} · {props['java.runtime.version']} · {count}개 통과 · "
                      f"클래스 {len(classes)}개 · FrameworkTest.class SHA-256 `{classes['FrameworkTest.class']}`")
            changed = class_differences(*results)
            print('미통과: 클래스 목록 또는 SHA-256 불일치 · ' + ', '.join(changed) if changed else '클래스별 SHA-256 일치')
            passed &= not changed
    return passed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, required=True, action='append', help='JAVA_HOME 절대 경로 (기준 JDK별 두 번)')
    parser.add_argument('--parity', type=Path, help='기존 공통 검증 결과 루트로 FrameworkTest만 오프라인 컴파일·실행')
    parser.add_argument('--offline', action='store_true', help='Maven 오프라인 모드')
    parser.add_argument('--repository', type=Path, help='Maven 로컬 저장소')
    args = parser.parse_args(argv)
    if args.parity:
        if args.repository or args.offline:
            parser.error('--parity는 Maven을 실행하지 않습니다. --repository와 --offline을 빼세요.')
        try:
            return int(not parity(args.home, args.parity))
        except ValueError as exc:
            print(f'JDK 배포판 대조 실패: {exc}', file=sys.stderr)
        except (OSError, subprocess.SubprocessError):
            print('검증 입력·JDK 실행 또는 임시 파일 처리 실패', file=sys.stderr)
        return 1
    try:
        return int(not run(args.home, args.offline, args.repository))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'JDK 배포판 비교 실패: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
