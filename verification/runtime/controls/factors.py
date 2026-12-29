"""4.3.2 시험 14건을 원본 및 시험 수정 한 개씩과 대조한다."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from tools import runtime43_tests as runtime
from tools.phase2 import ROOT
from tools.recovery43 import COMMIT


CONTROLS = Path(__file__).resolve().parent
BUILD = ROOT / 'build'
SECURITY = 'org.egovframe.rte.fdl.security.EgovSecurityConfigTest'
FILES = 'org.egovframe.rte.fdl.filehandling.FilehandlingServiceTest'
FILE_SOURCE = f'Foundation/{FILES.rsplit(".", 1)[0]}/src/test/java/{FILES.replace(".", "/")}.java'
TARGETS = {
    'security-xsd': (SECURITY, {
        'testAllowAccessForAuthorizedUser', 'testAuthoritiesAndRoleHierarchy', 'testBeanList',
        'testFailedMethodAndRoleMapping', 'testFailedURLAndRoleMapping', 'testFailureUrlInvocation',
        'testGetSecurityFilter', 'testMethodAndRoleMapping', 'testRejectAccessForUnauthorizedUser',
        'testSuccessfulUrlInvocation', 'testURLAndRoleMapping', 'testUserDetailsExt',
    }),
    'file-home': (FILES, {'testCd'}),
    'offline-io': (FILES, {'testIOUtils'}),
}
# Phase 10의 단일 수정 사본과 같은 시험 파일인지 확인한다.
FILE_HASH = {
    'original': 'a40227e831c9bb045152e698d52ce1e588fabb73591156726ca9534ed95305e8',
    'file-home': '791338be500062c53ce94e24e9accd11d60d86a15e5756117295b190298dd22e',
    'offline-io': 'c9fb93f87f2292517abd92eda54f93f9f77d265dc5b5bb4f1ea2f7cad2a5437e',
}
SELECTOR = 'EgovSecurityConfigTest,FilehandlingServiceTest#testCd+testIOUtils'
MODULES = {'org.egovframe.rte.' + name: {'packaging': 'pom' if name == 'root' else 'jar'}
           for name in ('root', 'fdl.logging', 'fdl.string', 'fdl.filehandling', 'fdl.security')}


def pins(label):
    xsd = label == 'security-xsd'
    return {runtime.SECURITY_XML: runtime.NATIVE_SECURITY if xsd else runtime.ORIGINAL_SECURITY,
            FILE_SOURCE: FILE_HASH['original' if xsd else label]}


def suite_cases(path, suite, selected):
    xml = ET.parse(path).getroot()
    props = {node.get('name'): node.get('value') for node in xml.findall('properties/property')}
    required = {'java.version': '1.8.0_504', 'java.vendor': 'Temurin', 'os.arch': 'aarch64', 'os.name': 'Linux',
                'user.home': '/tmp/home' if selected else '/tmp', 'test': SELECTOR if selected else None}
    if selected:
        required['basedir'] = '/tmp/source/Foundation/' + suite.rsplit('.', 1)[0]
    if (xml.tag != 'testsuite' or xml.get('name') != suite or
            any(props.get(k) != v for k, v in required.items())):
        raise ValueError(f'{path}: 실행 조건 불일치')
    cases, counts = {}, Counter()
    for case in xml.findall('testcase'):
        method = case.get('name')
        outcomes = [node for node in case if node.tag not in ('system-out', 'system-err')]
        if not method or method in cases or case.get('classname') != suite or len(outcomes) > 1:
            raise ValueError(f'{path}: 사례 이름·중복·결과 오류')
        result = 'passed'
        if outcomes:
            node, = outcomes
            if node.tag not in ('failure', 'error', 'skipped'):
                raise ValueError(f'{path}: 결과 유형 오류')
            counts[node.tag] += 1
            result = node.tag + (':' + node.get('type') if node.get('type') else '')
        cases[method] = result
    total = (len(cases), counts['failure'], counts['error'], counts['skipped'])
    expected = {m for owner, methods in TARGETS.values() if owner == suite for m in methods}
    if (tuple(xml.get(k) for k in runtime.FIELDS) != tuple(map(str, total)) or not expected <= cases.keys()
            or (len(cases) != len(expected) and (selected or suite != FILES or len(cases) != 24))):
        raise ValueError(f'{path}: 시험 집계·대상 불일치')
    return {f'{suite}#{m}': cases[m] for m in sorted(expected)}, total


def history(original, *logs):
    """전체 원본과 서로 다른 선별 실행: 사례 대조만 가능하다."""
    before = {}
    for suite in (SECURITY, FILES):
        path = original / 'Foundation' / suite.rsplit('.', 1)[0] / 'target/surefire-reports'
        cases, _ = suite_cases(path / f'TEST-{suite}.xml', suite, False)
        before.update(cases)
    comparisons = {}
    for (label, (suite, methods)), log in zip(TARGETS.items(), logs, strict=True):
        for name, digest in pins(label).items():
            if hashlib.sha256((log.parent / 'source' / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'{label}: 시험 파일 불일치')
        text = log.read_text(encoding='utf-8')
        module = suite.rsplit('.', 1)[0]
        modules = {k: v for k, v in MODULES.items() if k == module or not k.endswith(('filehandling', 'security'))}
        _, builds = runtime.reactor(text, modules, 0, control=True, require_clean=True)
        header, = re.findall(r'^<testsuite .+>$', text, re.M)
        xml = ET.fromstring(header + '</testsuite>')
        if suite == SECURITY:
            names = re.findall(r'After test method: .*?testMethod = (\w+)@EgovSecurityConfigTest, testException = \[null\]', text)
        else:
            names = re.findall(r'^\s*<testcase name="(\w+)" classname="' + re.escape(suite) + r'"', text, re.M)
        expected = (len(methods), 0, 0, 0)
        if (xml.get('name') != suite or tuple(xml.get(k) for k in runtime.FIELDS) != tuple(map(str, expected))
                or builds[module].get('counts') != expected or sorted(names) != sorted(methods)):
            raise ValueError(f'{label}: 로그의 메서드·집계 불일치')
        comparisons[label] = {f'{suite}#{m}': [before[f'{suite}#{m}'], 'passed'] for m in sorted(names)}
    return {'matched_inputs': False, 'comparisons': comparisons}


RUN = r'''
set -euo pipefail
export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
export MAVEN_SKIP_RC=true MAVEN_CONFIG="$HOME/.m2" MAVEN_OPTS="-Duser.home=$HOME"
mkdir "$HOME" /tmp/source /tmp/repo
tar -xf /source.tar -C /tmp/source
cp -R /overlay/. /tmp/source/
cp -R /cache/. /tmp/repo/
cp -Rn /surefire/. /tmp/repo/org/apache/maven/surefire/
test ! -e /tmp/repo/org/egovframe/rte/spring-modules-validation
cd /tmp/source
printf '%s\n' "$2" | sha256sum -c -
sha256sum /settings.xml /source.tar > /reports/inputs
tar --sort=name --mtime=@0 --owner=0 --group=0 -C /tmp/repo -cf - . | sha256sum >> /reports/inputs
status=0
mvn -V -B -ntp -o -fae -Dstyle.color=never -s /settings.xml -gs /settings.xml \
    -Dmaven.repo.local=/tmp/repo -Duser.home="$HOME" \
    -pl :org.egovframe.rte.fdl.security,:org.egovframe.rte.fdl.filehandling -am \
    "-Dtest=$1" -Dsurefire.failIfNoSpecifiedTests=false clean test || status=$?
printf '%s\n' "$status" > /reports/maven.status
cp */*/target/surefire-reports/TEST-*.xml /reports/
exit "$status"
'''


def measure(work, command, label):
    print(label, flush=True)
    overlay = work / label / 'overlay'
    reports = work / label / 'reports'
    overlay.mkdir(parents=True)
    reports.mkdir()
    if label != 'original':
        target = runtime.SECURITY_XML if label == 'security-xsd' else FILE_SOURCE
        subprocess.run(['tar', '-xf', work / 'source.tar', '-C', overlay, target], check=True)
        subprocess.run(['git', 'apply', CONTROLS / f'{label}.patch'], cwd=overlay, check=True,
                       env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(overlay.parent)})
        if [p.relative_to(overlay).as_posix() for p in overlay.rglob('*') if p.is_file()] != [target]:
            raise ValueError(f'{label}: 시험 파일 외 변경')
    hashes = '\n'.join(f'{digest}  {name}' for name, digest in pins(label).items())
    log = reports.parent / 'maven.log'
    with log.open('xb') as output:
        status = subprocess.run([*command, SELECTOR, hashes], cwd=reports.parent,
                                stdout=output, stderr=subprocess.STDOUT).returncode
    if (reports / 'maven.status').read_text().strip() != str(status):
        raise ValueError(f'{label}: Docker·Maven 종료 코드 불일치')
    text = log.read_text(encoding='utf-8')
    if not re.search(r'^Apache Maven 3\.9\.16 ', text, re.M):
        raise ValueError(f'{label}: Maven 버전 불일치')
    _, builds = runtime.reactor(text, MODULES, status, control=True, require_clean=True)
    if {p.name for p in reports.glob('TEST-*.xml')} != {f'TEST-{s}.xml' for s in (SECURITY, FILES)}:
        raise ValueError(f'{label}: XML 목록 불일치')
    cases = {}
    for suite in (SECURITY, FILES):
        rows, counts = suite_cases(reports / f'TEST-{suite}.xml', suite, True)
        module = builds[suite.rsplit('.', 1)[0]]
        if (module.get('counts') != counts or module['reactor'] != ('FAILURE' if any(counts[1:3]) else 'SUCCESS')):
            raise ValueError(f'{label}: Maven·XML 불일치')
        cases.update(rows)
    return {'exit_code': status, 'test_files': pins(label), 'cases': cases}


def experiment(work):
    image = (BUILD / 'phase9/12/line43-arm64.iid').read_text().strip()
    if not os.getuid() or not os.getgid() or not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise ValueError('비 root 사용자·그룹 및 로컬 line43 이미지 ID 필요')
    subprocess.run(['git', '-C', BUILD / 'phase5/runtime/objects.git', 'archive',
                    f'--output={work / "source.tar"}', COMMIT], check=True)
    command = ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/arm64', '--network=none',
               '--read-only', '--user', f'{os.getuid()}:{os.getgid()}', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,size=1g,mode=1777']
    for src, dst in [(work / 'source.tar', 'source.tar'), (ROOT / 'verification/web-sample/settings.xml', 'settings.xml'),
                     (BUILD / 'phase7/maven43', 'cache'), (BUILD / 'phase7/maven-control43/org/apache/maven/surefire', 'surefire')]:
        command.extend(['--mount', f'type=bind,src={src},dst=/{dst},readonly'])
    runs = {}
    for label in ('original', *TARGETS):
        arm = work / label
        args = [*command, '--mount', f'type=bind,src={arm}/overlay,dst=/overlay,readonly',
                '--mount', f'type=bind,src={arm}/reports,dst=/reports', '--entrypoint', '/usr/bin/env',
                image, '-i', '/bin/bash', '-c', RUN, 'bash']
        runs[label] = measure(work, args, label)
        digests = (arm / 'reports/inputs').read_text().splitlines()
        if label == 'original':
            inputs = digests
        elif digests != inputs:
            raise ValueError(f'{label}: 소스 아카이브·설정·캐시 입력 불일치')
    before = runs['original']['cases']
    for label, (suite, methods) in TARGETS.items():
        after = runs[label]['cases']
        targets = {f'{suite}#{m}' for m in methods}
        changed = {k for k in before if before[k] != after[k]}
        runs[label]['target_changes'] = sorted(changed & targets)
        runs[label]['other_changes'] = sorted(changed - targets)
    return {'matched_inputs': True, 'commit': COMMIT, 'image': image, 'inputs': inputs, 'selector': SELECTOR, 'runs': runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--history', type=Path, nargs=4, metavar=('SOURCE43', 'XSD_LOG', 'HOME_LOG', 'IO_LOG'))
    args = parser.parse_args()
    try:
        if args.history:
            print(json.dumps(history(*args.history), indent=2))
            return 1  # 원본 미통과와 선별 실행을 합쳐 성공으로 판정하지 않는다.
        parent = BUILD / 'phase11/06'
        parent.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix='factors-', dir=parent))
        print(f'실험 폴더: {work}', flush=True)
        result = experiment(work)
        (work / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        return int(any(run['exit_code'] or any(v != 'passed' for v in run['cases'].values())
                       for run in result['runs'].values()))
    except (OSError, subprocess.CalledProcessError, ET.ParseError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
