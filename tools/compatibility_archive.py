"""Transfer only JUnit inputs used by the matrix and retain verified compatibility data."""

import argparse
import csv
import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from . import matrix, provenance, sbom_history, sbom_receipt, spdx, verification_summary


LEGACY = {'summary.md', 'provenance.md', *(name for pair in sbom_history.FILES.values() for name in pair)}
CURRENT = LEGACY | set(spdx.FILES.values())
LOCAL = '로컬 검증 · Actions 실행 아님'
RECORD = re.compile(
    r'# 비공식 검증용 · 배포 금지\n\n(?P<links>[^\n]+)\n\n'
    r'보관 시각: (?P<time>[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}) UTC\n\n'
    r'SBOM 시점: `(?P<point>[0-9a-f]{64})`\n(?:\n보관본: `(?P<name>[^`\n]+)`\n)?')
ACTIONS = re.compile(
    r'\[예약 실행 (?P<run>[1-9][0-9]*) · 시도 (?P<attempt>[1-9][0-9]*)\]'
    r'\((?P<base>https://github\.com/[\w.-]+/[\w.-]+)/actions/runs/(?P=run)/attempts/(?P=attempt)\)'
    r' · \[검증 커밋 `(?P<commit>[0-9a-f]{40})`\]\((?P=base)/commit/(?P=commit)\)')


def field(value, pattern):
    if not re.fullmatch(pattern, value):
        raise ValueError('검증 결과 필드 형식 오류')
    return value


def project(root):
    # Rebuild rather than redact: system properties, failure bodies, paths and
    # arbitrary output must never travel with the XML between jobs.
    if root.tag != 'testsuite':
        raise ValueError('JUnit testsuite가 필요합니다.')
    suite = re.escape(matrix.PACKAGE) + r'\w+Test'
    clean = ET.Element('testsuite', name=field(root.get('name', ''), suite))
    for key in ('tests', 'failures', 'errors', 'skipped'):
        clean.set(key, field(root.get(key, ''), r'[0-9]+'))
    if 'time' in root.attrib:
        clean.set('time', field(root.get('time'), r'[0-9]+(?:\.[0-9]+)?'))
    props = ET.SubElement(clean, 'properties')
    runtime = r'[0-9][a-zA-Z0-9._+-]*'
    for prop in root.findall('properties/property'):
        key = prop.get('name')
        if key in ('java.version', 'egov.line'):
            ET.SubElement(props, 'property', name=key, value=field(prop.get('value', ''), runtime))
    for node in root.iter('system-out'):
        for line in (node.text or '').splitlines():
            if line.strip().startswith('EGOV_TEST_RUNTIME'):
                marker = field(line.strip(), rf'EGOV_TEST_RUNTIME\s+{runtime}\s+{runtime}')
                ET.SubElement(clean, 'system-out').text = marker
    for case in root.findall('testcase'):
        item = ET.SubElement(clean, 'testcase', name=field(case.get('name', ''), r'\w+'),
                             classname=field(case.get('classname', ''), suite))
        for tag in matrix.OUTCOMES:
            if case.find(tag) is not None:
                ET.SubElement(item, tag)
    return clean


def reports(source, output):
    output.mkdir(parents=True)
    for path in source.glob('TEST-*.xml'):
        clean = project(ET.parse(path).getroot())
        with (output / f"TEST-{clean.get('name')}.xml").open('xb') as stream:
            ET.ElementTree(clean).write(stream, encoding='utf-8')


def checksums(directory, names):
    # Never use paths supplied by a downloaded checksum list.
    rows = []
    for name in sorted(names):
        with (directory / name).open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        rows.append(f'{digest}  {name}\n')
    return ''.join(rows).encode('ascii')


