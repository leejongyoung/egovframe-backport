import csv
import tempfile
import unittest
from pathlib import Path

from tools import catalog, reviews


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root / 'reviews'
        self.directory.mkdir()
        self.cve = 'CVE-2026-59374'
        self.url = f'https://spring.io/security/{self.cve.lower()}/'
        self.current = [{'cve': self.cve, 'project': 'Spring Framework', 'advisory': self.url,
                         'decision_43': catalog.CANDIDATE, 'decision_51': catalog.CANDIDATE}]
        self.notes = [(self.cve, line, '폼 바인딩 사용', '설정 문서 확인', self.url) for line in catalog.LINES]
        for name in reviews.PRODUCTS.values():
            self.write(name, self.notes if name == 'framework' else [])

    def write(self, name, records):
        with (self.directory / f'{name}.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS if name == 'decisions' else reviews.NOTE_FIELDS)
            writer.writerows(records)

    def test_cannot_transfer_a_completed_review_to_another_line(self):
        self.write('decisions', [(self.cve, '4.3.2', 'reviewed', '문서 검토', self.url)])
        notes = reviews.load_reviews(self.current, self.root)
        states = reviews.load_decisions(notes, self.root)
        self.assertEqual(states[self.cve, '4.3.2']['state'], 'reviewed')
        self.assertIn((self.cve, '5.1.0-Beta-2'), notes)
        self.assertNotIn((self.cve, '5.1.0-Beta-2'), states)

    def test_dropped_candidate_cannot_keep_a_stale_note(self):
        self.current[0]['decision_43'] = catalog.OUTSIDE
        with self.assertRaisesRegex(ValueError, '계열 불일치'):
            reviews.load_reviews(self.current, self.root)

    def test_missing_line_is_not_evidence_of_coverage(self):
        self.write('framework', self.notes[:1])
        with self.assertRaisesRegex(ValueError, '누락'):
            reviews.load_reviews(self.current, self.root)

    def test_boot_support_track_does_not_upgrade_commercial_fixes_to_oss(self):
        row = dict.fromkeys(reviews.BOOT_FIELDS, '')
        row.update(catalog='egov.3', cve='CVE-2026-59411', check='배포 유형 확인',
                   fixes_51='3.5.18 (enterprise)', oss_fixes='4.1.3 / 4.0.10')
        source = dict(row, project='Spring Boot')
        row['oss_fixes'] = '3.5.18'
        with (self.directory / 'boot.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=reviews.BOOT_FIELDS)
            writer.writeheader()
            writer.writerow(row)
        with self.assertRaisesRegex(ValueError, 'oss_fixes'):
            reviews.check_boot([source], [], self.root)

    def test_rejects_conflicting_status_or_untrusted_evidence(self):
        notes = reviews.load_reviews(self.current, self.root)
        first = (self.cve, '4.3.2', 'reviewed', '근거 검토', self.url)
        self.write('decisions', [first, (self.cve, '4.3.2', 'deferred', '보류', self.url)])
        with self.assertRaisesRegex(ValueError, '중복'):
            reviews.load_decisions(notes, self.root)
        self.write('decisions', [(*first[:-1], 'https://spring.io@example.org/security/')])
        with self.assertRaisesRegex(ValueError, 'URL'):
            reviews.load_decisions(notes, self.root)
