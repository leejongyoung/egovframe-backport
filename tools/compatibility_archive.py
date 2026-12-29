"""Transfer only JUnit inputs used by the matrix and retain verified compatibility data."""

import argparse
import hashlib
import os
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from . import matrix, sbom_history, verification_summary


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


def archive(source, history, *, actions=False):
    # Do not trust an existing summary.md or copy arbitrary files from the run.
    summary, passed = verification_summary.report(source)
    if not passed:
        raise ValueError('시험 조합 또는 빌드 영수증 미통과: 보관하지 않습니다.')
    now = datetime.now(UTC)
    suffix = f'local-{now:%H%M%S%f}'
    links = '로컬 검증 · Actions 실행 아님'
    if actions:
        if os.environ.get('GITHUB_EVENT_NAME') != 'schedule':
            raise ValueError('예약 실행만 장기 보관합니다.')
        run = field(os.environ['GITHUB_RUN_ID'], r'[1-9][0-9]*')
        attempt = field(os.environ['GITHUB_RUN_ATTEMPT'], r'[1-9][0-9]*')
        commit = field(os.environ['GITHUB_SHA'], r'[0-9a-f]{40}')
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
        point = sbom_history.identify(pending)
        (pending / 'summary.md').write_text(summary, encoding='utf-8', newline='\n')
        record = (f'# 비공식 검증용 · 배포 금지\n\n{links}\n\n'
                  f'보관 시각: {now:%Y-%m-%d %H:%M:%S} UTC\n\nSBOM 시점: `{point}`\n')
        (pending / 'provenance.md').write_text(record, encoding='utf-8', newline='\n')
        checksums = ''.join(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n'
                            for path in sorted(pending.iterdir()))
        (pending / 'SHA256SUMS').write_text(checksums, encoding='ascii', newline='\n')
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
    args = parser.parse_args()
    try:
        if args.command == 'reports':
            reports(args.input, args.output)
        else:
            print(archive(args.input, args.history, actions=args.actions))
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        parser.exit(1, f'호환성 자료 처리 실패: {exc}\n')


if __name__ == '__main__':
    main()