def read_record(directory, legacy, name, commit):
    record = RECORD.fullmatch((directory / 'provenance.md').read_bytes().decode())
    if not record or (record['name'] is None) != legacy:
        raise ValueError('보관 형식과 출처 기록 불일치')
    time = datetime.strptime(record['time'], '%Y-%m-%d %H:%M:%S')
    prefix = f'compatibility-{time:%Y-%m-%d}-'
    if record['links'] == LOCAL:
        expected = record['name']
        if commit is not None or (not legacy and not re.fullmatch(prefix + f'local-{time:%H%M%S}[0-9]{{6}}', expected)):
            raise ValueError('로컬 보관본 출처 불일치')
    else:
        attempt = ACTIONS.fullmatch(record['links'])
        if not attempt or (commit is not None and attempt['commit'] != commit):
            raise ValueError('예약 실행 링크 또는 검증 커밋 불일치')
        expected = f"{prefix}{attempt['run']}-{attempt['attempt']}"
    if (not legacy and record['name'] != expected) or (name is not None and name != expected):
        raise ValueError('보관본 이름과 출처 기록 불일치')
    return time.strftime('%Y-%m-%dT%H:%M:%SZ'), record['point']


def check_summary(directory):
    # XML is not retained. Check the verdict and its binding to both verified receipts.
    text = (directory / 'summary.md').read_text(encoding='utf-8')
    status = re.search(r'^\*\*통과\*\* · 시험 조합 ([1-9][0-9]*)/\1 통과 · 빌드 영수증 2/2 일치$', text, re.M)
    if not status or '미통과' in text or text.count('| 0 | 0 | 0 | 통과 |\n') != int(status[1]):
        raise ValueError('보관한 요약의 통과 판정 또는 시험 조합 불일치')
    for line, (_, receipt) in sbom_history.FILES.items():
        data = json.loads((directory / receipt).read_bytes())
        row = (f"| {line} | {len(data['matched'])} | {len(data['out_of_scope'])} | "
               f"`{data['verification_resolved']['sha256']}` | 통과 |")
        if text.count(f'\n{row}\n') != 1:
            raise ValueError(f'{line}: 보관한 요약과 빌드 영수증 불일치')


def verify(directory, digest, *, name=None, commit=None):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('일반 보관본 디렉터리가 필요합니다.')
    names = set()
    for path in directory.iterdir():
        if path.is_symlink() or not path.is_file():
            raise ValueError('보관본에는 일반 파일만 허용합니다.')
        names.add(path.name)
    if 'SHA256SUMS' not in names or names - {'SHA256SUMS'} not in (LEGACY, CURRENT):
        raise ValueError('보관 파일 누락 또는 예상하지 않은 항목')
    names.remove('SHA256SUMS')
    # Each canonical entry is a 64-byte digest, two spaces, an ASCII name and LF.
    size = sum(67 + len(name) for name in names)
    with (directory / 'SHA256SUMS').open('rb') as stream:
        manifest = stream.read(size + 1)
    if len(manifest) != size:
        raise ValueError('SHA256SUMS 목록 크기 불일치')
    if hashlib.sha256(manifest).hexdigest() != digest:
        raise ValueError('SHA256SUMS의 외부 SHA-256 불일치')
    if manifest != checksums(directory, names):
        raise ValueError('SHA256SUMS 목록 형식 또는 보관 파일 해시 불일치')

    legacy = names == LEGACY
    created, recorded = read_record(directory, legacy, name, commit)
    if legacy:
        point = sbom_history.identify(directory)
        sbom_history.verify(directory)
    else:
        point, docs = spdx.from_directory(directory, created)
        for line, doc in docs.items():
            if (directory / spdx.FILES[line]).read_bytes() != provenance.encode(doc):
                raise ValueError(f'{line}: 보관한 SPDX와 재생성 결과 불일치')
    if recorded != point:
        raise ValueError('출처 기록과 SBOM 시점 불일치')
    check_summary(directory)
    return point


