"""포털 관측서 한 건의 별도 GitHub 출처 서명을 검사한다. 서명하거나 배포하지 않는다."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from tools import attestation, provenance
from verification.transition.starters import run as starters
from .statement import PREDICATE_TYPE

REPOSITORY = 'leejongyoung/egovframe-backport'


def observation_digest(path: Path) -> str:
    raw = attestation.regular(path, '포털 관측서').read_bytes()
    doc = json.loads(raw, object_pairs_hook=provenance.unique_object)
    if doc['_type'] != attestation.STATEMENT or doc['predicateType'] != PREDICATE_TYPE:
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
    return hashlib.sha256(raw).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--statement', type=Path, required=True, help='한 단계의 statement.json')
    policy = parser.add_argument_group('별도 번들과 독립적으로 확보한 검증 기준')
    policy.add_argument('--statement-sha256', help='같은 단계의 입력 대조를 마친 관측서 SHA-256')
    for flag in ('bundle', 'trusted-root', 'root-sha256', 'repo', 'repo-id', 'commit', 'run-id', 'attempt'):
        policy.add_argument('--' + flag, type=Path if flag in ('bundle', 'trusted-root') else str)
    args = parser.parse_args(argv)
    try:
        digest = observation_digest(args.statement)
        if args.bundle:
            if args.statement_sha256 != digest:
                raise ValueError('독립적으로 고정한 포털 관측서 SHA-256 불일치')
            if args.repo != REPOSITORY:
                raise ValueError('포털 서명 저장소 불일치')
        run = attestation.verify(args, digest)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f'포털 출처 서명 검사 실패 · HOLD: {exc}\n')
    print(f'관측서 SHA-256 {digest} · GitHub 출처 서명 확인 · {run} · WAR 직접 서명 아님 · HOLD')


if __name__ == '__main__':
    main()
