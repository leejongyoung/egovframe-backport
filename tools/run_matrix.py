"""Run the same test JDKs as CI, keeping one fresh evidence directory per run."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp

from . import jdks

PROJECT = jdks.MATRIX.parent
ROOT = PROJECT.parent
BUILD = ROOT / 'build' / 'verification'


def run():
    with jdks.MATRIX.open(encoding='utf-8', newline='') as stream:
        plan = [row for row in csv.DictReader(stream) if row['scope'] != 'excluded']
    required = {int(row['test_jdk']) for row in plan}
    homes = {}
    for major, _, path in jdks.discover(required):
        homes.setdefault(major, path)
    if missing := required - homes.keys():
        raise ValueError(f'필요한 JDK 미설치: {sorted(missing)}')

    BUILD.mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix='run-', dir=BUILD))
    print(f'결과: {output.relative_to(ROOT)}', flush=True)
    settings = output / 'settings.xml'
    settings.write_text('<settings/>\n', encoding='utf-8')
    for row in plan:
        profile = row['profile']
        jdk = int(row['test_jdk'])
        home = homes[jdk]
        env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / 'bin') + os.pathsep + os.environ['PATH'])
        if row['scope'] == 'baseline':
            tool = 'maven'
            cmd = ['mvn', '-B', '-ntp', '-s', settings, '-gs', settings, f'-P{profile}',
                   'clean', 'test', 'dependency:build-classpath']
            reports = PROJECT / 'target/surefire-reports'
            classpath = PROJECT / 'target/test-classpath.txt'
        else:
            tool = 'gradle'
            env['GRADLE_USER_HOME'] = str(BUILD / 'gradle')
            cmd = ['gradle', '--no-daemon', f'-Dorg.gradle.java.home={home}', f'-Pline={profile}',
                   'clean', 'test', 'exportClasspath']
            reports = PROJECT / 'build/test-results/test'
            classpath = PROJECT / 'build/test-classpath.txt'
        destination = output / f'{profile}-jdk{jdk}-{tool}'
        print(f'\n== {destination.name} ==', flush=True)
        subprocess.run(cmd, cwd=PROJECT, env=env, check=True)
        destination.mkdir()
        for xml in reports.glob('TEST-*.xml'):
            shutil.copyfile(xml, destination / xml.name)
        shutil.copyfile(classpath, destination / classpath.name)
        if tool == 'maven':
            subprocess.run([sys.executable, '-m', 'tools.sbom', '--resolved', classpath,
                            '--repository', Path.home() / '.m2/repository', '--line', row['line'],
                            '--output', output / 'sbom'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'tools.matrix', '--input', output,
                    '--output', output / 'matrix.md'], cwd=ROOT, check=True)
    print(f'검증 보고서: {(output / "matrix.md").relative_to(ROOT)}')


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        run()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f'검증 실행 실패: {exc}')