def archive(source, history, *, actions=False):
    # Do not trust an existing summary.md or copy arbitrary files from the run.
    if (source / 'sbom').is_symlink():
        raise ValueError('SBOM 디렉터리에 링크를 사용할 수 없습니다.')
    original = sbom_history.identify(source / 'sbom')
    summary, passed = verification_summary.report(source)
    if not passed:
        raise ValueError('시험 조합 또는 빌드 영수증 미통과: 보관하지 않습니다.')
    now = datetime.now(UTC)
    suffix = f'local-{now:%H%M%S%f}'
    links = LOCAL
    reported = sbom_receipt.hosted_snapshot(source, original)
    if actions:
        if os.environ.get('GITHUB_EVENT_NAME') != 'schedule':
            raise ValueError('예약 실행만 장기 보관합니다.')
        run = field(os.environ['GITHUB_RUN_ID'], r'[1-9][0-9]*')
        attempt = field(os.environ['GITHUB_RUN_ATTEMPT'], r'[1-9][0-9]*')
        commit = field(os.environ['GITHUB_SHA'], r'[0-9a-f]{40}')
        if reported != commit:
            raise ValueError('Actions 시점 보고서 누락 또는 검증 커밋 불일치')
        repo = field(os.environ['GITHUB_REPOSITORY'], r'[\w.-]+/[\w.-]+')
        base = f'https://github.com/{repo}'
        suffix = f'{run}-{attempt}'
        links = (f'[예약 실행 {run} · 시도 {attempt}]({base}/actions/runs/{run}/attempts/{attempt})'
                 f' · [검증 커밋 `{commit}`]({base}/commit/{commit})')
    name = f'compatibility-{now:%Y-%m-%d}-{suffix}'
    target = history / name
    history.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        raise ValueError('기존 보관본을 덮어쓸 수 없습니다.')
    with TemporaryDirectory(dir=history) as temp:
        pending = Path(temp) / name
        pending.mkdir()
        for pair in sbom_history.FILES.values():
            for filename in pair:
                copyfile(source / 'sbom' / filename, pending / filename)
        point, docs = spdx.from_directory(pending, now.strftime('%Y-%m-%dT%H:%M:%SZ'))
        if point != original:
            raise ValueError('보관 중 SBOM 시점 변경')
        for line, doc in docs.items():
            (pending / spdx.FILES[line]).write_bytes(provenance.encode(doc))
        (pending / 'summary.md').write_text(summary, encoding='utf-8', newline='\n')
        record = (f'# 비공식 검증용 · 배포 금지\n\n{links}\n\n'
                  f'보관 시각: {now:%Y-%m-%d %H:%M:%S} UTC\n\nSBOM 시점: `{point}`\n\n보관본: `{name}`\n')
        (pending / 'provenance.md').write_text(record, encoding='utf-8', newline='\n')
        (pending / 'SHA256SUMS').write_bytes(checksums(pending, CURRENT))
        pending.rename(target)
    return target


def main():
    parser = argparse.ArgumentParser(description='JUnit 전달용 필드 추출 및 통과한 호환성 결과 보관')
    commands = parser.add_subparsers(dest='command', required=True)
    clean = commands.add_parser('reports', help='원시 XML에서 집계에 필요한 필드만 추출')
    clean.add_argument('--input', type=Path, required=True)
    clean.add_argument('--output', type=Path, required=True, help='새 디렉터리')
    save = commands.add_parser('archive', help='한 실행을 재검증해 날짜별로 보관')
    save.add_argument('--input', type=Path, required=True)
    save.add_argument('--history', type=Path, required=True)
    save.add_argument('--actions', action='store_true', help='GitHub 예약 실행의 시도·커밋 링크 포함')
    check = commands.add_parser('verify', help='내려받은 보관본을 네트워크 없이 대조')
    check.add_argument('--input', type=Path, required=True, help='보관본 디렉터리')
    check.add_argument('--digest', required=True, help='별도 기록한 SHA256SUMS의 SHA-256')
    check.add_argument('--name', help='별도 기록한 보관본 이름')
    check.add_argument('--commit', help='예약 실행의 검증 커밋 40자리')
    args = parser.parse_args()
    try:
        if args.command == 'reports':
            reports(args.input, args.output)
        elif args.command == 'verify':
            point = verify(args.input, args.digest, name=args.name, commit=args.commit)
            print(f'보관본 대조 통과 · SBOM 시점 {point}')
        else:
            print(archive(args.input, args.history, actions=args.actions))
    except (OSError, ValueError, KeyError, IndexError, TypeError, csv.Error, ET.ParseError, RecursionError) as exc:
        parser.exit(1, f'호환성 자료 처리 실패: {exc}\n')


if __name__ == '__main__':
    main()
