"""macOS Intel Beta-2 Mockito 보관 기록을 대조하고 선택 시 같은 OS에서 모듈별로 재실행한다."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import excel_coverage, native_compare, receipt_archive, repeat_build
from tools.phase2 import ROOT
from verification.runtime.native import run

from . import intel


COMMIT = '617153f5854ed707b93a3783f2b95743035460b1'
RUNS = dict(native_compare.RUNS, diagnostic=native_compare.DIAGNOSTIC)
WORK = ROOT / 'build/phase15/21'
MODULES = {
    'Foundation/org.egovframe.rte.fdl.reactive': 'macos-reactive.patch',
    'Boot/org.egovframe.boot.starter.logging': 'macos-logging.patch',
    'Foundation/org.egovframe.rte.fdl.excel': 'macos-excel.patch',
}
FILE_TEST = ('Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/'
             'filehandling/FilehandlingServiceTest.java')
ARG_LINE = ('@{argLine} "-javaagent:${settings.localRepository}/org/mockito/mockito-core/'
            '${mockito.version}/mockito-core-${mockito.version}.jar"')
NS = {'': 'http://maven.apache.org/POM/4.0.0'}


def hosted(folder, variant, pins):
    pin = RUNS[variant]
    record = receipt_archive.approved(pin['id'], pin['attempt'], pins)
    if record['commit'] != pin['sha'] or record['variant'] != variant:
        raise ValueError('보관 실행 커밋·구분 불일치')
    name = f"{variant}-macos-line51-{pin['attempt']}"
    job = record['jobs'][name]
    path = folder / f'{name}.zip'
    summary, cases = receipt_archive.read_job(path, record, job, pins['line51'])
    projects = summary['projects']
    if variant != 'original':
        diagnostic = variant == 'diagnostic'
        if diagnostic and cases.pop('diagnostic') != {}:
            raise ValueError('추가 진단 필드 불일치')
        expected = native_compare.patches('line51', diagnostic='macos' if diagnostic else None)
        native_compare.check_cases(cases, projects, 'macos', 'line51', expected)
    evidence = dict(id=pin['id'], attempt=int(pin['attempt']), commit=pin['sha'], artifact_id=job['id'],
                    zip_sha256=job['zip_sha256'], maven_exit=job['maven_exit'], totals=job['totals'],
                    patches=cases['patches'] if cases else {}, cases_available=cases is not None,
                    filehandling=projects['org.egovframe.rte.fdl.filehandling'])
    return projects, cases, evidence


def configuration(db, source, pin, expected):
    def git(*args):
        return repeat_build._git(db, *args, stderr=subprocess.DEVNULL)

    if (pin['commit'] != COMMIT or pin['tag'] != 'v5.1.0-Beta-2' or
            git('rev-parse', 'refs/tags/v5.1.0-Beta-2^{commit}').decode().strip() != COMMIT):
        raise ValueError('Beta-2 태그 불일치')
    root = source / 'pom.xml'
    paths = [f'{module}/{path}' for module in MODULES for path in ('pom.xml', 'src/test/java')]
    data = git('archive', '--format=tar', COMMIT, 'pom.xml', FILE_TEST, *paths)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(source, filter='data')
    if hashlib.sha256(root.read_bytes()).hexdigest() != pin['root_pom_sha256']:
        raise ValueError('루트 POM 불일치')
    if any(ET.parse(source / module / 'pom.xml').find('.//argLine', NS) is not None for module in MODULES):
        raise ValueError('원본 모듈에 이미 argLine 설정 존재')
    if run.apply_controls(source, 'line51', diagnostic_platform='darwin') != expected:
        raise ValueError('진단 패치 불일치')
    pom = ET.parse(root)
    jacoco = "plugin[artifactId='jacoco-maven-plugin']"
    managed = f'build/pluginManagement/plugins/{jacoco}/executions/execution/goals/goal'
    if (pom.find(f'build/plugins/{jacoco}', NS) is None or pom.findtext(managed, namespaces=NS) != 'prepare-agent'
            or pom.findtext('properties/mockito.version', namespaces=NS) != '5.24.0'):
        raise ValueError('JaCoCo 또는 Mockito 설정 불일치')
    for module in MODULES:
        pom = ET.parse(source / module / 'pom.xml')
        arg = "build/plugins/plugin[artifactId='maven-surefire-plugin']/configuration/argLine"
        if (pom.findtext('parent/artifactId', namespaces=NS) != 'egovframe-rte-root' or
                [node.text for node in pom.findall('.//argLine', NS)] != [ARG_LINE] or
                pom.findtext(arg, namespaces=NS) != ARG_LINE):
            raise ValueError('Surefire 시작 계측 설정 불일치')


def check_issues(methods, tests, issues):
    remaining = set(methods)
    if len(remaining) != tests:
        raise ValueError('원본 시험 수와 보관 집계 불일치')
    for row in issues:
        key = row['classname'] + '#' + row['name']
        if key not in remaining:
            raise ValueError('보관 미통과 사례 중복 또는 원본에 없는 메서드')
        remaining.remove(key)


def replay(args, configured):
    pins = native_compare.sources()
    runs = {key: hosted(getattr(args, key), key, pins) for key in RUNS}
    configuration(args.db, configured, pins['line51'], runs['diagnostic'][2]['patches'])
    report = {}
    for module in MODULES:
        name = Path(module).name
        rows = {key: projects[name] for key, (projects, _, _) in runs.items()}
        control, after = rows['control'], rows['diagnostic']
        if (not control['tests'] or not control['xml'] or
                any(control[key] != after[key] for key in ('xml', 'tests'))):
            raise ValueError('시험 범위 불일치')
        methods = excel_coverage.beta_inventory(configured / module)['methods']
        issues = {key: [row for row in runs[key][1]['issues'] if row['module'] == name]
                  for key in ('control', 'diagnostic')}
        for key, problems in issues.items():
            check_issues(methods, rows[key]['tests'], problems)
        # 통과 건수에서 성공 메서드 ID를 역으로 만들어 내지 않는다.
        recorded = {key: {row['classname'] + '#' + row['name']: row['status'] for row in problems}
                    for key, problems in issues.items()}
        report[name] = dict(runs=rows, passed_delta=after['passed'] - control['passed'], issues=issues,
                            recorded_verdicts=dict(original=None, **recorded),
                            unrecorded={key: row['tests'] - len(recorded.get(key, {})) for key, row in rows.items()})
    return dict(evidence='archived-macos-15-intel', decision='HOLD', source=COMMIT,
                runs={key: row[2] for key, row in runs.items()},
                configuration=dict(mockito='5.24.0', jacoco='prepare-agent', argLine=ARG_LINE), modules=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--db', type=Path, default=ROOT / 'build/phase5/runtime/objects.git', help='로컬 원본 Git DB')
    for key, pin in RUNS.items():
        parser.add_argument(f'--{key}', type=Path, required=True, help=f"{pin['id']} 시도 {pin['attempt']} ZIP 폴더")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--preflight', action='store_true', help='로컬 Intel 시험 환경만 확인')
    mode.add_argument('--rerun', action='store_true', help='로컬 macOS 15 Intel에서 모듈별 대조군·진단군 실행')
    parser.add_argument('--repo', type=Path, default=ROOT / 'build/phase7/maven51', help='오프라인 Maven 캐시')
    args = parser.parse_args()
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            configured = Path(tmp)
            report = replay(args, configured)
            if args.preflight or args.rerun:
                try:
                    java, mvn, host = intel.preflight(WORK, args.repo)
                except intel.ReplayError as exc:
                    report['preflight'] = dict(status='unavailable', reason=str(exc), required=intel.REQUIRED)
                    print(json.dumps(report, ensure_ascii=False, indent=2))
                    return 2
                report['preflight'] = dict(status='ready', environment=host)
                if args.rerun:
                    report['local'] = intel.rerun(args.db, args.repo.resolve(), WORK, MODULES, report,
                                                  configured, java, mvn)
    except intel.ReplayError as exc:
        parser.exit(2, f'로컬 재실행 불가: {exc}\n')
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, ET.ParseError, subprocess.SubprocessError,
            tarfile.TarError, run.RunnerError):
        parser.exit(2, '대조 실패: 원장·ZIP·태그·POM·패치·캐시와 시험 JVM 근거를 확인하세요.\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.rerun:
        return int(not report['local']['reproduced'])
    return int(any(row['runs']['diagnostic']['passed'] != row['runs']['diagnostic']['tests']
                   for row in report['modules'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
