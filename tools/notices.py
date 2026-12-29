"""고정한 소스·바이너리 JAR의 라이선스와 고지 본문을 오프라인에서 대조한다."""

import argparse
import csv
import hashlib
import re
import zlib
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile

from tools import phase2
from tools.sources import NOTICE

HEADER = (*phase2.GAV, 'jar', 'jar_sha256', 'kind', 'status', 'entry', 'text_sha256',
          'identifier', 'copyright_lines', 'review')
MAX_JAR = 32 << 20
MAX_TEXT = 256 << 10
MAX_FILES = 16
TEXT = re.compile(r'(?:[a-z0-9]+[-_])?(license|licence|notice|copying|copyright)(?:\.(?:txt|md))?', re.I | re.ASCII)
SAFE_PATH = re.compile(r'[a-zA-Z0-9_][a-zA-Z0-9_./-]*')


def summarize(text):
    normalized = ' '.join(text.lower().split())
    apache = re.search(r'\bapache license,? (?:version |v)2\.0\b', normalized)
    copyrights = sum(bool(re.search(r'\bcopyright\s+(?:\(c\)\s*)?\[?\d{4}|©\s*\d{4}', line, re.I))
                     for line in text.splitlines())
    review = []
    for phrase, label in (
        ('a copy of this license', 'license-copy'),
        ('modified files to carry prominent notices', 'mark-changes'),
        ('retain, in the source form', 'retain-source-notices'),
        ('readable copy of the attribution notices', 'notice-attribution'),
        ('redistributions of source code must retain', 'retain-source-terms'),
        ('redistributions in binary form must reproduce', 'reproduce-binary-terms'),
        ('endorse or promote', 'no-endorsement'),
        ('subcomponent', 'components'),
        ('under the epl', 'conditional-source'),
    ):
        if phrase in normalized:
            review.append(label)
    return 'Apache-2.0' if apache else 'unidentified', copyrights, ';'.join(review)


def inspect_jar(stream):
    result = {'license': [], 'notice': []}
    with ZipFile(stream) as archive:
        seen = set()
        for info in archive.infolist():
            if info.is_dir():
                continue
            path = info.filename
            name = path.rsplit('/', 1)[-1]
            match = TEXT.fullmatch(name)
            if not match and not NOTICE.fullmatch(name):
                continue
            if len(seen) >= MAX_FILES or path in seen or not SAFE_PATH.fullmatch(path) or '..' in path.split('/'):
                raise ValueError('고지 항목 수·중복·경로 확인 필요')
            seen.add(path)
            stem = match[1].lower() if match else name[:6].lower()
            kind = 'notice' if stem in ('notice', 'copyright') else 'license'
            if not match or info.file_size > MAX_TEXT or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                result[kind].append(('unknown', path, '', '', '', 'unsupported'))
                continue
            with archive.open(info) as source:
                raw = source.read(MAX_TEXT + 1)
            if len(raw) != info.file_size:
                raise BadZipFile('고지 크기 불일치')
            digest = hashlib.sha256(raw).hexdigest()
            try:
                text = raw.decode('utf-8-sig')
            except UnicodeDecodeError:
                text = ''
            if not text.strip() or '\x00' in text:
                result[kind].append(('unknown', path, digest, '', '', 'unreadable'))
            else:
                result[kind].append(('present', path, digest, *summarize(text)))
    for kind, entries in result.items():
        if not entries:
            yield kind, 'absent', '', '', '', '', ''
        for entry in sorted(entries, key=lambda row: row[1]):
            yield kind, *entry


def audit(path, pin):
    reason = 'cache-or-archive'
    if pin['status'] == 'found':
        try:
            with path.open('rb') as stream:
                if stream.seek(0, 2) > MAX_JAR:
                    raise ValueError(f'{path.name}: JAR 크기 제한 초과')
                stream.seek(0)
                if hashlib.file_digest(stream, 'sha256').hexdigest() != pin['sha256']:
                    raise ValueError(f'{path.name}: JAR SHA-256 불일치')
                stream.seek(0)
                yield from inspect_jar(stream)
                return
        except (OSError, BadZipFile, RuntimeError, EOFError, UnicodeDecodeError, zlib.error):
            pass
    else:
        reason = 'not-pinned'
    for kind in ('license', 'notice'):
        yield kind, 'unknown', '', '', '', '', reason


def records(repository):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = phase2.coordinates(phase2.ROOT / 'artifacts/coordinates.csv', tags)
    tables = {label: phase2.evidence(phase2.ROOT, suffix, pins)
              for label, suffix in [('binary', '.jar'), ('sources', '-sources.jar')]}
    for key in sorted(pins):
        for label, ledger in tables.items():
            pin = ledger[key]
            if pin['status'] == 'not-applicable':
                continue
            path = repository / pin['url'].removeprefix(phase2.MAVEN)
            for entry in audit(path, pin):
                yield *key, label, pin['sha256'], *entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not args.repository.is_dir():
        parser.error('로컬 Maven 저장소를 지정하세요.')
    try:
        rows = list(records(args.repository))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(HEADER)
            writer.writerows(rows)
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(1, f'고지 조사 실패: {exc}\n')


if __name__ == '__main__':
    main()
