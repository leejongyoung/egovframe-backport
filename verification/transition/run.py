"""동일한 소비자 소스를 공개 Boot BOM별로 별도 빌드하고 실제 시험 결과를 집계한다."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

from tools import reactor51, upgrade_compatibility as upgrade
from verification.maven.run import check_versions, session

ROOT = Path(__file__).resolve().parent
CONSUMERS = ('consumer', 'jdbc', 'access', 'auth', 'messaging')


def results(path):
    counts = Counter(dict.fromkeys(reactor51.FIELDS, 0))
    for xml in sorted(path.glob('TEST-*.xml')):
        counts.update(reactor51.suite_counts(xml, []))
    return dict(counts)


def trial(mvn, repo, env, work, module, version, offline):
    source = work / version / module
    shutil.copytree(ROOT / module, source, ignore=shutil.ignore_patterns('target', '__pycache__'))
    log = source.parent / (module + '.log')
    settings = mvn.parents[1] / 'conf/settings.xml'
    command = [mvn, '-B', '-ntp', '-V', '-s', settings, '-gs', settings, '-Dstyle.color=never',
               f'-Dmaven.repo.local={repo}', f'-Dboot.version={version}']
    if offline:
        command.append('-o')
    with log.open('xb') as stream:
        status = subprocess.run([*command, 'clean', 'test'], cwd=source, env=env, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT).returncode
    with log.open(encoding='utf-8', errors='replace') as stream:
        check_versions(stream.read(2048), 'line51')
    counts = results(source / 'target/surefire-reports')
    passed = status == 0 and counts['tests'] > 0 and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
    return {'consumer': module, 'boot': version, 'exit': status, 'counts': counts, 'passed': passed}


def run(args):
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    base = ROOT.parents[1] / 'build/phase11/transition'
    base.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=base, prefix='run-'))
    print(work, flush=True)
    report = []
    with session(base, 'public', jdk) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        for version in args.boot or upgrade.TARGETS:
            dest = work / version
            dest.mkdir()
            shutil.copyfile(ROOT / 'pom.xml', dest / 'pom.xml')
            for module in args.consumer or CONSUMERS:
                row = trial(mvn, repo, env, work, module, version, not args.online)
                report.append(row)
                print(json.dumps(row), flush=True)
            read = upgrade.reader([repo], False)
            gav = (upgrade.BOOT, 'spring-boot-dependencies', version)
            managed = upgrade.managed(read(gav, '.pom'), gav)
            for key in upgrade.BOMS.values():
                read((*key, managed[key]), '.pom')
    (work / 'results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return int(not all(row['passed'] for row in report))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True, help='검증한 Maven 3.9.16 홈')
    parser.add_argument('--online', action='store_true', help='공개 Maven 의존성 조회 허용')
    parser.add_argument('--boot', choices=upgrade.TARGETS, nargs='+')
    parser.add_argument('--consumer', choices=CONSUMERS, nargs='+')
    args = parser.parse_args()
    for values in (args.boot, args.consumer):
        if values and len(set(values)) != len(values):
            parser.error('중복된 조합은 실행하지 않습니다.')
    try:
        return run(args)
    except (OSError, KeyError, ValueError, ET.ParseError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
