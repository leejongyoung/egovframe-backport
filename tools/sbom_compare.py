"""실행 순서대로 두 계열의 시험용 CycloneDX·SPDX와 빌드 영수증을 재대조한다."""

import argparse
import csv
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from . import phase2, provenance, sbom_diff, sbom_history, sbom_pair, spdx


def _inventory(directory, line, files):
    cdx, receipt = sbom_history.FILES[line]
    evidence = json.loads((directory / receipt).read_bytes())
    packages = json.loads((directory / spdx.FILES[line]).read_bytes())['packages']
    checksums = {p['externalRefs'][0]['referenceLocator']: (p['versionInfo'], p['checksums'][0]['checksumValue'])
                 for p in packages}
    observed = {jar['purl']: jar['sha256'] for group in ('matched', 'out_of_scope') for jar in evidence[group]}
    components = json.loads((directory / cdx).read_bytes())['components']
    inventory = {}
    for item in components:
        module, version = sbom_diff.coordinate(item)
        purl, digest = item['purl'], item['hashes'][0]['content']
        if checksums.get(purl) != (version, digest) or observed.get(purl) != digest:
            raise ValueError(f'{line}: CycloneDX·SPDX·영수증 좌표 또는 SHA-256 불일치: {purl}')
        inventory[module] = {'version': version, 'purl': purl, 'sha256': digest}
    if not len(inventory) == len(components) == len(checksums) == len(packages) == len(observed):
        raise ValueError(f'{line}: CycloneDX·SPDX·영수증 구성 수 불일치')
    summary = {'jars': len(inventory), 'matched': len(evidence['matched']),
               'out_of_scope': len(evidence['out_of_scope']), 'tag': evidence['tag'],
               'runtime_pom': evidence['runtime_pom']['sha256'], 'evidence_lock': evidence['evidence_lock']['sha256'],
               'cyclonedx': files[cdx]['sha256'], 'spdx': files[spdx.FILES[line]]['sha256'],
               'receipt': files[receipt]['sha256']}
    return summary, inventory


def _record(label, mode, source, pair, created, scratch):
    if mode not in ('local', 'parity'):
        raise ValueError('입력 종류는 local 또는 parity입니다.')
    with TemporaryDirectory(dir=scratch) as temp:
        expected = Path(temp) / 'pair'
        snapshot = sbom_pair.generate(source, expected, created, parity=mode == 'parity')
        sbom_pair.verify(pair, expected)
        # 확인한 보관본과 바이트가 같은 재생성본에서만 읽는다.
        raw = (expected / 'pair.json').read_bytes()
        manifest = json.loads(raw)
        record = {'build': label, 'input': manifest['input'], 'created': created, 'sbom_snapshot': snapshot,
                  'pair': provenance.fingerprint(raw)['sha256'], 'lines': {}}
        if 'reported_verification_commit' in manifest:
            record['reported_verification_commit'] = manifest['reported_verification_commit']
        inventories = {}
        for line in sbom_history.FILES:
            record['lines'][line], inventories[line] = _inventory(expected, line, manifest['files'])
    return record, inventories


def _changes(before, after, seen, label):
    result = {'added': {}, 'removed': {}, 'version_changes': {}, 'digest_conflicts': {}}
    for module in sorted(before.keys() - after.keys()):
        result['removed'][module] = before[module]
    for module, item in sorted(after.items()):
        if module not in before:
            result['added'][module] = item
        elif before[module]['version'] != item['version']:
            result['version_changes'][module] = {'before': before[module], 'after': item}
        # 중간 실행에서 빠지거나 다른 버전으로 바뀌어도 같은 PURL의 마지막 해시를 보존한다.
        purl = item['purl']
        if purl in seen:
            previous, digest = seen[purl]
            if digest != item['sha256']:
                result['digest_conflicts'][purl] = {'last_seen': previous, 'before': digest, 'after': item['sha256']}
        seen[purl] = label, item['sha256']
    return result


def report(records, output):
    if len(records) < 2:
        raise ValueError('실행 기록을 두 개 이상 지정하세요.')
    target = output.resolve()
    if output.is_symlink() or target.suffix != '.json' or phase2.ROOT / 'build' not in target.parents:
        raise ValueError('저장소 build/ 아래의 .json 파일을 지정하세요.')
    labels, roots = set(), set()
    for label, _, source, pair, _ in records:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', label) or label in labels:
            raise ValueError('고유한 실행 식별자가 필요합니다.')
        labels.add(label)
        for path in (Path(source), Path(pair)):
            root = path.resolve()
            if path.is_symlink() or not path.is_dir() or root in roots or target.is_relative_to(root):
                raise ValueError('실행별 입력과 보관본은 별도 디렉터리로, 보고서는 그 밖에 지정하세요.')
            roots.add(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    runs, transitions = [], []
    seen = {line: {} for line in sbom_history.FILES}
    previous = None
    for label, mode, source, pair, created in records:
        record, current = _record(label, mode, Path(source), Path(pair), created, target.parent)
        if previous is None:
            for line, inventory in current.items():
                seen[line] = {item['purl']: (label, item['sha256']) for item in inventory.values()}
        else:
            changes = {line: _changes(previous[line], inventory, seen[line], label)
                       for line, inventory in current.items()}
            transitions.append({'before': runs[-1]['build'], 'after': label, 'lines': changes})
        runs.append(record)
        previous = current
    return {'version': 1, 'scope': 'verification-resolved', 'decision': 'HOLD',
            'records': runs, 'transitions': transitions}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--record', action='append', nargs=5, required=True,
                        metavar=('BUILD', 'MODE', 'INPUT', 'PAIR', 'CREATED'),
                        help='식별자·local 또는 parity·실행 루트·보관본·최초 생성 시각을 순서대로 반복 지정')
    parser.add_argument('--output', type=Path, required=True, help='입력 밖의 build/ 아래 JSON 보고서')
    parser.add_argument('--strict', action='store_true', help='추가·제거·버전 변경도 1로 종료')
    args = parser.parse_args(argv)
    try:
        data = report(args.record, args.output)
        provenance.save(args.output, data)
    except (OSError, csv.Error, KeyError, IndexError, TypeError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    changed = conflict = False
    for step in data['transitions']:
        for line, delta in step['lines'].items():
            changed |= any(delta.values())
            conflict |= bool(delta['digest_conflicts'])
            print(f"{step['before']} → {step['after']} · {line}: 추가 {len(delta['added'])} · "
                  f"제거 {len(delta['removed'])} · 버전 변경 {len(delta['version_changes'])} · "
                  f"SHA-256 충돌 {len(delta['digest_conflicts'])}")
    return int(conflict or (args.strict and changed))


if __name__ == '__main__':
    raise SystemExit(main())
