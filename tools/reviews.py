"""Join documented usage conditions and maintainer decisions to the core catalog."""

import argparse
import csv
from collections import Counter
from urllib.parse import urlsplit

from . import catalog
from .phase2 import rows

ROOT = catalog.ROOT
PRODUCTS = {
    'Spring Framework': 'framework',
    'Spring Security': 'security',
    'Spring Integration': 'integration',
}
STATES = {'reviewing', 'needs-confirmation', 'reviewed', 'deferred'}
NOTE_FIELDS = ('cve', 'line', 'condition', 'check', 'advisory')
DECISION_FIELDS = ('cve', 'line', 'state', 'reason', 'source')
BOOT_FIELDS = ('catalog', 'cve', 'published', 'severity', 'version_43', 'decision_43',
               'range_43', 'fixes_43', 'version_51', 'decision_51', 'range_51', 'fixes_51',
               'oss_fixes', 'check', 'advisory')


def read_records(path, fields):
    for row in rows(path, fields):
        key = row['cve'], row['line']
        for name, value in row.items():
            if not value or value != value.strip() or not value.isprintable():
                raise ValueError(f'{path.name}: {key} 빈 값 또는 잘못된 공백: {name}')
        yield key, row


def load_reviews(current, root=ROOT):
    expected = {(row['cve'], line): row for line in catalog.LINES
                for row in catalog.select(current, 'core', line)}
    notes = {}
    for product, name in PRODUCTS.items():
        path = root / 'reviews' / f'{name}.csv'
        for key, note in read_records(path, NOTE_FIELDS):
            if key in notes:
                raise ValueError(f'{path.name}: 중복 검토 근거 {key}')
            entry = expected.get(key)
            if not entry or entry['project'] != product:
                raise ValueError(f'{path.name}: 제품 또는 대상 계열 불일치 {key}')
            if note['advisory'] != entry['advisory']:
                raise ValueError(f'{path.name}: 권고 URL 불일치 {key}')
            notes[key] = note
    missing = expected.keys() - notes.keys()
    if missing:
        raise ValueError(f'핵심 후보 근거 {len(missing)}건 누락: {sorted(missing)[:3]}')
    return notes


def load_decisions(notes, root=ROOT):
    decisions = {}
    path = root / 'reviews/decisions.csv'
    for key, decision in read_records(path, DECISION_FIELDS):
        if key not in notes or key in decisions:
            raise ValueError(f'{path.name}: 미등록 또는 중복 검토 상태 {key}')
        if decision['state'] not in STATES:
            raise ValueError(f'{path.name}: 알 수 없는 상태 {key}')
        url = urlsplit(decision['source'])
        if (url.scheme != 'https' or url.netloc not in {
                'spring.io', 'egovframe.go.kr', 'www.egovframe.go.kr',
                'maven.egovframe.go.kr', 'github.com', 'repo.maven.apache.org'}
                or not url.path.strip('/') or ' ' in decision['source']):
            raise ValueError(f'{path.name}: 공개 근거 URL 오류 {key}')
        decisions[key] = decision
    return decisions


def check_boot(current, previous, root=ROOT):
    expected = {(name, row['cve']): row for name, records in [('egov.3', current), ('prior', previous)]
                for row in records if row['project'] == 'Spring Boot'}
    count = len(expected)
    for row in rows(root / 'reviews/boot.csv', BOOT_FIELDS):
        key = row['catalog'], row['cve']
        source = expected.pop(key, None)
        if source is None or not row['check'].strip():
            raise ValueError(f'boot.csv: 미등록·중복 또는 사용 조건 누락 {key}')
        for field in BOOT_FIELDS:
            if field not in ('catalog', 'check') and source[field] != row[field]:
                raise ValueError(f'boot.csv: {key} 원장과 다른 {field}')
    if expected:
        raise ValueError(f'boot.csv: 누락된 권고 {sorted(expected)[:3]}')
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check'])
    parser.parse_args()
    try:
        _, current, previous = catalog.load()
        notes = load_reviews(current)
        decisions = load_decisions(notes)
        boot = check_boot(current, previous)
    except (ValueError, csv.Error, OSError) as exc:
        parser.exit(1, f'공개 권고 검토 근거 오류: {exc}\n')
    print(f'핵심 권고 {len({cve for cve, _ in notes})}건 · 계열별 근거 {len(notes)}건 · Boot 별도 {boot}건')
    for line in catalog.LINES:
        states = Counter(decisions.get(key, {}).get('state', 'pending') for key in notes if key[1] == line)
        print(line, ' '.join(f'{key}={n}' for key, n in sorted(states.items())))


if __name__ == '__main__':
    main()
