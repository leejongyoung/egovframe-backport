"""두 배포판에서 기준 JDK별 Maven 공통 시험과 실제 시험 JVM을 비교합니다."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import mkdtemp

from . import jdks, matrix

PROJECT = jdks.MATRIX.parent
ROOT = PROJECT.parent
BUILD = ROOT / 'build/phase7/23'
PROPERTIES = ('java.vendor', 'java.version', 'java.runtime.version', 'java.vm.vendor', 'java.vm.name',
              'java.vm.version', 'java.home')


def environment(home):
    env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / 'bin') + os.pathsep + os.environ['PATH'],
               MAVEN_SKIP_RC='true')
    for key in ('JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS', 'JDK_JAVAC_OPTIONS',
                'MAVEN_ARGS', 'MAVEN_OPTS', 'JAVACMD'):
        env.pop(key, None)
    return env


def probe(home):
    if not home.is_absolute():
        raise ValueError('--home에는 JAVA_HOME 절대 경로가 필요합니다.')
    home = home.resolve(strict=True)
    env = environment(home)

    def version(executable, *opts):
        return subprocess.run([home / 'bin' / executable, *opts, '-version'], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors='replace', check=True, timeout=15).stdout

    props = {}
    for line in version('java', '-XshowSettings:properties').splitlines():
        key, _, value = line.strip().partition(' = ')
        if key in PROPERTIES:
            props[key] = value
    if any(not props.get(key) for key in PROPERTIES):
        raise ValueError(f'{home}: JVM 속성 누락')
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, required=True, action='append', help='JAVA_HOME 절대 경로 (기준 JDK별 두 번)')
    parser.add_argument('--offline', action='store_true', help='Maven 오프라인 모드')
    parser.add_argument('--repository', type=Path, help='Maven 로컬 저장소')
    args = parser.parse_args(argv)
    try:
        return int(not run(args.home, args.offline, args.repository))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'JDK 배포판 비교 실패: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
