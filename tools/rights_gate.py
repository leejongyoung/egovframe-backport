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
FORMS = ('binary', 'sources')
PRIORITY_ROOT = phase2.ROOT / 'build/phase15/52'
FORM_HEADER = (*SCOPE, 'active_lines', 'form', 'file_sha256', 'pair', 'pom_evidence',
               'apache_text', 'notice', 'texts', *CHECKS, 'status', 'blockers')


def unique_fields(items):
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError('중복 검토 필드')
    return fields


def matches_document(raw, record):
    """담당자 문서 자체에 적힌 판단과 파일 범위가 색인과 같은지 확인한다."""
    try:
        document = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        return False
    if not isinstance(document, dict) or document.pop('kind', None) != 'rights-review':
        return False
    findings = document.pop('findings', None)
    if document != {key: record[key] for key in REVIEWS if key != 'evidence_sha256'}:
        return False
    if not isinstance(findings, dict) or set(findings) != {'pom', *FORMS}:
        return False
    for form, finding in findings.items():
        if (not isinstance(finding, dict) or set(finding) != {'sha256', 'basis'}
                or finding['sha256'] != record[f'{form}_sha256']
                or not isinstance(finding['basis'], str) or not finding['basis'].strip()):
            return False
    return True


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


def decision(record, scope, directory, today, check):
    if record is None:
        return 'absent'
    if record['decision'] != 'approved':
        return 'not-approved'
    if record['scope'] != FULL_SCOPE or record['check'] != check:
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
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        return 'evidence-mismatch'
    if not matches_document(raw, record):
        return 'evidence-scope-mismatch'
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
        result[check] = decision(reviews.pop((*gav, check), None), result, directory, today, check)
        if result[check] != 'approved':
            blockers.append(f'{check}:{result[check]}')
    result.update(status='hold' if blockers else 'approved', blockers=';'.join(blockers))
    return result


def observed(repository, reviews):
    # pairs.observe compares each resolved file with this same absolute cache root.
    repository = repository.resolve()
    if not repository.is_dir():
        raise ValueError('기존 로컬 Maven 저장소를 지정하세요.')
    records = read_reviews(reviews)
    directory = reviews.parent if reviews else None
    today = datetime.now(UTC).date()
    total = 0
    for pair, evidence in zip(pairs.pairs(repository), attribution.records(repository), strict=True):
        evidence = dict(zip(attribution.HEADER, evidence, strict=True))
        yield assess(dict(zip(pairs.HEADER, pair, strict=True)), evidence, records, directory, today), evidence
        total += 1
    if not total or records:
        raise ValueError('검토 대상 없음 또는 원장 범위 밖의 검토 기록')


def assessments(repository, reviews=None):
    """모든 좌표를 끝까지 순회해야 원장 밖의 검토 기록도 검사한다."""
    for row, _ in observed(repository, reviews):
        yield row


def indexed(path, header, keys, *, optional_group=()):
    # 부모 원문의 위치 열은 Phase 14 보관본에 없다. 일부만 있는 표는 거부한다.
    if optional_group:
        with path.open(encoding='utf-8', newline='') as stream:
            fields = next(csv.reader(stream, strict=True), [])
        if not set(optional_group).intersection(fields):
            header = tuple(field for field in header if field not in optional_group)
    result = {}
    for row in phase2.rows(path, header):
        key = tuple(row[k] for k in keys)
        if key in result:
            raise ValueError(f'{path}: 중복 검토 대상 {key}')
        result[key] = row
    return result


