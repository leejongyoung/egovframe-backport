"""Run the same test JDKs as CI, keeping one fresh evidence directory per run."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp

from . import jdks, provenance, sbom

PROJECT = jdks.MATRIX.parent
ROOT = PROJECT.parent
BUILD = ROOT / 'build' / 'verification'


def copy_results(reports, destination):
    destination.mkdir()
    for xml in reports.glob('TEST-*.xml'):
        shutil.copyfile(xml, destination / xml.name)


def run(integrations):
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
            maven = ['mvn', '-B', '-ntp', '-s', settings, '-gs', settings, f'-P{profile}', 'clean', 'test']
            cmd = [*maven, 'dependency:build-classpath']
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
        copy_results(reports, destination)
        shutil.copyfile(classpath, destination / classpath.name)
        if tool == 'maven':
            line = row['line']
            folder = output / 'sbom'
            source = folder / f'verification-resolved-{line}.cdx.json'
            sbom.save(folder, source.name, sbom.resolved(line, classpath, Path.home() / '.m2/repository'))
            provenance.save(folder / f'receipt-{line}.json', provenance.receipt(ROOT, line, source))
            if integrations:
                for project in ('tomcat', 'database', 'sample'):
                    target = Path('target') / profile if project == 'sample' else Path('target')
                    print(f'\n== {project}-{profile} ==', flush=True)
                    subprocess.run(maven, cwd=PROJECT / project, env=env, check=True)
                    copy_results(PROJECT / project / target / 'surefire-reports', output / f'{project}-{profile}')
    module, filename = ('tools.verification_summary', 'summary.md') if integrations else ('tools.matrix', 'matrix.md')
    subprocess.run([sys.executable, '-m', module, '--input', output,
                    '--output', output / filename], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-m', 'tools.classpath_parity', '--input', output], cwd=ROOT, check=True)
    print(f'검증 보고서: {(output / filename).relative_to(ROOT)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--integrations', action='store_true', help='기준 JVM에서 Tomcat·DB·예제도 실행하고 통합 보고서 생성')
    args = parser.parse_args()
    try:
        run(args.integrations)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f'검증 실행 실패: {exc}')
