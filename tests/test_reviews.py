import csv
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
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


class ReviewHistoryTests(unittest.TestCase):
    def setUp(self):
        scratch = catalog.ROOT / 'build/phase8/18'
        scratch.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=scratch)))
        for folder in ('advisories', 'history'):
            (self.root / folder).symlink_to(catalog.ROOT / folder, target_is_directory=True)
        for name in ('compatibility/runtime.csv', 'compatibility/bom.csv', 'reviews/boot.csv',
                     *(f'reviews/{product}.csv' for product in reviews.PRODUCTS.values())):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            shutil.copyfile(catalog.ROOT / name, path)
        self.ledger = self.root / reviews.HISTORY
        self.ledger.write_text(','.join(reviews.EVENT_FIELDS) + '\n', encoding='utf-8')
        self.decisions = self.root / 'reviews/decisions.csv'
        _, self.current, _ = catalog.load(self.root)
        self.notes = reviews.load_reviews(self.current, self.root)
        first, second = catalog.LINES
        self.entry = next(r for r in catalog.select(self.current, 'core', first)
                          if (r['cve'], second) in self.notes)
        self.first, self.second = (self.entry['cve'], first), (self.entry['cve'], second)

    def write(self, *states, reason='근거 대조'):
        with self.decisions.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            for key, state in zip((self.first, self.second), states):
                writer.writerow((*key, state, reason, self.notes[key]['advisory']))
        self.states = reviews.load_decisions(self.notes, self.root)
        self.sha = reviews.revisions(self.current, self.notes, self.states, self.root)

    def record(self, key, state, actor='owner', pr='12', digest=None):
        reviews.record(self.root, key, state, digest or self.sha[key], actor, pr, '원문, 계열 대조')

    def check(self):
        return reviews.check_history(self.current, self.notes, self.states, self.root)

    def test_approval_requires_distinct_reviewer_on_exact_line_and_pr(self):
        self.write('reviewed', 'reviewed')
        original = self.decisions.read_bytes()
        self.record(self.first, 'reviewed')
        self.record(self.second, 'reviewed')
        before = self.ledger.read_bytes()
        for actor, pr, digest in [('OwNeR', '12', self.sha[self.first]), ('peer', '13', self.sha[self.first]),
                                  ('peer', '12', self.sha[self.second])]:
            with self.subTest(actor=actor, pr=pr, digest=digest), self.assertRaises(ValueError):
                self.record(self.first, 'approved', actor, pr, digest)
        self.assertEqual(self.ledger.read_bytes(), before)
        self.record(self.first, 'approved', 'peer')
        with self.assertRaisesRegex(ValueError, '5.1.0-Beta-2.*독립 승인'):
            self.check()
        self.record(self.second, 'approved', 'peer')
        self.assertEqual(self.check(), 2)
        self.assertEqual(self.decisions.read_bytes(), original)

    def test_retraction_prevents_reuse_after_removal_or_restoration(self):
        self.write('reviewed')
        self.record(self.first, 'reviewed')
        self.record(self.first, 'approved', 'peer')
        approved = self.ledger.read_bytes()
        old = self.sha[self.first]
        self.write()
        with self.assertRaisesRegex(ValueError, '철회 필요'):
            self.check()
        self.record(self.first, 'retracted', 'peer', '14', old)
        self.assertEqual(self.check(), 0)
        self.write('reviewed')
        with self.assertRaisesRegex(ValueError, '철회됨'):
            self.check()
        with self.assertRaisesRegex(ValueError, '철회됨'):
            self.record(self.first, 'approved', 'peer')
        self.record(self.first, 'reviewed', pr='15')
        with self.assertRaisesRegex(ValueError, '독립 승인'):
            self.check()
        self.record(self.first, 'approved', 'peer', '15')
        self.assertEqual(self.check(), 1)
        self.assertTrue(self.ledger.read_bytes().startswith(approved))

    def test_changed_evidence_and_new_assessment_need_fresh_approval(self):
        self.write('reviewed')
        self.record(self.first, 'reviewed')
        self.record(self.first, 'approved', 'peer')
        self.entry['range_51'] += ' 수정'
        self.notes[self.second]['condition'] += ' 수정'
        self.assertEqual(self.check(), 1)
        for data, field in ((self.entry, 'range_43'), (self.entry, 'oss_fixes'),
                            (self.notes[self.first], 'check'), (self.states[self.first], 'source')):
            with self.subTest(field=field):
                original = data[field]
                data[field] += '#revision'
                with self.assertRaisesRegex(ValueError, '재검토'):
                    self.check()
                data[field] = original
        old = self.sha[self.first]
        self.write('reviewed', reason='바뀐 근거 대조')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.record(self.first, 'reviewed', digest=old)
        with self.assertRaisesRegex(ValueError, '직전 검토'):
            self.record(self.first, 'approved', 'peer')
        self.record(self.first, 'reviewed')
        with self.assertRaisesRegex(ValueError, '독립 승인'):
            self.check()

    def test_bom_and_runtime_source_changes_invalidate_only_matching_evidence(self):
        self.write('reviewed')
        self.record(self.first, 'reviewed')
        self.record(self.first, 'approved', 'peer')
        for name, column, match in (('runtime', 'project', self.entry['project']),
                                    ('bom', 'artifact', self.entry['modules_43'].split(', ')[-1])):
            path = self.root / f'compatibility/{name}.csv'
            original = path.read_bytes()
            with path.open(encoding='utf-8', newline='') as stream:
                records = list(csv.DictReader(stream))
            row = next(r for r in records if r['line'] == self.first[1] and r[column] == match)
            if name == 'runtime':
                row['source'] += '-updated'
            else:
                row['bom'] = row['bom'].replace('/maven/', '/maven/other/')
            with path.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
                writer.writerows(records)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, '재검토'):
                self.check()
            path.write_bytes(original)

    def test_corrupt_history_blocks_checks_and_appends(self):
        self.write('reviewed')
        self.record(self.first, 'reviewed')
        self.record(self.first, 'approved', 'peer')
        header, first, last = self.ledger.read_bytes().splitlines(keepends=True)
        for body in (first.replace(b'owner', b'other') + last, last, first + last.rstrip()):
            self.ledger.write_bytes(header + body)
            with self.assertRaises(ValueError):
                self.check()
            with self.assertRaises(ValueError):
                self.record(self.first, 'retracted')
            self.assertEqual(self.ledger.read_bytes(), header + body)

    def test_cli_checks_history_without_promoting_incomplete_work(self):
        self.write('needs-confirmation')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            reviews.main(['check'], self.root)
        self.assertEqual(caught.exception.code, 1)
        output = io.StringIO()
        with redirect_stdout(output):
            reviews.main(['record', *self.first, 'needs-confirmation', '--pr', '12', '--reviewer', 'owner',
                          '--sha256', self.sha[self.first], '--reason', '공급자 답변 필요'], self.root)
            reviews.main(['history', *self.first], self.root)
            reviews.main(['check'], self.root)
        self.assertIn('needs-confirmation owner PR #12', output.getvalue())
        self.assertIn(self.sha[self.first], output.getvalue())
        self.assertIn('독립 승인 이력 일치 0/', output.getvalue())
        with self.assertRaisesRegex(ValueError, 'decisions.csv'):
            self.record(self.first, 'approved', 'peer')
