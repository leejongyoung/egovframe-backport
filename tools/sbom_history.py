"""Keep content-addressed pairs of verification inventories and build receipts."""

import argparse
import csv
import hashlib
import re
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from . import phase2, provenance, sbom_diff


FILES = {line: (f'verification-resolved-{line}.cdx.json', f'receipt-{line}.json')
         for line in phase2.CURRENT}


def identify(directory):
    entries = {}
    for pair in FILES.values():
        for name in pair:
            path = directory / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f'{name}: 일반 파일이 필요합니다.')
            entries[name] = provenance.fingerprint(path.read_bytes())
    return hashlib.sha256(provenance.encode(entries)).hexdigest()


def verify(directory):
    for line, (name, receipt) in FILES.items():
        expected = provenance.receipt(phase2.ROOT, line, directory / name)
        provenance.verify(directory / receipt, expected)


def point(history, digest):
    if not re.fullmatch('[a-f0-9]{64}', digest):
        raise ValueError('시점 ID는 SHA-256 소문자 64자리입니다.')
    directory = history / digest
    if directory.is_symlink() or identify(directory) != digest:
        raise ValueError(f'{digest}: 보관 파일과 시점 ID 불일치')
    return directory


def snapshot(source, history):
    history.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=history) as temp:
        pending = Path(temp) / 'snapshot'
        pending.mkdir()
        for pair in FILES.values():
            for name in pair:
                copyfile(source / name, pending / name)
        verify(pending)
        digest = identify(pending)
        target = history / digest
        if target.exists() or target.is_symlink():
            point(history, digest)  # Never repair or overwrite a damaged baseline.
        else:
            pending.rename(target)
    return digest


def compare(history, before, after):
    left = point(history, before)
    verify(left)
    right = left
    if before != after:
        right = point(history, after)
        verify(right)
    sections = ['# Maven 검증 클래스 경로 이력', '',
                '검증 프로젝트의 시험용 JAR만 비교합니다. 운영 설치 목록이나 공식 배포 명세가 아닙니다.', '',
                f'- 기준: `{before}`', f'- 비교: `{after}`', '']
    changed = False
    for line, (name, _) in FILES.items():
        baseline = sbom_diff.load(left / name)
        current = baseline if before == after else sbom_diff.load(right / name)
        detail, different = sbom_diff.report(baseline, current)
        changed |= different
        sections.extend([f'## {line} · {"차이 있음" if different else "비교 항목 차이 없음"}', ''])
        sections.extend('#' + row if row.startswith('#') else row for row in detail.splitlines()[2:])
        sections.append('')
    return '\n'.join(sections), changed


def main(argv=None):
    parser = argparse.ArgumentParser(description='두 계열의 검증 SBOM과 영수증을 함께 보관·비교')
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('snapshot', help='검증 후 보관하고 시점 ID 출력')
    save.add_argument('--history', type=Path, required=True)
    save.add_argument('--input', type=Path, required=True, help='검증 SBOM과 영수증 디렉터리')
    diff = commands.add_parser('compare', help='두 시점을 같은 계열끼리 비교')
    diff.add_argument('--history', type=Path, required=True)
    diff.add_argument('before')
    diff.add_argument('after')
    diff.add_argument('--output', type=Path, required=True, help='보관소 밖 Markdown 파일')
    diff.add_argument('--strict', action='store_true', help='비교 항목에 차이가 있으면 보고서 작성 후 1로 종료')
    args = parser.parse_args(argv)
    try:
        if args.command == 'snapshot':
            print(snapshot(args.input, args.history))
            return 0
        output = args.output
        if (output.suffix != '.md' or output.is_symlink()
                or output.resolve().is_relative_to(args.history.resolve())):
            raise ValueError('보관소 밖의 .md 파일을 지정하세요.')
        report, changed = compare(args.history, args.before, args.after)
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent) as temp:
            pending = Path(temp) / output.name
            pending.write_text(report, encoding='utf-8', newline='\n')
            pending.replace(output)
    except OSError as exc:
        parser.error(exc.strerror)
    except (csv.Error, KeyError, IndexError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print('SBOM 이력: 차이 있음' if changed else 'SBOM 이력: 비교 항목 차이 없음')
    return int(args.strict and changed)


if __name__ == '__main__':
    raise SystemExit(main())
