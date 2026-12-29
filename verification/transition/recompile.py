"""기존 5개 시험 클래스의 공개판 컴파일과 API 이행 후 동일 메서드 실행을 분리한다."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

from tools import upgrade_compatibility as upgrade, verification_summary
from verification.maven.run import check_versions, session
from .run import ROOT, results


def prepare(folder, version, versions):
    project = verification_summary.PROJECT
    shutil.copytree(project / 'src', folder / 'src')
    ns = '{http://maven.apache.org/POM/4.0.0}'
    ET.register_namespace('', ns[1:-1])
    pom = ET.parse(project / 'pom.xml').getroot()
    # 공개판 전용 사본: 센터 프로필·저장소·프로필 강제 조건은 가져오지 않는다.
    for name in ('profiles', 'repositories'):
        pom.remove(pom.find(ns + name))
    plugins = pom.find(f'{ns}build/{ns}plugins')
    plugins.remove(next(p for p in plugins if p.findtext(ns + 'artifactId') == 'maven-enforcer-plugin'))
    properties = pom.find(ns + 'properties')
    for key, value in {'maven.compiler.release': '17', 'servlet.group': 'jakarta.servlet', 'servlet.version': '6.1.0',
                       'egov.line': version, **versions}.items():
        ET.SubElement(properties, ns + key).text = value
    management = pom.find(f'{ns}dependencyManagement/{ns}dependencies')
    management.clear()
    bom = ET.SubElement(management, ns + 'dependency')
    for key, value in {'groupId': upgrade.BOOT, 'artifactId': 'spring-boot-dependencies', 'version': version,
                       'type': 'pom', 'scope': 'import'}.items():
        ET.SubElement(bom, ns + key).text = value
    ET.ElementTree(pom).write(folder / 'pom.xml', encoding='utf-8', xml_declaration=True)


def compile_pair(mvn, env, repo, work, version, online):
    folder = work / version
    settings = mvn.parents[1] / 'conf/settings.xml'
    command = [mvn, '-B', '-V', '-ntp', '-gs', settings, '-s', settings, f'-Dmaven.repo.local={repo}']
    if not online:
        command.append('-o')
    read = upgrade.reader([repo], False)
    gav = upgrade.BOOT, 'spring-boot-dependencies', version
    managed = upgrade.managed(read(gav, '.pom'), gav)
    versions = {}
    for project, key in upgrade.BOMS.items():
        read((*key, managed[key]), '.pom')
        versions['egov.' + project.split()[-1].lower()] = managed[key]
    prepare(folder, version, versions)
    expected = verification_summary.inventory(verification_summary.PROJECT)
    cases = sorted((f'org.egovframe.backport.{cls}', name) for cls, names in expected.items() for name in names)
    row = {'boot': version, 'versions': versions}
    for label, goal in [('unchanged', 'test-compile'), ('adapted', 'test')]:
        if label == 'adapted':
            subprocess.run(['git', 'apply', ROOT / 'public-api.patch'], cwd=folder,
                           env={**env, 'GIT_CEILING_DIRECTORIES': str(work)}, check=True)
        log = folder / (label + '.log')
        with log.open('xb') as output:
            status = subprocess.run([*command, 'clean', goal], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=subprocess.STDOUT).returncode
        text = log.read_text(encoding='utf-8', errors='replace')
        check_versions(text[:2048], 'line51')
        row[label] = status
        if label == 'unchanged' and status and 'COMPILATION ERROR' not in text:
            raise ValueError(f'{log}: 컴파일 이외 실패')
    reports = folder / 'target/surefire-reports'
    row['counts'] = counts = results(reports)
    observed = sorted((case.get('classname'), case.get('name')) for xml in reports.glob('TEST-*.xml')
                      for case in ET.parse(xml).iterfind('testcase'))
    row['same_methods'] = bool(cases) and cases == observed
    row['adapted_passed'] = (row['adapted'] == 0 and row['same_methods'] and
                             not any(counts[k] for k in ('failures', 'errors', 'skipped')))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--maven', type=Path, required=True)
    parser.add_argument('--online', action='store_true', help='BOM 대조 후 공개 시험 의존성 조회 허용')
    args = parser.parse_args()
    try:
        mvn = args.maven.resolve(strict=True) / 'bin' / ('mvn.cmd' if os.name == 'nt' else 'mvn')
        base = ROOT.parents[1] / 'build/phase11/transition'
        base.mkdir(parents=True, exist_ok=True)
        work = Path(mkdtemp(dir=base, prefix='recompile-'))
        print(work, flush=True)
        with session(base, 'public', Path(os.environ['JAVA_HOME'])) as (env, repo):
            env.pop('MAVEN_BASEDIR')
            rows = [compile_pair(mvn, env, repo, work, boot, args.online) for boot in upgrade.TARGETS]
        (work / 'results.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(rows))
        return int(any(row['unchanged'] or not row['adapted_passed'] for row in rows))
    except (OSError, KeyError, subprocess.CalledProcessError, ValueError, ET.ParseError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
