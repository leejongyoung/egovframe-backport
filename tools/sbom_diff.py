"""Compare tools.sbom Maven inventories without resolving dependencies."""

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote


DIGEST_LENGTH = {
    'MD5': 32, 'SHA-1': 40, 'BLAKE3': 64,
    **{f'{family}-{bits}': bits // 4 for family in ('SHA', 'SHA3', 'BLAKE2b') for bits in (256, 384, 512)},
}


@dataclass
class Component:
    hashes: dict[str, str]
    licenses: tuple[str, ...]
    scope: str


@dataclass
class Inventory:
    kind: str
    line: str
    modules: dict[str, dict[str, Component]]


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'JSON 키 중복: {key}')
        obj[key] = value
    return obj


def text(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{key}: 비어 있지 않은 문자열이 필요합니다.')
    return value


def records(obj, key, *, required=False):
    values = obj.get(key, None if required else [])
    if not isinstance(values, list) or not all(isinstance(v, dict) for v in values):
        raise ValueError(f'{key}: 객체 배열이 필요합니다.')
    return values


def coordinate(item):
    group, name, version = (text(item, key) for key in ('group', 'name', 'version'))
    purl = unquote(text(item, 'purl'), errors='strict')
    base, separator, classifier = purl.partition('?classifier=')
    parts = [group, name, version]
    if separator:
        parts.append(classifier)
    if (base != f'pkg:maven/{group}/{name}@{version}' or
            not all(re.fullmatch(r'[\w.+-]+', part) for part in parts)):
        raise ValueError(f'{group}:{name}:{version}: Maven JAR 좌표와 PURL을 확인하세요.')
    module = f'{group}:{name}' + (f':{classifier}' if classifier else '')
    return module, version


def hashes(item):
    result = {}
    for entry in records(item, 'hashes'):
        algorithm = text(entry, 'alg')
        digest = text(entry, 'content').lower()
        if algorithm in result:
            raise ValueError(f'해시 알고리즘 중복: {algorithm}')
        if len(digest) != DIGEST_LENGTH.get(algorithm) or not re.fullmatch('[0-9a-f]+', digest):
            raise ValueError(f'{algorithm}: 해시 형식 오류')
        result[algorithm] = digest
    return result


def licenses(item):
    declarations = []
    choices = records(item, 'licenses')
    for choice in choices:
        if 'expression' in choice and len(choices) == 1 and 'license' not in choice:
            entry, fields = choice, ['expression']
        else:
            entry = choice.get('license')
            if (not isinstance(entry, dict) or 'expression' in choice or
                    ('id' in entry) == ('name' in entry)):
                raise ValueError('라이선스 이름·ID 또는 SPDX 표현식이 필요합니다.')
            fields = ['id' if 'id' in entry else 'name']
            if 'url' in entry:
                fields.append('url')
        if 'acknowledgement' in entry:
            fields.append('acknowledgement')
        declaration = {key: text(entry, key) for key in fields}
        declarations.append(json.dumps(declaration, ensure_ascii=False))
    return tuple(sorted(declarations))


def load(path):
    bom = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    if not isinstance(bom, dict) or bom.get('bomFormat') != 'CycloneDX' or bom.get('specVersion') != '1.6':
        raise ValueError('CycloneDX 1.6 JSON이 필요합니다.')
    metadata = bom.get('metadata')
    if not isinstance(metadata, dict):
        raise ValueError('metadata가 필요합니다.')
    props = {}
    for entry in records(metadata, 'properties'):
        key = text(entry, 'name')
        if key in ('egov:inventory', 'egov:line'):
            if key in props:
                raise ValueError(f'목록 속성 중복: {key}')
            props[key] = text(entry, 'value')
    kind = text(props, 'egov:inventory')
    if kind not in ('managed', 'verification-resolved'):
        raise ValueError(f'알 수 없는 목록 종류: {kind}')
    inventory = Inventory(kind, text(props, 'egov:line'), {})
    refs = set()
    for item in records(bom, 'components', required=True):
        if item.get('type') != 'library' or item.get('components'):
            raise ValueError('중첩 없는 Maven 라이브러리 목록이 필요합니다.')
        module, version = coordinate(item)
        versions = inventory.modules.setdefault(module, {})
        if version in versions:
            raise ValueError(f'좌표 중복: {module}@{version}')
        if 'bom-ref' in item:
            ref = text(item, 'bom-ref')
            if ref in refs:
                raise ValueError(f'bom-ref 중복: {ref}')
            refs.add(ref)
        scope = item.get('scope', '')
        if 'scope' in item and scope not in ('excluded', 'optional', 'required'):
            raise ValueError(f'{module}@{version}: scope 오류')
        versions[version] = Component(hashes(item), licenses(item), scope)
    return inventory


def cell(value):
    # Keep data inside one Markdown table cell, including URLs and license names.
    value = value.replace('`', r'\u0060').replace('|', r'\|')
    return '`' + value.replace('\r', r'\r').replace('\n', r'\n') + '`'


def listing(values):
    return '<br>'.join(cell(v) for v in sorted(values)) or '—'


def summary(label, inventory):
    scopes = Counter()
    hashed = licensed = 0
    for versions in inventory.modules.values():
        for item in versions.values():
            scopes[item.scope or '미기재'] += 1
            hashed += bool(item.hashes)
            licensed += bool(item.licenses)
    scope = ', '.join(f'{key} {scopes[key]}' for key in sorted(scopes)) or '—'
    return (f'| {label} | {inventory.kind} | {cell(inventory.line)} | {len(inventory.modules)} | '
            f'{scopes.total()} | {hashed} | {licensed} | {scope} |')


def declarations(module, label, items, versions):
    for version in sorted(versions):
        item = items[version]
        yield (f'| {cell(module)} | {label} | {cell(version)} | '
               f'{listing(item.licenses)} | {item.scope or "미기재"} |')


def report(before, after, allow_mixed=False):
    mixed = before.kind != after.kind
    if mixed and not allow_mixed:
        raise ValueError('관리 목록과 검증 목록은 서로 다릅니다. 대조하려면 --allow-mixed를 지정하세요.')
    lines = ['# CycloneDX 1.6 구성 요소 비교', '',
             '기준과 비교 목록의 차이입니다. 업그레이드, 운영 설치 여부나 보안 조치 효과를 판정하지 않습니다.', '']
    if mixed:
        lines.extend(['> **목록 종류가 다릅니다.** 관리 후보와 검증 클래스 경로는 수집 범위가 다릅니다.', ''])
    lines.extend(['| 입력 | 종류 | 계열 | 모듈 | 좌표 | 해시 기재 | 라이선스 기재 | scope |',
                  '| --- | --- | --- | ---: | ---: | ---: | ---: | --- |',
                  summary('기준', before), summary('비교', after), ''])
    versions = []
    details = []
    snapshots = []
    removed = added = shared = comparable = drift = 0
    for module in sorted(before.modules.keys() | after.modules.keys()):
        left = before.modules.get(module, {})
        right = after.modules.get(module, {})
        old, new = left.keys() - right.keys(), right.keys() - left.keys()
        common = left.keys() & right.keys()
        removed += len(old)
        added += len(new)
        shared += len(common)
        versions.append(f'| {cell(module)} | {listing(old)} | {listing(common)} | {listing(new)} |')
        if old and new:
            # Versions have no reliable one-to-one correspondence. Show their declarations side by side.
            variants = {(items[v].licenses, items[v].scope)
                        for items, keys in ((left, old), (right, new)) for v in keys}
            if len(variants) > 1:
                snapshots.extend(declarations(module, '제거', left, old))
                snapshots.extend(declarations(module, '추가', right, new))
        for version in sorted(common):
            a, b = left[version], right[version]
            key = cell(f'{module}@{version}')
            comparable += not a.hashes.keys().isdisjoint(b.hashes)
            mismatch = False
            for alg in sorted(a.hashes.keys() | b.hashes.keys()):
                x, y = a.hashes.get(alg), b.hashes.get(alg)
                if x != y:
                    mismatch |= bool(x and y)
                    label = '해시 불일치' if x and y else '해시 기재 차이'
                    details.append(f'| {key} | {alg} {label} | {x or "미기재"} | {y or "미기재"} |')
            drift += mismatch
            if a.licenses != b.licenses:
                details.append(f'| {key} | 라이선스 | {listing(a.licenses)} | {listing(b.licenses)} |')
            if a.scope != b.scope:
                details.append(f'| {key} | scope | {a.scope or "미기재"} | {b.scope or "미기재"} |')
    lines.extend([f'- 좌표: 제거 {removed}개 · 공통 {shared}개 · 추가 {added}개',
                  f'- 공통 좌표 중 동일 알고리즘으로 해시 비교 가능 {comparable}개 · 불일치 {drift}개',
                  '', '## 공통 좌표의 기록 차이', ''])
    if details:
        lines.extend(['| 모듈@버전 | 항목 | 기준 | 비교 |', '| --- | --- | --- | --- |', *details])
    else:
        lines.append('기록 차이 없음.' if shared else '공통 좌표가 없어 비교하지 않았습니다.')
    if snapshots:
        lines.extend(['', '## 제거·추가 버전의 선언이 서로 다른 모듈', '',
                      '버전끼리 짝짓지 않고 각 기록을 표시합니다.', '',
                      '| 모듈 | 구분 | 버전 | 라이선스 | scope |', '| --- | --- | --- | --- | --- |',
                      *snapshots])
    lines.extend(['', '## 모듈별 버전 구성', '',
                  '| group:artifact[:classifier] | 제거 (기준에만) | 공통 | 추가 (비교에만) |',
                  '| --- | --- | --- | --- |', *versions])
    return '\n'.join(lines) + '\n', bool(removed or added or details)


def main(argv=None):
    parser = argparse.ArgumentParser(description='관리 또는 검증용 Maven SBOM 두 개를 오프라인에서 비교')
    parser.add_argument('before', type=Path, metavar='BEFORE')
    parser.add_argument('after', type=Path, metavar='AFTER')
    parser.add_argument('--output', type=Path, required=True, help='Markdown 보고서 경로')
    parser.add_argument('--strict', action='store_true', help='좌표 또는 비교 항목이 다르면 보고서 작성 후 1로 종료')
    parser.add_argument('--allow-mixed', action='store_true', help='관리 목록과 검증 목록의 대조를 허용')
    args = parser.parse_args(argv)
    try:
        result, changed = report(load(args.before), load(args.after), args.allow_mixed)
        if args.output.exists() and any(args.output.samefile(p) for p in (args.before, args.after)):
            raise ValueError('입력 파일과 다른 출력 경로를 지정하세요.')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding='utf-8', newline='\n')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print('SBOM 비교: 차이 있음' if changed else 'SBOM 비교: 비교 항목 차이 없음')
    return int(args.strict and changed)


if __name__ == '__main__':
    raise SystemExit(main())
