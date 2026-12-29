"""귀속 조사에서 확인한 두 JAR의 고지 본문과 연도 있는 저작권 행을 대조한다."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from tools import attribution, notices

COPYRIGHT = re.compile(r'\bcopyright\s+(?:\(c\)\s*)?\[?\d{4}|©\s*\d{4}', re.I)
KINDS = ('license', 'notice', 'copyright')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def entries(path, texts):
    result = {kind: [] for kind in KINDS}
    if not texts:
        return result
    with ZipFile(path) as jar:
        for item in texts.split(';'):
            kind, name, expected, _ = item.split(':')
            with jar.open(name) as stream:
                raw = stream.read(notices.MAX_TEXT + 1)
            if len(raw) > notices.MAX_TEXT or digest(raw) != expected:
                raise ValueError(f'{path.name}: {name} 본문 SHA-256 또는 크기 불일치')
            text = raw.decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')
            result[kind].append({'path': name, 'raw_sha256': expected, 'sha256': digest(text.encode())})
            for number, line in enumerate(text.splitlines(), 1):
                if COPYRIGHT.search(line):
                    result['copyright'].append({'path': name, 'line': number, 'sha256': digest(line.encode())})
    return result


def compare(binary, sources):
    if not binary:
        return 'sources-only' if sources else 'absent'
    if not sources:
        return 'binary-only'
    left, right = (Counter(item['sha256'] for item in side) for side in (binary, sources))
    if left == right:
        return 'equal'
    if left > right:
        return 'binary-extra'
    if right > left:
        return 'sources-extra'
    return 'conflict'


def records(repository):
    for values in attribution.records(repository):
        row = dict(zip(attribution.HEADER, values, strict=True))
        group, artifact, version = values[:3]
        gav = ':'.join(values[:3])
        folder = repository / group.replace('.', '/') / artifact / version
        pair = {'gav': gav, 'evidence_gaps': row['evidence_gaps'], 'component_hints': row['component_hints']}
        for label, suffix in (('binary', '.jar'), ('sources', '-sources.jar')):
            if 'unknown' in (row[f'{label}_license'], row[f'{label}_notice']):
                raise ValueError(f'{gav}: {label} 고지 조사 불가')
            path = folder / f'{artifact}-{version}{suffix}'
            pair[label] = {'jar_sha256': row[f'{label}_sha256'], **entries(path, row[f'{label}_texts'])}
        pair['comparison'] = {kind: compare(pair['binary'][kind], pair['sources'][kind]) for kind in KINDS}
        yield pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        pairs = list(records(args.repository))
        summary = {kind: Counter(pair['comparison'][kind] for pair in pairs) for kind in KINDS}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('w', encoding='utf-8') as stream:
            json.dump({'summary': summary, 'pairs': pairs}, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write('\n')
    except (OSError, ValueError, BadZipFile, ParseError) as exc:
        parser.exit(1, f'고지 대조 실패: {exc}\n')


if __name__ == '__main__':
    main()
