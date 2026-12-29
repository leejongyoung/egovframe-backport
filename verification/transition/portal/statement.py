"""포털 WAR와 소스·시험 스타터·SBOM 및 영속 DB 전환 기록을 연결한 미서명 관측서를 작성하거나 대조한다."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import BadZipFile
import zlib

from tools import attestation, phase2, provenance
from tools.sbom import hashes, sha256
from verification.transition.starters import run as starters
from . import run as portal, sbom
from .persistent import run as persistent


FREEZE_ROOT = phase2.ROOT / 'build/phase15/51'
ROOT = phase2.ROOT / 'build/phase14/50'
LEGACY_ROOT = phase2.ROOT / 'build/phase13/39'
LEGACY_TYPE = 'urn:egovframe-backport:portal-observation:v1'
PREDICATE_TYPE = 'urn:egovframe-backport:portal-observation:v2'
FREEZE_TYPE = 'urn:egovframe-backport:portal-observation:v3'
FILENAME = 'statement.json'


def checked_inventory(work, directory, runs, packages):
    # 최초 생성 시각 하나만 입력으로 쓴다. 명세·영수증이 서로 일치하는 것만으로는 부족하다.
    raw = attestation.regular(directory / 'baseline' / sbom.RECEIPT, 'SBOM 영수증').read_bytes()
    receipt = json.loads(raw, object_pairs_hook=provenance.unique_object)
    if not isinstance(receipt, dict):
        raise ValueError('포털 SBOM 영수증 형식 불일치')
    files = {phase: sbom.documents(work, phase, receipt.get('created')) for phase in portal.PHASES}
    sbom.verify(directory, files)
    inventory = {}
    for row in runs:
        phase = row['phase']
        bundle = files[phase]
        bom = json.loads(bundle[sbom.CDX])
        if bom['metadata']['component']['hashes'] != hashes(row['war_sha256']):
            raise ValueError(f'{phase}: 시험한 WAR와 SBOM 대상 불일치')
        # 같은 바이트가 다른 Maven 좌표로 해석돼도 시험 스타터의 출처가 아니다.
        by_purl = {item['purl']: item for item in bom['components']}
        for name, digest in packages[phase].items():
            item = by_purl.get(f'pkg:maven/org.egovframe.backport/trial-{name}@1')
            location = f'WEB-INF/lib/trial-{name}-1.jar'
            if (not item or item['hashes'] != hashes(digest)
                    or item['evidence']['occurrences'] != [{'location': location}]):
                raise ValueError(f'{phase}/{name}: 시험 스타터와 SBOM 좌표·경로·해시 불일치')
        info = json.loads(bundle[sbom.RECEIPT])
        inventory[phase] = {'created': info['created'], 'dependencies': info['dependencies'],
                            'files': {**info['files'], sbom.RECEIPT: provenance.fingerprint(bundle[sbom.RECEIPT])}}
    return inventory


def staged_pom(repository, artifact, path):
    raw = attestation.regular(path, '시험 POM').read_bytes()
    installed = repository / portal.GROUP / artifact / '1' / f'{artifact}-1.pom'
    if attestation.regular(installed, '포털 전용 저장소 POM').read_bytes() != raw:
        raise ValueError(f'{artifact}: 시험 POM과 포털 전용 저장소 POM 불일치')
    return provenance.fingerprint(raw)


def checked_persistence(work, directory, runs):
    # 포털에서 이미 재계산한 두 WAR 해시를 사용한다. 영수증에 적힌 해시로 대체하지 않는다.
    hashes = {row['phase']: row['war_sha256'] for row in runs}
    raw = attestation.regular(directory / 'receipt.json', '영속 DB 실행 영수증').read_bytes()
    evidence = persistent.collect(directory, work, hashes)
    if not evidence['complete'] or raw != provenance.encode(evidence):
        raise ValueError('세 DB의 전환·복원 기록과 두 WAR에 연결된 영수증이 필요합니다.')
    return {'receipt': provenance.fingerprint(raw), 'records': evidence['records'], 'war_sha256': hashes}


def freeze_proof(work, runs, evidence, raw):
    hashes = {row['phase']: row['war_sha256'] for row in runs}
    if (not evidence['complete'] or evidence['run'] != work.name or evidence['war_sha256'] != hashes
            or evidence['release'] != 'HOLD' or raw != provenance.encode(evidence)):
        raise ValueError('같은 실행의 두 WAR로 완료한 쓰기 중지·복귀 기록과 영수증이 필요합니다.')
    return {'receipt': provenance.fingerprint(raw), 'run': work.name, 'war_sha256': hashes,
            'trials': evidence['trials']}


def statements(work, source, directory, persistence=None, *, freeze_run=None):
    if persistence is not None and freeze_run is not None:
        raise ValueError('기존 복원 시험과 쓰기 중지·복귀 시험은 별도 관측서로 대조하세요.')
    work = work.resolve(strict=True)
    if work.parent != portal.BASE or not work.name.startswith('run-'):
        raise ValueError('포털 통합 실행 디렉터리를 지정하세요.')
    # 관측서나 영수증에서 스타터 경로를 선택하지 않는다.
    source, packages = portal.trial_inputs(source)
    evidence = portal.collect(work, source, packages)
    results = attestation.regular(work / 'results.json', '포털 실행 기록').read_bytes()
    if results != provenance.encode(evidence) or not all(row['passed'] for row in evidence['runs']):
        raise ValueError('두 판의 성공한 포털 실행 기록과 재계산 결과가 일치해야 합니다.')
    inventory = checked_inventory(work, directory, evidence['runs'], packages)
    kind, proof = LEGACY_TYPE, {}
    if freeze_run is not None:
        from .persistent import freeze

        raw = attestation.regular(freeze_run / 'receipt.json', '쓰기 중지·복귀 영수증').read_bytes()
        verified = freeze.verify(freeze_run, work)
        kind, proof = FREEZE_TYPE, {'freeze': freeze_proof(work, evidence['runs'], verified, raw)}
    elif persistence is not None:
        kind, proof = PREDICATE_TYPE, {'persistence': checked_persistence(work, persistence, evidence['runs'])}
    trial_results = attestation.regular(source / 'results.json', '스타터 실행 기록').read_bytes()
    files = {}
    for row in evidence['runs']:
        phase = row['phase']
        module = work / phase / 'portal'
        repository = portal.BASE / phase / 'repository'
        war = attestation.regular(module / 'target/portal-1.war', '포털 WAR')
        inputs = {}
        for name, digest in packages[phase].items():
            trial = source / phase / name
            inputs[name] = {
                'jar_sha256': digest, 'original_src_sha256': starters.SOURCES[name],
                'trial_src_sha256': starters.tree_digest(trial / 'src'),
                'module_pom': staged_pom(repository, f'trial-{name}', trial / 'pom.xml'),
            }
        statement = {
            '_type': attestation.STATEMENT,
            'predicateType': kind,
            'subject': [{'name': war.relative_to(work).as_posix(), 'digest': {'sha256': row['war_sha256']}}],
            'predicate': {
                'status': 'UNSIGNED', 'release': 'HOLD', 'phase': phase, 'boot': row['boot'],
                'src_sha256': evidence['src_sha256'], 'war_bytes': war.stat().st_size,
                'module_pom': provenance.fingerprint(attestation.regular(module / 'pom.xml', '포털 POM').read_bytes()),
                'parent_pom': staged_pom(repository, 'transition', module.parent / 'pom.xml'),
                'starter_revision': evidence['revision'], 'starters': inputs,
                'starter_results': provenance.fingerprint(trial_results),
                'results': provenance.fingerprint(results), 'counts': row['counts'],
                'classpath_sha256': sha256(module / 'target/classpath.txt'), 'sbom': inventory[phase],
                **proof,
            },
        }
        files[phase] = provenance.encode(statement)
    return files


def input_options(parser, *, required):
    parser.add_argument('--run', type=Path, required=required, help='포털 통합 실행 디렉터리')
    parser.add_argument('--starters', type=Path, required=required, help='같은 실행에 사용한 네 스타터의 실행 디렉터리')
    parser.add_argument('--sbom', type=Path, required=required, help='두 판의 포털 SBOM 디렉터리')
    recovery = parser.add_mutually_exclusive_group()
    recovery.add_argument('--persistence', type=Path, help='세 영속 DB의 전환·복원 실행 디렉터리 (v2)')
    recovery.add_argument('--freeze-run', type=Path, help='쓰기 중지·복귀 전체 실행 디렉터리 (v3)')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    input_options(parser, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='새 관측서 디렉터리')
    action.add_argument('--verify', type=Path, help='재계산 결과와 대조할 관측서 디렉터리')
    args = parser.parse_args(argv)
    try:
        if args.output:
            target = args.output.resolve()
            root = FREEZE_ROOT if args.freeze_run else ROOT if args.persistence else LEGACY_ROOT
            if root not in target.parents or args.output.absolute() != target or target.exists():
                raise ValueError(f'{root.relative_to(phase2.ROOT)} 아래 새 출력 디렉터리가 필요합니다.')
        files = statements(args.run, args.starters, args.sbom, args.persistence, freeze_run=args.freeze_run)
        if args.output:
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as staging:
                pending = Path(staging) / 'portal'
                for phase, raw in files.items():
                    (pending / phase).mkdir(parents=True)
                    (pending / phase / FILENAME).write_bytes(raw)
                pending.rename(target)
        else:
            for phase, raw in files.items():
                attestation.check(args.verify / phase / FILENAME, raw)
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError, ET.ParseError, BadZipFile, zlib.error) as exc:
        parser.exit(1, f'포털 관측서 처리 실패 · HOLD: {exc}\n')
    for phase, raw in files.items():
        print(f"{phase}/{FILENAME} SHA-256: {provenance.fingerprint(raw)['sha256']} · UNSIGNED · HOLD")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
