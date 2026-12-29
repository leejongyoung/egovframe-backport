"""로컬 원장과 비공개 검토 근거를 좌표·파일별로 대조한다. 승인서는 만들지 않는다."""

import argparse
import csv
import hashlib
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError

from tools import attribution, pairs, phase2, rights

OUTPUT = phase2.ROOT / 'build/phase7/rights-gate.csv'
CHECKS = ('source_mapping', 'licensing', 'redistribution')
HASHES = ('pom_sha256', 'binary_sha256', 'sources_sha256')
SCOPE = (*phase2.GAV, *HASHES, 'assessment_sha256')
REVIEWS = (*SCOPE, 'check', 'scope', 'decision', 'requester', 'reviewer', 'reviewed_on',
           'expires_on', 'evidence_sha256')
HEADER = (*SCOPE, 'pair', 'pom_evidence', 'evidence_gaps', 'follow_up', *CHECKS, 'status', 'blockers')
FULL_SCOPE = 'pom+binary+sources'


def read_reviews(path):
    records = {}
    if path is None:
        return records
    for row in phase2.rows(path, REVIEWS):
        key = tuple(row[k] for k in (*phase2.GAV, 'check'))
        if key in records or row['check'] not in CHECKS:
            raise ValueError(f'중복 또는 잘못된 검토 항목: {key}')
        records[key] = row
    return records


def decision(record, scope, directory, today):
    if record is None:
        return 'absent'
    if record['decision'] != 'approved':
        return 'not-approved'
    if record['scope'] != FULL_SCOPE:
        return 'scope-mismatch'
    if any(record[key] != scope[key] for key in SCOPE):
        return 'stale'
    requester, reviewer = record['requester'], record['reviewer']
    if (not all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.@-]*', name) for name in (requester, reviewer))
            or requester.casefold() == reviewer.casefold()):
        return 'reviewer-invalid'
    try:
        start, end = (date.fromisoformat(record[k]) for k in ('reviewed_on', 'expires_on'))
    except ValueError:
        return 'date-invalid'
    if not start <= today <= end:
        return 'outside-validity'
    digest = record['evidence_sha256']
    if not re.fullmatch('[0-9a-f]{64}', digest):
        return 'evidence-invalid'
    path = directory / digest
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        return 'evidence-missing'
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            return 'evidence-mismatch'
    return 'approved'


def assess(pair, evidence, reviews, directory, today):
    gav = tuple(evidence[k] for k in phase2.GAV)
    if gav != tuple(pair[k] for k in phase2.GAV):
        raise ValueError('소스 대응표와 권리 검토표의 좌표 불일치')
    review = dict(zip(rights.HEADER, rights.review(evidence), strict=True))
    snapshot = json.dumps([pair, review], sort_keys=True, separators=(',', ':')).encode()
    result = {k: review[k] for k in (*phase2.GAV, *HASHES, 'pom_evidence', 'evidence_gaps', 'follow_up')}
    result.update(pair=pair['status'], assessment_sha256=hashlib.sha256(snapshot).hexdigest())
    blockers = []
    if pair['status'] != 'match':
        blockers.append('pair:' + pair['status'])
    if any(not review[k] or review[k] != pair[k.replace('sources_', 'source_')] for k in HASHES):
        blockers.append('unverified-hash')
    if not review['license_url']:
        blockers.append('license-unresolved')
    if any(evidence[f'{jar}_{kind}'] == 'unknown' for jar in ('binary', 'sources')
           for kind in ('license', 'notice')):
        blockers.append('unreadable-notices')
    for check in CHECKS:
        result[check] = decision(reviews.pop((*gav, check), None), result, directory, today)
        if result[check] != 'approved':
            blockers.append(f'{check}:{result[check]}')
    result.update(status='hold' if blockers else 'approved', blockers=';'.join(blockers))
    return result


def assessments(repository, reviews=None):
    """모든 좌표를 끝까지 순회해야 원장 밖의 검토 기록도 검사한다."""
    # pairs.observe compares each resolved file with this same absolute cache root.
    repository = repository.resolve()
    if not repository.is_dir():
        raise ValueError('기존 로컬 Maven 저장소를 지정하세요.')
    records = read_reviews(reviews)
    directory = reviews.parent if reviews else None
    today = datetime.now(UTC).date()
    total = 0
    for pair, evidence in zip(pairs.pairs(repository), attribution.records(repository), strict=True):
        yield assess(dict(zip(pairs.HEADER, pair, strict=True)),
                     dict(zip(attribution.HEADER, evidence, strict=True)), records, directory, today)
        total += 1
    if not total or records:
        raise ValueError('검토 대상 없음 또는 원장 범위 밖의 검토 기록')


def export(repository, output, reviews=None):
    target = output.resolve()
    if (output.is_symlink() or not target.is_relative_to(OUTPUT.parent) or target.suffix != '.csv'
            or target.is_relative_to(repository.resolve()) or (reviews and target == reviews.resolve())):
        raise ValueError('캐시·검토 입력과 분리된 build/phase7/ 아래의 CSV를 지정하세요.')
    total = held = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        pending = Path(tmp) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, HEADER, lineterminator='\n')
            writer.writeheader()
            for row in assessments(repository, reviews):
                writer.writerow(row)
                total += 1
                held += row['status'] == 'hold'
        pending.replace(target)
    return total, held


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--reviews', type=Path, help='외부 담당자가 관리하는 비공개 최신 검토 CSV')
    parser.add_argument('--require-approved', action='store_true', help='보류 건이 있으면 종료 코드 1')
    args = parser.parse_args()
    try:
        total, held = export(args.repository, args.output, args.reviews)
    except (OSError, ValueError, RuntimeError, ParseError, csv.Error) as exc:
        parser.error(str(exc))
    print(f'total={total} approved={total - held} hold={held} · {args.output}')
    return int(args.require_approved and held > 0)


if __name__ == '__main__':
    raise SystemExit(main())