def priority_forms(repository, directory, reviews=None):
    # license_evidence도 assess를 사용하므로 표를 읽는 시점에만 가져온다.
    from tools import integration_origins, license_evidence

    priority = indexed(directory / 'priority-review.csv', license_evidence.PRIORITY_HEADER, phase2.GAV,
                       optional_group=license_evidence.PARENT_TRACE)
    forms = indexed(directory / 'redistribution-review.csv', license_evidence.REDISTRIBUTION_HEADER,
                    (*phase2.GAV, 'form'))
    pins, _ = license_evidence.module_inputs(None, False)
    for row, evidence in observed(repository, reviews):
        gav = tuple(row[k] for k in phase2.GAV)
        group, artifact, _ = gav
        # Phase 14 우선 집합은 입력 CSV의 행 수가 아닌 관리 태그와 모듈로 고정한다.
        if group == integration_origins.GROUP or (group, artifact) == ('org.springframework.data', 'spring-data-commons'):
            line = '4.3.2'
        elif (group, artifact) == ('org.springframework.data', 'spring-data-jpa'):
            line = '5.1.0-Beta-2'
        else:
            continue
        if phase2.CURRENT[line] not in pins[gav]:
            continue
        item = priority.pop(gav, None)
        if (not item or item['active_lines'] != line or item['tags'] != ';'.join(sorted(pins[gav]))
                or item['disposition'] != 'hold' or any(item[k] != row[k] for k in HASHES)
                or row['pair'] != 'match' or 'unverified-hash' in row['blockers']):
            raise ValueError(f'{gav}: 우선 좌표·태그·세 파일 대조 실패')
        for form in FORMS:
            saved = forms.pop((*gav, form), None)
            facts = {'apache_text': license_evidence.apache_text(evidence, form),
                     'notice': evidence[f'{form}_notice'], 'texts': evidence[f'{form}_texts']}
            if (not saved or saved['active_lines'] != line or saved['status'] != 'hold'
                    or any(saved[k] != 'absent' for k in CHECKS)
                    or any(saved[k] != row[k] for k in (*SCOPE, 'pair', 'pom_evidence'))
                    or any(saved[k] != value or item[f'{form}_{k}'] != value for k, value in facts.items())):
                raise ValueError(f'{gav}: {form} 파일 근거 또는 조사 범위 불일치')
            yield {**{k: row[k] for k in (*SCOPE, 'pair', 'pom_evidence', *CHECKS, 'status', 'blockers')},
                   **facts, 'active_lines': line, 'form': form, 'file_sha256': row[f'{form}_sha256']}
    if priority or forms:
        raise ValueError('우선 범위 밖의 좌표 또는 배포 형태')


def export(repository, output, reviews=None, *, priority_dir=None):
    target = output.resolve()
    root = PRIORITY_ROOT if priority_dir else OUTPUT.parent
    if (output.is_symlink() or not target.is_relative_to(root) or target.suffix != '.csv'
            or target.is_relative_to(repository.resolve()) or (reviews and target == reviews.resolve())
            or (priority_dir and target.is_relative_to(priority_dir.resolve()))):
        raise ValueError(f'캐시·검토 입력과 분리된 {root} 아래의 CSV를 지정하세요.')
    total = held = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        pending = Path(tmp) / target.name
        with pending.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, FORM_HEADER if priority_dir else HEADER, lineterminator='\n')
            writer.writeheader()
            rows = priority_forms(repository, priority_dir, reviews) if priority_dir else assessments(repository, reviews)
            for row in rows:
                writer.writerow(row)
                total += 1
                held += row['status'] == 'hold'
        pending.replace(target)
    return total, held


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--priority-dir', type=Path, help='우선 검토표와 재배포 조사표를 대조해 형태별로 출력')
    parser.add_argument('--reviews', type=Path, help='외부 담당자가 관리하는 비공개 최신 검토 CSV')
    parser.add_argument('--require-approved', action='store_true', help='보류 건이 있으면 종료 코드 1')
    args = parser.parse_args()
    try:
        output = args.output or (PRIORITY_ROOT / 'priority-gate.csv' if args.priority_dir else OUTPUT)
        total, held = export(args.repository, output, args.reviews, priority_dir=args.priority_dir)
    except (OSError, ValueError, RuntimeError, ParseError, csv.Error) as exc:
        parser.error(str(exc))
    print(f'total={total} approved={total - held} hold={held} · {output}')
    return int(args.require_approved and held > 0)


if __name__ == '__main__':
    raise SystemExit(main())
