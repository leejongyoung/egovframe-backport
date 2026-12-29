"""검사한 validation 조립본에서 FieldChecks용 JAR을 만들고 기존 MVC 두 클래스로 호출한다."""

import argparse
import json
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZipInfo

from tools import jdks, validation_inputs as inputs
from tools.phase2 import ROOT
from verification.runtime.fieldchecks import check

# Phase 12-09의 경로·시각에 독립적인 영수증. 입력과 함께 다시 쓴 지문은 받지 않는다.
BASELINE = {'bytes': 7902, 'sha256': '52abef81f06a39892bdb54c30af647150a3e99b44feff022d12fba60ad7accf7'}
JAR = 'fieldchecks-local.jar'
SUBSET = {'bytes': 39617, 'sha256': 'db06060530c218f72834d75f9f50a117fac5db937e4ccf389243b81ad2e5aef0'}
MEMBERS = tuple(sorted(name + '.class' for name in check.CLASSES))


def package(data, destination, expected, *, members=MEMBERS):
    with ZipFile(BytesIO(data)) as source, ZipFile(destination, 'x') as target:
        for name in members:
            target.writestr(ZipInfo(name), source.read(name))
    with ZipFile(destination) as archive:
        if tuple(archive.namelist()) != members or {
                name: inputs.fingerprint(archive.read(name)) for name in members} != expected:
            raise ValueError('FieldChecks JAR 경로 또는 클래스 지문 불일치')
    return inputs.fingerprint(destination.read_bytes())


def assemble(baseline, repository, work):
    if ROOT / 'build' not in work.parents or work.exists() or any(
            work.is_relative_to(path) or path.is_relative_to(work) for path in (baseline, repository)):
        raise ValueError('입력과 분리된 build/ 아래 아직 없는 경로가 필요합니다.')
    if any(os.pathsep in str(path) for path in (repository, work)):
        raise ValueError('클래스 경로 구분자가 포함된 경로입니다.')
    report = json.loads(inputs.checked(baseline / 'mvc.json', BASELINE))
    inputs.checked(baseline / 'receipt.json', report['assembly_receipt'])
    full = report['assembly']
    data = inputs.checked(baseline / inputs.BINARY.name, {'bytes': full['bytes'], 'sha256': full['sha256']})
    linkage = report['mvc_linkage']
    source = Path(__file__).with_name('MvcCaller.java').resolve()
    inputs.checked(source, linkage['source'])
    bin_dir = Path(os.environ['JAVA_HOME']).resolve() / 'bin'
    if any(jdks.version(bin_dir / tool, pattern) != check.JAVAC
           for tool, pattern in [('javac', jdks.JAVAC), ('java', jdks.JAVA)]):
        raise ValueError(f'JAVA_HOME에 JDK {check.JAVAC}를 지정하세요.')
    jars = {pin: check.prepare(repository, pin, False) for pin in (*check.dependencies(), check.MVC_LOG)}
    if {':'.join(pin.gav): pin.sha256 for pin in jars} != linkage['runtime_dependencies']:
        raise ValueError('MVC 실행 의존성 불일치')

    work.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=work.parent) as folder:
        temp = Path(folder)
        (temp / 'empty').mkdir()
        jar = temp / JAR
        fingerprint = package(data, jar, linkage['assembly_members'])
        if fingerprint != SUBSET:
            raise ValueError('FieldChecks JAR 크기 또는 SHA-256 불일치')
        # 입력 디렉터리의 다른 클래스가 누락 대조를 가리지 않도록 두 파일만 복사한다.
        mvc = temp / 'mvc'
        for name, pin in report['mvc_classes']['rebuilt'].items():
            path = mvc / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(inputs.checked(baseline / 'mvc' / name, pin))
        caller = temp / 'caller'
        check.compile_java(bin_dir, temp, caller, [source],
                           [mvc, jar, *(path for pin, path in jars.items() if pin != check.ANTLR)])
        inputs.checked(caller / 'MvcCaller.class', linkage['caller'])
        check.run_caller(bin_dir, temp, caller, [mvc, jar, *jars.values()])
        check.run_caller(bin_dir, temp, caller, [mvc, *jars.values()], inputs.FIELD)
        result = {
            'kind': 'local-fieldchecks-subset', 'candidate': 'HOLD', 'javac': check.JAVAC,
            'baseline_mvc': BASELINE, 'assembly_receipt': report['assembly_receipt'],
            'assembly_sha256': full['sha256'], 'jar': {'name': JAR, **fingerprint},
            'members': linkage['assembly_members'], 'mvc_classes': report['mvc_classes']['rebuilt'],
            'caller_source': linkage['source'], 'caller': linkage['caller'],
            'runtime_dependencies': linkage['runtime_dependencies'],
            'validateEnglish': True, 'without_jar': 'NoClassDefFoundError: ' + inputs.FIELD,
        }
        receipt = temp / 'fieldchecks.json'
        receipt.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        work.mkdir()
        jar.rename(work / JAR)
        receipt.rename(work / receipt.name)
    return fingerprint


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--baseline', type=Path, required=True, help='check.py의 성공 출력 경로')
    parser.add_argument('--repository', type=Path, required=True, help='검사에 사용한 의존성 캐시')
    parser.add_argument('--work', type=Path, required=True, help='build/ 아래 아직 없는 출력 경로')
    args = parser.parse_args()
    if not os.environ.get('JAVA_HOME'):
        parser.error('JAVA_HOME에 JDK 8을 지정하세요.')
    try:
        fingerprint = assemble(args.baseline.resolve(), args.repository.resolve(), args.work.resolve())
    except (OSError, BadZipFile, ValueError) as exc:
        parser.error(str(exc))
    print(f"{JAR} SHA-256 {fingerprint['sha256']}, validateEnglish=true, JAR 제외 시 FieldChecks 누락 · HOLD")


if __name__ == '__main__':
    main()
