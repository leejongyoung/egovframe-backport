"""같은 로그인·세션 시험을 공개 Boot 기준판과 전환 후보에서 실행한다."""

import argparse
import json
import os
from pathlib import Path
import shutil
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

from tools import upgrade_compatibility as upgrade
from verification.maven.run import session
from verification.transition.run import ROOT, trial
from verification.transition.starters.run import inventory

BASE = ROOT.parents[1] / 'build/phase12/30'
VERSIONS = {'baseline': '3.5.16', 'candidate': '4.1.4'}


def evidence(dest, boot, expected, read):
    gav = upgrade.BOOT, 'spring-boot-dependencies', boot
    managed = upgrade.managed(read(gav, '.pom'), gav)
    framework = managed[upgrade.BOMS['Spring Framework']]
    security = managed[upgrade.BOMS['Spring Security']]
    runtime = f'auth-runtime boot={boot} framework={framework} security={security}'
    with (dest / 'auth.log').open(encoding='utf-8', errors='replace') as log:
        if [line.rstrip() for line in log if line.startswith('auth-runtime ')] != [runtime]:
            raise ValueError(f'{boot}: 실제 기동 버전과 공개 Boot BOM 불일치')

    seen = set()
    for xml in (dest / 'auth/target/surefire-reports').glob('TEST-*.xml'):
        suite = ET.parse(xml)
        versions = suite.findall("properties/property[@name='boot.version']")
        if [prop.get('value') for prop in versions] != [boot]:
            raise ValueError(f'{boot}: XML의 Boot 버전 불일치')
        for case in suite.iterfind('testcase'):
            item = case.get('classname'), case.get('name').removesuffix('()')
            if item in seen or item not in expected:
                raise ValueError(f'{boot}: 시험 중복 또는 다른 사례 혼입')
            seen.add(item)
    if seen != expected:
        raise ValueError(f'{boot}: 세션 시험 {len(expected - seen)}건 누락')
    return {'framework': framework, 'security': security, 'cases': sorted(f'{c}#{m}' for c, m in seen)}


def run(args):
    mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    jdk = Path(os.environ['JAVA_HOME']).resolve(strict=True)
    expected = inventory(ROOT / 'auth/src/test/java')
    BASE.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=BASE, prefix='run-'))
    print(work, flush=True)
    report = []
    with session(BASE, 'public', jdk) as (env, repo):
        env.pop('MAVEN_BASEDIR')
        read = upgrade.reader([repo], False)
        for phase, boot in VERSIONS.items():
            dest = work / boot
            dest.mkdir()
            shutil.copyfile(ROOT / 'pom.xml', dest / 'pom.xml')
            row = trial(mvn, repo, env, work, 'auth', boot, not args.online)
            row['phase'] = phase
            if row['passed']:
                row.update(evidence(dest, boot, expected, read))
            report.append(row)
            print(json.dumps(row), flush=True)
    (work / 'results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return int(not all(row['passed'] for row in report))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True, help='검증한 Maven 3.9.16 홈')
    parser.add_argument('--online', action='store_true', help='최초 실행 시 공개 Maven 의존성 조회 허용')
    try:
        return run(parser.parse_args())
    except (KeyError, OSError, ValueError, ET.ParseError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
