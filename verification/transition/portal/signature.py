"""포털 관측서 한 건의 별도 GitHub 출처 서명을 검사한다. 서명하거나 배포하지 않는다."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree as ET
from zipfile import BadZipFile
import zlib

from tools import attestation, provenance
from verification.transition.starters import run as starters
from . import statement

REPOSITORY = 'leejongyoung/egovframe-backport'


def checked_digest(args) -> str:
    raw = attestation.regular(args.statement, '포털 관측서').read_bytes()
    doc = json.loads(raw, object_pairs_hook=provenance.unique_object)
    if (doc['_type'] != attestation.STATEMENT
            or doc['predicateType'] not in (statement.LEGACY_TYPE, statement.PREDICATE_TYPE, statement.FREEZE_TYPE)):
        raise ValueError('포털 관측서 유형 불일치')
    predicate = doc['predicate']
    if predicate['status'] != 'UNSIGNED' or predicate['release'] != 'HOLD':
        raise ValueError('포털 관측서는 UNSIGNED · HOLD만 허용')
    phase = predicate['phase']
    if (phase not in ('baseline', 'migrated') or predicate['boot'] != starters.PHASES[phase]
            or predicate['starter_revision'] != starters.REVISION):
        raise ValueError('포털 단계·Boot·스타터 기준 불일치')
    subject, = doc['subject']
    if (subject['name'] != f'{phase}/portal/target/portal-1.war'
            or not re.fullmatch('[0-9a-f]{64}', subject['digest']['sha256'])):
        raise ValueError('포털 WAR 경로·SHA-256 불일치')
    digest = hashlib.sha256(raw).hexdigest()
    if args.bundle:
        if args.statement_sha256 != digest:
            raise ValueError('독립적으로 고정한 포털 관측서 SHA-256 불일치')
        if args.repo != REPOSITORY:
            raise ValueError('포털 서명 저장소 불일치')
    inputs = (args.run, args.starters, args.sbom)
    if args.bundle or args.phase or any(inputs) or args.persistence or args.freeze_run:
        if doc['predicateType'] == statement.LEGACY_TYPE:
            raise ValueError('복귀 근거가 포함된 포털 관측서 v2 또는 v3 필요')
        frozen = doc['predicateType'] == statement.FREEZE_TYPE
        recovery = args.freeze_run if frozen else args.persistence
        if not args.phase or not all(inputs) or not recovery:
            option = '--freeze-run' if frozen else '--persistence'
            raise ValueError(f'--phase, --run, --starters, --sbom, {option} 모두 필요')
        if phase != args.phase or args.statement.name != statement.FILENAME:
            raise ValueError('검토 대상 단계 또는 관측서 파일명 불일치')
        # 서명 대상은 두 판 모두 같은 파일명이다. 서명자나 관측서가 검토 대상을 선택할 수 없다.
        if raw != statement.statements(*inputs, args.persistence, freeze_run=args.freeze_run)[args.phase]:
            raise ValueError('포털·스타터·SBOM·복귀 기록에서 재계산한 관측서와 불일치')
    return digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--statement', type=Path, required=True, help='한 단계의 statement.json')
    inputs = parser.add_argument_group('서명 수락 시 필수: 검토자가 지정한 단계와 독립 대조 입력')
    inputs.add_argument('--phase', choices=('baseline', 'migrated'))
    statement.input_options(inputs, required=False)
    policy = parser.add_argument_group('별도 번들과 독립적으로 확보한 검증 기준')
    policy.add_argument('--statement-sha256', help='같은 단계의 입력 대조를 마친 관측서 SHA-256')
    for flag in ('bundle', 'trusted-root', 'root-sha256', 'repo', 'repo-id', 'commit', 'run-id', 'attempt'):
        policy.add_argument('--' + flag, type=Path if flag in ('bundle', 'trusted-root') else str)
    args = parser.parse_args(argv)
    try:
        digest = checked_digest(args)
        run = attestation.verify(args, digest)
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, subprocess.TimeoutExpired,
            ET.ParseError, BadZipFile, zlib.error) as exc:
        parser.exit(1, f'포털 출처 서명 검사 실패 · HOLD: {exc}\n')
    print(f'관측서 SHA-256 {digest} · GitHub 출처 서명 확인 · {run} · WAR 직접 서명 아님 · HOLD')


if __name__ == '__main__':
    main()
