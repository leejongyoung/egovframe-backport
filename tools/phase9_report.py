"""4.3.2 원본과 validation 재컴파일 실험의 패키징·시험 근거를 연결한다."""

import argparse
import csv
import json
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from . import phase8_report, provenance, reactor43, recovery43, review_packet, runtime43_tests
from . import validation_inputs as validation


def check_tree(directory, files):
    names = {path.relative_to(directory).as_posix() for path in directory.rglob('*') if path.is_file()}
    if names != files.keys() or any((directory / name).read_bytes() != data for name, data in files.items()):
        raise ValueError('파생 시험의 validation 파일 목록 또는 바이트가 조립본과 다릅니다.')


def package_evidence(original, derived, package, assembly, center):
    inputs = validation.module_files(original / 'source43' / validation.MODULE)
    pom = inputs.pop('pom.xml')
    resources = {name.removeprefix('src/main/resources/'): data for name, data in inputs.items()}
    pins = validation.pins(recovery43.ROOT)
    binary = validation.BINARY
    reference, _ = validation.unpack(validation.checked(center / binary, pins[binary]))
    receipt = (assembly / 'receipt.json').read_bytes()
    classes, supplement = recovery43.check_assembly(
        (assembly / binary.name).read_bytes(), json.loads(receipt, object_pairs_hook=provenance.unique_object),
        resources, reference, pins)
    supplement['receipt_sha256'] = validation.fingerprint(receipt)['sha256']
    prepared = {'commit': recovery43.COMMIT, 'derived': True, 'supplement': supplement}
    if json.loads((derived / 'prepared.json').read_bytes(), object_pairs_hook=provenance.unique_object) != prepared:
        raise ValueError('파생 시험과 javac 조립 입력 기록이 다릅니다.')
    module = derived / 'source43' / validation.MODULE
    files = classes | resources
    check_tree(module / recovery43.RESOURCES, files)
    check_tree(module / 'target/classes', files)

    source = package / 'source43'
    status = reactor43.verify((package / 'package.log').read_text(encoding='utf-8'),
                              reactor43.projects(source / 'pom.xml'), recovered=True)
    jars = recovery43.artifacts(source, pom, resources, classes)
    result = json.loads((package / 'result.json').read_bytes(), object_pairs_hook=provenance.unique_object)
    if (any(result[key] != value for key, value in prepared.items()) or result['jars'] != jars or
            any(result['reactor'][key] != value for key, value in status.items())):
        raise ValueError('파생 패키징 기록과 조립 입력·Maven 로그·기본 JAR이 다릅니다.')
    return (f"4.3.2 `{recovery43.COMMIT}` 기준 **파생 패키징**(시험 생략): "
            f"{status['success']}/{len(status['projects'])} · 기본 JAR {len(jars)}개. "
            f"센터와 클래스 바이트 일치 {supplement['identical_classes']}/{supplement['classes']}개.\n\n"
            f"파생 시험의 validation 입력·출력과 대조한 조립 JAR SHA-256: `{supplement['sha256']}`")


def replay(directory, kind):
    status = int((directory / 'maven.status').read_text(encoding='ascii'))
    log = (directory / 'maven.log').read_text(encoding='utf-8')
    return runtime43_tests.report(directory / 'source43', kind, log, status)


def exceptions(run):
    return {(name, case['case'], case['outcome']) for name, project in run['projects'].items()
            for case in project['exceptions']}


def test_comparison(original, derived):
    lines = ['## 4.3.2 · 기본 시험 재집계', '',
             '| 입력 | Maven 종료 | XML | 통과 / 사례 | 실패 | 오류 | 건너뜀 | 미실행 메서드 | MVC 통과 / 사례 |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for label, run in [('원본', original), ('재컴파일 파생본', derived)]:
        t = run['totals']
        mvc = run['projects'][reactor43.MVC]
        lines.append(f"| {label} | {run['exit_code']} | {t['xml']} | {t['passed']:,} / {t['tests']:,} | "
                     f"{t['failures']} | {t['errors']} | {t['skipped']} | {t['missing_methods']} | "
                     f"{mvc['passed']} / {mvc['tests']} |")
    before, after = exceptions(original), exceptions(derived)
    delta = derived['totals']['passed'] - original['totals']['passed']
    mvc_delta = derived['projects'][reactor43.MVC]['passed'] - original['projects'][reactor43.MVC]['passed']
    lines.extend(['', f'통과 사례 증감: MVC {mvc_delta:+d}건, 나머지 {delta - mvc_delta:+d}건.', '',
                  f'실패·오류·건너뜀(모듈·사례명·결과 구분): 공통 {len(before & after)}건, '
                  f'원본에만 {len(before - after)}건, 파생본에만 {len(after - before)}건. '
                  '목록에서 빠진 사례가 통과로 바뀌었다는 뜻은 아니다.'])
    return lines


def report(original, derived, package, assembly, center):
    evidence = package_evidence(original, derived, package, assembly, center)
    before, after = replay(original, 'original'), replay(derived, 'derived')
    hosted, compared = phase8_report.platform_status(None)
    lines = ['# Phase 9 · 비공개 실험 인계서', '', evidence, '', *test_comparison(before, after), '',
             '파생본과 아래 공통 시험은 원본 결과를 대체하지 않는다. 입력 대조는 빌드 출처 증명이나 '
             '외부 제출·배포 승인이 아니다. 기여 순서는 `contribution/phase9.md`에서 확인한다.', '', *hosted, '']
    return '\n'.join(lines), before['complete'] and after['complete'] and compared


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--original', type=Path, required=True, help='4.3.2 원본 시험 폴더')
    parser.add_argument('--derived', type=Path, required=True, help='validation 재컴파일 파생 시험 폴더')
    parser.add_argument('--package', type=Path, required=True, help='재컴파일 파생 패키징 폴더')
    parser.add_argument('--assembly', type=Path, required=True, help='0.9 조립 JAR과 영수증 폴더')
    parser.add_argument('--center', type=Path, required=True, help='센터 0.9 대조 캐시')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 저장소 build/ 아래 .md')
    args = parser.parse_args(argv)
    try:
        target = review_packet.local_file(recovery43.ROOT, args.output, '.md')
        inputs = (args.original, args.derived, args.package, args.assembly, args.center)
        if any(target.is_relative_to(path.resolve()) for path in inputs):
            raise ValueError('인계서는 입력 밖에 저장하세요.')
        text, passed = report(*inputs)
        review_packet.save(target, text.encode('utf-8'))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, ParseError, BadZipFile) as exc:
        parser.exit(2, f'실험 인계서 생성 실패: {exc}\n')
    print(f'원본·파생 시험과 교차 OS 대조 {"통과" if passed else "미통과"} · 제출·배포 승인 아님')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
