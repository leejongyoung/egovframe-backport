"""공개 Boot BOM 한 개로 WAR를 만들고 내장 Tomcat에서 HTTP 응답을 검사한다."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

from tools import upgrade_compatibility as upgrade
from verification.maven.run import check_versions, session
from verification.transition.run import results

ROOT = Path(__file__).resolve().parent
REQUIRED = {'packagedServletMatchesBuild', 'packagedServletRespondsOnLoopback',
            'redeployStartsWithFreshSessions'}


def run(args):
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    settings = mvn.parents[1] / 'conf/settings.xml'
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    base = ROOT.parents[2] / 'build/phase12/33'
    base.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=base, prefix=args.boot + '-'))
    print(work, flush=True)
    shutil.copyfile(ROOT.parent / 'pom.xml', work / 'pom.xml')
    module = work / 'war'
    shutil.copytree(ROOT / 'src', module / 'src')
    shutil.copyfile(ROOT / 'pom.xml', module / 'pom.xml')
    with session(base, 'public', jdk) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        command = [mvn, '-B', '-ntp', '-s', settings, '-gs', settings, '-Dstyle.color=never',
                   f'-Dmaven.repo.local={repo}', f'-Dboot.version={args.boot}',
                   f'-Dwar.previewSeconds={args.preview_seconds}']
        if not args.online:
            command.append('-o')
        version = subprocess.run([*command, '--version'], cwd=module, env=env, check=True,
                                 stdout=subprocess.PIPE, text=True, encoding='utf-8')
        check_versions(version.stdout, 'line51')
        status = subprocess.run([*command, '-V', 'clean', 'verify'], cwd=module, env=env,
                                stdin=subprocess.DEVNULL).returncode
        if status:
            return 1
        upgrade.reader([repo], False)((upgrade.BOOT, 'spring-boot-dependencies', args.boot), '.pom')
    reports = module / 'target/surefire-reports'
    counts = results(reports)
    print(args.boot, counts)
    suite = ET.parse(reports / 'TEST-org.egovframe.backport.WarTest.xml')
    methods = {case.attrib['name'].split('(')[0] for case in suite.iterfind('testcase')}
    if missing := REQUIRED - methods:
        raise ValueError(f'WAR 필수 시험 누락: {sorted(missing)}')
    return int(any(counts[key] for key in ('failures', 'errors', 'skipped')))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True, help='검증한 Maven 3.9.16 홈')
    parser.add_argument('--boot', choices=upgrade.TARGETS, default='4.1.4')
    parser.add_argument('--online', action='store_true', help='공개 의존성 조회 허용')
    parser.add_argument('--preview-seconds', type=int, default=0, help='HTTP 확인 후 브라우저 접속 시간(0~300초)')
    args = parser.parse_args()
    if not 0 <= args.preview_seconds <= 300:
        parser.error('--preview-seconds는 0~300 사이로 지정하세요.')
    try:
        return run(args)
    except (OSError, KeyError, ValueError, ET.ParseError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
