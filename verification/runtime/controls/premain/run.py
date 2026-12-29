"""macOS Intel Beta-2 세 모듈의 기존 실행과 Mockito 시작 계측 설정을 오프라인 대조한다."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import native_compare, receipt_archive
from tools.phase2 import ROOT
from verification.runtime.native import run


COMMIT = '617153f5854ed707b93a3783f2b95743035460b1'
RUNS = {'original': '52468091367', 'control': '52474598740', 'diagnostic': '52477356831'}
MODULES = ('Foundation/org.egovframe.rte.fdl.reactive', 'Boot/org.egovframe.boot.starter.logging',
           'Foundation/org.egovframe.rte.fdl.excel')
FILE_TEST = ('Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/'
             'filehandling/FilehandlingServiceTest.java')
ARG_LINE = ('@{argLine} "-javaagent:${settings.localRepository}/org/mockito/mockito-core/'
            '${mockito.version}/mockito-core-${mockito.version}.jar"')
NS = {'': 'http://maven.apache.org/POM/4.0.0'}


def hosted(folder, variant, pins):
    record = receipt_archive.approved(RUNS[variant], '1', pins)
    name = f'{variant}-macos-line51-1'
    job = record['jobs'][name]
    path = folder / f'{name}.zip'
    summary, cases = receipt_archive.read_job(path, record, job, pins['line51'])
    return summary['projects'], cases, job['maven_exit']


def configuration(db, source, pin, expected):
    def git(*args):
        return subprocess.check_output(['git', '--no-replace-objects', '-C', db, *args], stderr=subprocess.DEVNULL)

    if (pin['commit'] != COMMIT or pin['tag'] != 'v5.1.0-Beta-2' or
            git('rev-parse', 'refs/tags/v5.1.0-Beta-2^{commit}').decode().strip() != COMMIT):
        raise ValueError('Beta-2 태그 불일치')
    root = source / 'pom.xml'
    for file in ('pom.xml', FILE_TEST, *(f'{module}/pom.xml' for module in MODULES)):
        path = source / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git('show', f'{COMMIT}:{file}'))
    if hashlib.sha256(root.read_bytes()).hexdigest() != pin['root_pom_sha256']:
        raise ValueError('루트 POM 불일치')
    patches = native_compare.patches('line51')
    for module in MODULES:
        path = Path(__file__).resolve().parents[1] / f"macos-{module.split('.')[-1]}.patch"
        patches[path.name] = hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    if patches != expected or run.apply_controls(source, 'line51', diagnostic_platform='darwin') != expected:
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


def replay(args):
    pins = native_compare.sources()
    runs = {key: hosted(getattr(args, key), key, pins) for key in RUNS}
    parent = ROOT / 'build/phase12/17'
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        diagnostic = runs['diagnostic'][1]
        configuration(args.db, Path(tmp), pins['line51'], diagnostic['patches'])
    if diagnostic.pop('diagnostic') != {}:
        raise ValueError('추가 진단 필드 불일치')
    for variant in ('control', 'diagnostic'):
        projects, cases, _ = runs[variant]
        expected = native_compare.patches('line51') if variant == 'control' else diagnostic['patches']
        native_compare.check_cases(cases, projects, 'macos', 'line51', expected)
    report = {}
    for module in MODULES:
        name = Path(module).name
        rows = {key: projects[name] for key, (projects, _, _) in runs.items()}
        control, after = rows['control'], rows['diagnostic']
        if (not control['tests'] or not control['xml'] or
                any(control[key] != after[key] for key in ('xml', 'tests'))):
            raise ValueError('시험 범위 불일치')
        report[name] = dict(runs=rows, passed_delta=after['passed'] - control['passed'],
                            issues={key: [row for row in runs[key][1]['issues'] if row['module'] == name]
                                    for key in ('control', 'diagnostic')})
    return dict(evidence='archived-macos-15-intel', decision='HOLD', source=COMMIT,
                runs={key: dict(id=value, attempt=1, maven_exit=runs[key][2]) for key, value in RUNS.items()},
                configuration=dict(mockito='5.24.0', jacoco='prepare-agent', argLine=ARG_LINE), modules=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=ROOT / 'build/phase5/runtime/objects.git', help='로컬 원본 Git DB')
    for key, number in RUNS.items():
        parser.add_argument(f'--{key}', type=Path, required=True, help=f'{number} 시도 1 ZIP 폴더')
    args = parser.parse_args()
    try:
        report = replay(args)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, ET.ParseError, subprocess.CalledProcessError):
        parser.exit(2, '대조 실패: 원장·ZIP·태그·POM·시험 범위와 패치를 확인하세요.\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(any(row['runs']['diagnostic']['passed'] != row['runs']['diagnostic']['tests']
                   for row in report['modules'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
