"""공통 시험의 두 계열에서 CycloneDX 1.6·SPDX 2.3을 함께 생성하거나 재대조한다."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from . import classpath_parity, phase2, provenance, sbom, sbom_history, sbom_receipt, spdx


def _maven_path(item):
    # tools.sbom.resolved와 같은 Maven 경로 순서. classifier도 파일명 정렬에 포함한다.
    (group, name, *classifier), (version, _) = item
    return (*group.split('.'), name, version, '-'.join([name, version, *classifier]) + '.jar')


def _cyclonedx(line, inventory):
    components = []
    for key, (version, digest) in sorted(inventory.items(), key=_maven_path):
        group, name, *classifier = key
        component = sbom.library(group, name, version, *classifier)
        component['hashes'] = sbom.hashes(digest)
        components.append(component)
    return sbom.document(line, 'verification-resolved', 'build', {}, components)


def generate(source, directory, created, *, parity):
    runs = classpath_parity.plan()
    filename = classpath_parity.RECEIPT if parity else classpath_parity.CLASSPATH
    jobs = {}
    # 외부 기록 모드에서는 로컬 경로 목록으로 대체하지 않는다.
    for run in runs:
        path = source / run.directory / filename
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError(f'{run.directory}: {filename} 일반 파일이 필요합니다.')
        jobs[run.directory] = provenance.fingerprint(path.read_bytes())
    _, passed, inventories = classpath_parity.report(source, runs)
    if not passed:
        raise ValueError('시험 입력 혼용·누락 또는 Maven·Gradle 좌표·SHA-256 불일치')

    directory.mkdir()
    for run in runs:
        if run.scope != 'baseline':
            continue
        name, receipt = sbom_history.FILES[run.line]
        sbom.save(directory, name, _cyclonedx(run.line, inventories[run.directory]))
        data = provenance.receipt(phase2.ROOT, run.line, directory / name)
        (directory / receipt).write_bytes(provenance.encode(data))

    snapshot, docs = spdx.from_directory(directory, created)
    original = source / 'sbom'
    if original.is_symlink() or (original.exists() and sbom_history.identify(original) != snapshot):
        raise ValueError('기존 검증 SBOM·빌드 영수증과 재생성한 시점 불일치')
    for line, doc in docs.items():
        (directory / spdx.FILES[line]).write_bytes(provenance.encode(doc))
    manifest = {'version': 1, 'created': created, 'input': filename, 'jobs': jobs, 'sbom_snapshot': snapshot,
                'files': {path.name: provenance.fingerprint(path.read_bytes()) for path in directory.iterdir()}}
    if parity:
        commit = sbom_receipt.hosted_snapshot(source, snapshot)
        if commit:
            manifest['reported_verification_commit'] = commit
    (directory / 'pair.json').write_bytes(provenance.encode(manifest))
    return snapshot


def verify(directory, expected):
    names = {path.name for path in expected.iterdir()}
    if not directory.is_dir() or {path.name for path in directory.iterdir()} != names:
        raise ValueError('두 계열의 CycloneDX·SPDX·영수증과 pair.json만 필요합니다.')
    for name in sorted(names):
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != (expected / name).read_bytes():
            raise ValueError(f'{name}: 시험 입력에서 재생성한 기록과 불일치')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--input', type=Path, help='신뢰하는 로컬 실행 루트 (시험 JAR 재계산)')
    inputs.add_argument('--parity-input', type=Path, help='한 실행의 조합별 parity.json 루트 (기록 대조)')
    parser.add_argument('--created', required=True, help='SPDX 최초 생성 시각 (UTC YYYY-MM-DDTHH:MM:SSZ)')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='생성할 새 디렉터리')
    action.add_argument('--verify', type=Path, help='재생성 결과와 대조할 디렉터리')
    args = parser.parse_args(argv)
    source = args.input or args.parity_input
    directory = args.output or args.verify
    try:
        target = directory.resolve()
        if (directory.is_symlink() or phase2.ROOT / 'build' not in target.parents
                or target.is_relative_to(source.resolve()) or (args.output and target.exists())):
            raise ValueError('입력 밖의 build/ 디렉터리를 지정하세요. 기존 출력은 덮어쓰지 않습니다.')
        if args.output:
            target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as temp:
            pending = Path(temp) / 'pair'
            snapshot = generate(source, pending, args.created, parity=args.parity_input is not None)
            if args.output:
                pending.rename(target)
            else:
                verify(target, pending)
    except (OSError, csv.Error, KeyError, IndexError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(1, f'검증 SBOM 쌍 처리 실패: {exc}\n')
    print(f"CycloneDX 1.6 · SPDX 2.3 {'생성' if args.output else '일치'} · 검증 SBOM 시점 {snapshot}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
