"""공개 Boot 3.5.16 → 4.1.4 포털을 빌드·대조하거나 보관한 실행을 오프라인 재검증한다."""

import argparse
from http.client import HTTPException
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from tools import provenance
from . import parity, run
from .persistent import run as persistent


def summarize(root, pair, database):
    # DB 실행기도 두 WAR를 독립적으로 재검사한다. 최초 대조 이후 입력이 바뀌면 결합하지 않는다.
    status = 'NOT_TESTED'
    if database is not None:
        hashes = {row['phase']: row['war_sha256'] for row in pair['runs']}
        if database['run'] != root.name or database['war_sha256'] != hashes:
            raise ValueError('포털과 영속 DB 시험의 실행 또는 WAR 불일치')
        status = 'RESTORED' if database['complete'] else 'INCOMPLETE'
    return {'run': root.name, 'parity': pair, 'persistent': database, 'database_restore': status, 'release': 'HOLD'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--maven', type=Path, help='새 빌드: Maven 3.9.16 홈')
    mode.add_argument('--run', type=Path, help='오프라인 재대조: 기존 포털 실행 폴더')
    parser.add_argument('--starters', type=Path, help='새 빌드에 필요한 스타터 실행 폴더')
    parser.add_argument('--online', action='store_true', help='새 빌드에서 Maven 공개 의존성 조회 허용')
    parser.add_argument('--persistent', action='store_true', help='새 빌드 후 세 DB에서 WAR 전환·복귀 실행')
    parser.add_argument('--persistent-run', type=Path, help='오프라인 재대조에 포함할 DB 실행 폴더')
    report = parser.add_mutually_exclusive_group(required=True)
    report.add_argument('--output', type=Path, help='새 통합 JSON 파일')
    report.add_argument('--verify', type=Path, help='오프라인 재대조 결과와 비교할 기존 통합 JSON 파일')
    args = parser.parse_args(argv)
    if args.run and (args.starters or args.online or args.persistent):
        parser.error('--run은 오프라인 전용입니다. DB 기록은 --persistent-run으로 지정하세요.')
    if args.maven and (not args.starters or args.persistent_run or args.verify):
        parser.error('새 빌드에는 --maven, --starters, --output을 함께 지정하세요. 기존 기록과 섞을 수 없습니다.')

    try:
        if args.output and (args.output.exists() or args.output.is_symlink()):
            raise ValueError('기존 파일을 덮어쓸 수 없습니다. 새 출력 파일을 지정하세요.')
        if args.maven:
            root, result = run.build(args)
            if result is None or not all(row['passed'] for row in result['runs']):
                return 1
        else:
            root = args.run.resolve(strict=True)
        pair = parity.compare(root)
        database = None
        if args.persistent:
            database = persistent.run_all(root, persistent.ENGINES)
        elif args.persistent_run:
            database = persistent.verify(args.persistent_run, root)
        data = summarize(root, pair, database)
        if args.verify:
            provenance.verify(args.verify, data)
        else:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open('xb') as stream:
                stream.write(provenance.encode(data))
    except (ValueError, OSError, KeyError, HTTPException, subprocess.SubprocessError, ET.ParseError, BadZipFile) as exc:
        parser.error(str(exc))
    versions = ' → '.join(row['boot'] for row in pair['runs'])
    print(f"{versions} · 공통 시험 {len(pair['methods'])}건 · WAR 의존성 변경 {len(pair['dependency_changes'])}건 · "
          f"DB 복원 {data['database_restore']} · HOLD")
    return int(data['database_restore'] == 'INCOMPLETE')


if __name__ == '__main__':
    raise SystemExit(main())
