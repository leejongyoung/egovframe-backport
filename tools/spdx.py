"""검증 SBOM 이력 한 시점을 두 계열의 SPDX 2.3 JSON으로 내보내거나 대조한다."""

import argparse
import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from . import phase2, provenance, sbom_history


FILES = {line: f'verification-resolved-{line}.spdx.json' for line in sbom_history.FILES}
DOCUMENT = 'SPDXRef-DOCUMENT'


def _package(item, matched):
    purl = item['purl']
    status = '배포 JAR 일치' if purl in matched else '배포 대조 범위 밖'
    return {
        'SPDXID': 'SPDXRef-Jar-' + hashlib.sha256(purl.encode()).hexdigest(),
        'name': item['name'], 'versionInfo': item['version'], 'primaryPackagePurpose': 'LIBRARY',
        'externalRefs': [{'referenceCategory': 'PACKAGE-MANAGER', 'referenceType': 'purl',
                          'referenceLocator': purl}],
        'checksums': [{'algorithm': 'SHA256', 'checksumValue': item['hashes'][0]['content']}],
        'filesAnalyzed': False, 'downloadLocation': 'NOASSERTION',
        'licenseDeclared': 'NOASSERTION', 'licenseConcluded': 'NOASSERTION', 'copyrightText': 'NOASSERTION',
        'comment': f"CycloneDX scope: {item['scope']} · {status}",
    }


def _document(directory, line, snapshot, created):
    name, receipt = sbom_history.FILES[line]
    source = directory / name
    evidence = provenance.receipt(phase2.ROOT, line, source)
    provenance.verify(directory / receipt, evidence)
    raw = source.read_bytes()
    if provenance.fingerprint(raw) != evidence['verification_resolved']:
        raise ValueError(f'{line}: 대조 중 검증 SBOM 변경')
    components = json.loads(raw)['components']
    components.sort(key=lambda item: item['purl'])
    matched = {jar['purl'] for jar in evidence['matched']}
    packages = [_package(item, matched) for item in components]
    doc = {
        'spdxVersion': 'SPDX-2.3', 'dataLicense': 'CC0-1.0', 'SPDXID': DOCUMENT,
        'name': f'egovframe-backport-verification-resolved-{line}',
        'creationInfo': {'created': created, 'creators': ['Tool: tools.spdx-1.0']},
        'comment': (f'{line} Maven 시험 클래스 경로. 운영 설치 목록이나 공식 배포 명세가 아닙니다.\n'
                    f'검증 SBOM 시점: {snapshot}\n'
                    f"{name} SHA-256: {evidence['verification_resolved']['sha256']}\n"
                    f'{receipt} SHA-256: {hashlib.sha256(provenance.encode(evidence)).hexdigest()}'),
        'packages': packages,
        'relationships': [{'spdxElementId': DOCUMENT, 'relationshipType': 'DESCRIBES',
                           'relatedSpdxElement': package['SPDXID']} for package in packages],
    }
    # 생성 시각이나 변환 내용이 달라지면 같은 시점도 별도 문서다.
    digest = hashlib.sha256(provenance.encode(doc)).hexdigest()
    doc['documentNamespace'] = f"https://spdx.org/spdxdocs/{doc['name']}-{digest}"
    return doc


def _documents(directory, snapshot, created):
    if datetime.fromisoformat(created).strftime('%Y-%m-%dT%H:%M:%SZ') != created:
        raise ValueError('생성 시각은 UTC YYYY-MM-DDTHH:MM:SSZ 형식으로 지정하세요.')
    return {line: _document(directory, line, snapshot, created) for line in FILES}


def documents(history, snapshot, created):
    """두 계열의 시점 ID·잠금·영수증을 검사해 계열별 SPDX 문서를 반환한다."""
    return _documents(sbom_history.point(history, snapshot), snapshot, created)


def from_directory(directory, created):
    """이력에 복사하지 않고 보관본의 시점 ID와 잠금·영수증을 대조한 SPDX 문서를 반환한다."""
    if directory.is_symlink():
        raise ValueError('보관본 디렉터리에 링크를 사용할 수 없습니다.')
    snapshot = sbom_history.identify(directory)
    return snapshot, _documents(directory, snapshot, created)


def _save(output, history, files):
    target = output.resolve()
    if (not target.is_relative_to(phase2.ROOT / 'build') or target.is_relative_to(history.resolve())
            or output.is_symlink() or target.exists()):
        raise ValueError('보관소 밖의 저장소 build/ 아래에 새 디렉터리를 지정하세요.')
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        pending = Path(temp) / 'spdx'
        pending.mkdir()
        for name, raw in files.items():
            (pending / name).write_bytes(raw)
        pending.rename(target)


def _verify(directory, files):
    if (directory.is_symlink() or not directory.is_dir()
            or {path.name for path in directory.iterdir()} != files.keys()):
        raise ValueError('두 계열의 SPDX 파일만 들어 있는 디렉터리가 필요합니다.')
    for name, raw in files.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != raw:
            raise ValueError(f'{name}: 검증 SBOM에서 재생성한 SPDX와 불일치')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--history', type=Path, required=True, help='검증 SBOM 보관소')
    parser.add_argument('--snapshot', required=True, help='보관한 시점 ID')
    parser.add_argument('--created', required=True, help='SPDX 최초 생성 시각 (UTC YYYY-MM-DDTHH:MM:SSZ)')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='두 파일을 쓸 새 디렉터리')
    action.add_argument('--verify', type=Path, help='재생성 결과와 대조할 SPDX 디렉터리')
    args = parser.parse_args(argv)
    try:
        docs = documents(args.history, args.snapshot, args.created)
        files = {FILES[line]: provenance.encode(doc) for line, doc in docs.items()}
        if args.output:
            _save(args.output, args.history, files)
        else:
            _verify(args.verify, files)
    except (OSError, csv.Error, KeyError, IndexError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(1, f'SPDX 변환·대조 실패: {exc}\n')
    print(f"SPDX 2.3 {'생성' if args.output else '일치'} · 검증 SBOM 시점 {args.snapshot}")
    for line, doc in docs.items():
        print(f"{line}: JAR {len(doc['packages'])}개 · SHA-256 {hashlib.sha256(files[FILES[line]]).hexdigest()}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
