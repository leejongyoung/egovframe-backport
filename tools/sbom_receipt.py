"""한 실행의 시험 JAR·CycloneDX·빌드 영수증과 선택한 WAR의 SHA-256을 연결한다."""

import argparse
import csv
import re
import zlib
from pathlib import Path
from zipfile import BadZipFile

from . import artifact_trace, classpath_parity, phase2, provenance, sbom_diff, sbom_history


def hosted_snapshot(source, snapshot):
    # Actions에서 내려받은 보고서가 있으면 다른 시점의 SBOM과 섞이지 않도록 한다.
    report = source / 'verification-reports' / 'snapshot.md'
    if not report.exists():
        return None
    if report.parent.is_symlink() or report.is_symlink() or not report.is_file():
        raise ValueError('Actions 시점 보고서 경로 오류')
    match = re.fullmatch(r'검증 커밋 `([0-9a-f]{40})` · SBOM 시점 `([0-9a-f]{64})`\n',
                         report.read_text(encoding='utf-8'))
    if not match or match[2] != snapshot:
        raise ValueError('Actions 보고서와 SBOM 시점 불일치')
    return match[1]


def manifest(source, *, parity=False, wars=()):
    runs = classpath_parity.plan()
    filename = classpath_parity.RECEIPT if parity else classpath_parity.CLASSPATH
    # 외부 자료는 경로 파일을 읽기 전에 거부한다. 로컬 검사도 해시 기록으로 대신하지 않는다.
    inputs = {}
    for run in runs:
        path = source / run.directory / filename
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError(f'{run.directory}: {filename} 일반 파일이 필요합니다.')
        inputs[run.directory] = provenance.fingerprint(path.read_bytes())
    _, passed, inventories = classpath_parity.report(source, runs)
    if not passed:
        raise ValueError('시험 JAR 입력 혼용·누락 또는 Maven·Gradle 좌표·SHA-256 불일치')

    folder = source / 'sbom'
    if folder.is_symlink():
        raise ValueError('SBOM 디렉터리에 링크를 사용할 수 없습니다.')
    snapshot = sbom_history.identify(folder)
    lines = {}
    result = {'version': 1, 'input': filename, 'sbom_snapshot': snapshot, 'lines': lines}
    if parity:
        commit = hosted_snapshot(source, snapshot)
        if commit:
            result['reported_verification_commit'] = commit
    for run in runs:
        if run.scope != 'baseline':
            continue
        line = run.line
        name, receipt = sbom_history.FILES[line]
        data = provenance.receipt(phase2.ROOT, line, folder / name)
        provenance.verify(folder / receipt, data)
        if not classpath_parity.baseline_matches(inventories[run.directory], line, sbom_diff.load(folder / name)):
            raise ValueError(f'{line}: Maven 시험 JAR과 검증 SBOM의 좌표·SHA-256 불일치')
        lines[line] = {
            'tag': data['tag'], 'runtime_pom': data['runtime_pom'], 'evidence_lock': data['evidence_lock'],
            'verification_resolved': data['verification_resolved'],
            'build_receipt': provenance.fingerprint(provenance.encode(data)),
            'jobs': {job.directory: inputs[job.directory] for job in runs if job.line == line},
            'jars': {key: {row['purl']: row['sha256'] for row in data[key]}
                     for key in ('matched', 'out_of_scope')},
        }
    for line, path in wars:
        if line not in lines or 'war' in lines[line]:
            raise ValueError('WAR 비교 기준은 실행환경 계열별로 한 번씩 지정하세요.')
        trace = artifact_trace.trace(Path(path), line, folder / sbom_history.FILES[line][0])
        lines[line]['war'] = {**trace['war'], 'managed': trace['managed']['sha256'],
                              'trace': provenance.fingerprint(provenance.encode(trace)),
                              'summary': trace['summary']}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--input', type=Path, help='신뢰하는 로컬 실행 루트 (클래스 경로의 JAR을 다시 읽음)')
    inputs.add_argument('--parity-input', type=Path, help='Actions 실행 루트 (parity.json 기록만 대조)')
    parser.add_argument('--war', nargs=2, action='append', default=[], metavar=('LINE', 'FILE'),
                        help='선택: 계열별 비교 기준과 실제 웹 예제 WAR')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='검증 입력 밖의 build/ 아래 JSON 명세')
    action.add_argument('--verify', type=Path, help='같은 입력으로 재계산해 대조할 기존 JSON 명세')
    args = parser.parse_args(argv)
    source = args.input or args.parity_input
    try:
        if args.output and args.output.resolve().is_relative_to(source.resolve()):
            raise ValueError('검증 입력 밖에 명세를 저장하세요.')
        data = manifest(source, parity=args.parity_input is not None, wars=args.war)
        if args.output:
            provenance.save(args.output, data)
        elif args.verify.is_symlink() or not args.verify.is_file() or args.verify.read_bytes() != provenance.encode(data):
            raise ValueError('SHA-256 명세 누락 또는 불일치')
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, csv.Error, BadZipFile, zlib.error) as exc:
        parser.exit(1, f'SBOM 연계 검사 실패: {exc}\n')
    print(f"{'JAR 재계산' if args.input else 'parity.json 기록 대조'} · SBOM 시점 {data['sbom_snapshot']}")
    for line, entry in data['lines'].items():
        jars = entry['jars']
        print(f"{line}: {len(entry['jobs'])}개 조합 · 배포 JAR 일치 {len(jars['matched'])}개 · "
              f"대조 범위 밖 {len(jars['out_of_scope'])}개")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
