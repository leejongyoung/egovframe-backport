"""12차 35묶음별로 소스 첫 주석 단서와 no-clue의 모든 파일 위치를 대조한다."""

import argparse
import csv
import hashlib
import io
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from tools import cache, license_evidence, phase2

BASE = phase2.ROOT / 'build/phase12/41'
OUTPUT = phase2.ROOT / 'build/phase13/42'
# 번호는 이 판본의 행 순서에만 유효하다.
GROUPS_SHA256 = 'c3e81e26ad1eae538bbadd736d9a8b702281e0b1287ad1a238d7134573052d3d'
EVIDENCE_SHA256 = '8505ff0c62f46cec5b112e753c33f0d50449b1ae73083be235745327c6c9bf97'
IDENTITY = ('phase12_group', 'cohort', 'active_lines', 'priority')
KINDS = ('package-info.java', 'package-info.groovy', 'antlr-marker', 'no-leading-comment', 'other')
FINDINGS = ('apache-phrases', 'other-clues', 'no-clue')
ANTLR = re.compile(rb'// Generated from ([\w/-]+\.g4) by ANTLR (\d+\.\d+\.\d+)\r?(?:\n|$)')


def snapshot(path, digest):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'{path}: 12차 보관표와 다릅니다. 묶음 번호를 재사용하지 마세요.')
        stream.seek(0)
        with io.TextIOWrapper(stream, encoding='utf-8', newline='') as text:
            yield from csv.DictReader(text, strict=True)


def describe(path, raw):
    """파일명과 맨 앞의 생성 표지만 기록한다. 실제 생성 방식이나 권리는 추정하지 않는다."""
    name = path.rsplit('/', 1)[-1]
    if name in ('package-info.java', 'package-info.groovy'):
        return name, '', ''
    leading = raw.removeprefix(b'\xef\xbb\xbf').lstrip()
    if marker := ANTLR.match(leading):
        return 'antlr-marker', marker[1].decode('ascii'), marker[2].decode('ascii')
    return ('other' if leading.startswith((b'//', b'/*')) else 'no-leading-comment'), '', ''


def inspect_group(repository, number, group, pins, writer):
    line = group['active_lines']
    cohort = 'historical' if not line else ('priority' if group['priority'] == 'reconcile' else 'current-other')
    identity = (f'{number:02}', cohort, line, group['priority'])
    counts = Counter()
    members = group['members'].split(';')
    if len(members) != int(group['modules']) or group['tag_check'] != 'replayed':
        raise ValueError(f'{number}: 태그·구성원 대조 실패')
    for name in members:
        pin = pins.pop(name, None)
        if pin is None:
            raise ValueError(f'{name}: 중복 또는 원장에 없는 좌표')

        def record(path, digest, raw):
            kind, grammar, version = describe(path, raw)
            counts[kind] += 1
            writer.writerow((*identity, *pin.gav, pin.sha256, path, digest, kind, grammar, version))

        findings = set()
        for finding, _, files, _, _ in license_evidence.source_headers(
                repository, pin.gav, pin.sha256, on_no_clue=record):
            findings.add(finding)
            counts[finding] += files
        if findings != set(group['source_findings'].split(';')):
            raise ValueError(f'{name}: 소스 누락 또는 12차 첫 주석 분류와 불일치')
    return (*identity, len(members), *(counts[k] for k in (*FINDINGS, *KINDS)),
            group['review_routes'], group['source_tasks'])


def export(repository):
    pins = {':'.join(p.gav): p for p in cache.pins(phase2.ROOT, None, False)}
    recorded = {':'.join(row[k] for k in phase2.GAV): row['sources_sha256']
                for row in snapshot(BASE / 'license-evidence.csv', EVIDENCE_SHA256)}
    if recorded.keys() != pins.keys() or any(pins[k].sha256 != sha for k, sha in recorded.items()):
        raise ValueError('12차 소스 JAR 목록·SHA-256과 현재 원장 불일치')
    if OUTPUT.resolve() != OUTPUT or OUTPUT.is_relative_to(repository.resolve()):
        raise ValueError('결과 디렉터리를 캐시·링크와 분리하세요.')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as temp:
        summary = Path(temp) / 'group-evidence.csv'
        details = Path(temp) / 'no-clue.csv'
        with (summary.open('w', encoding='utf-8', newline='') as groups,
              details.open('w', encoding='utf-8', newline='') as files):
            table = csv.writer(groups, lineterminator='\n')
            table.writerow((*IDENTITY, 'modules', *FINDINGS, *KINDS, 'review_routes', 'source_tasks'))
            entries = csv.writer(files, lineterminator='\n')
            entries.writerow((*IDENTITY, *phase2.GAV, 'sources_sha256', 'source_entry', 'file_sha256',
                              'kind', 'grammar_hint', 'antlr_version_hint'))
            for n, group in enumerate(snapshot(BASE / 'review-groups.csv', GROUPS_SHA256), 1):
                table.writerow(inspect_group(repository, n, group, pins, entries))
        if pins:
            raise ValueError('검토 묶음에 없는 소스 JAR')
        for path in (details, summary):
            path.replace(OUTPUT / path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    args = parser.parse_args()
    try:
        export(args.repository)
    except (OSError, ValueError, csv.Error, BadZipFile) as exc:
        parser.error(str(exc))
    print(f'{OUTPUT}: 묶음·파일 대조 완료 (권리 판단 아님)')


if __name__ == '__main__':
    main()
