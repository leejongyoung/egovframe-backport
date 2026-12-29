import hashlib
import unittest

from verification.transition.portal.persistent import flow, outage


class OutageTests(unittest.TestCase):
    def setUp(self):
        self.marks = {'verified': 223, 'ready': 201, 'restoring': 165, 'captured': 118, 'stopped': 100}
        digest = hashlib.sha256(flow.CONTENT).hexdigest()
        audit = [{'action': action, 'actor': 'approver' if action == 'APPROVE' else 'editor',
                  'createdAt': f'2026-12-29T11:32:0{i}'}
                 for i, action in enumerate(('APPLY', 'ATTACH', 'APPROVE', 'APPLY', 'ATTACH'))]
        rows = [flow.item(6, flow.TITLE), *flow.SEED]
        self.before = {'boot': flow.BOOTS['before'], 'id': 6, 'entry': flow.SEED, 'rows': rows,
                       'audit': audit[:2], 'attachment_sha256': digest, 'summary': None}
        new = flow.item(9, flow.TITLE)
        approved = flow.item(6, flow.TITLE, 'APPROVED')
        self.resumed = {'boot': flow.BOOTS['restore'], 'entry': rows, 'entry_audit': audit[:2],
                        'entry_attachment_sha256': digest, 'conflicts': ['requestKey', 'attachment', 'approval'],
                        'approved': approved, 'reapplied': new, 'rows': [new, approved, *flow.SEED],
                        'audit': audit[:3], 'new_audit': audit[3:], 'attachment_sha256': digest,
                        'new_attachment_sha256': digest, 'summary': {'day': '2026-12-29', 'pending': 3, 'approved': 4}}

    def test_ready_excludes_business_checks_and_new_commits_do_not_count_as_duplicates(self):
        self.assertEqual(outage.measure(self.marks, self.before, self.resumed),
                         {'backup_ns': 18, 'window_ns': 101, 'recovery_ns': 36, 'verification_ns': 22,
                          'lost': 0, 'duplicates': 0})

    def test_missing_or_ambiguous_intervals_are_not_zero_duration(self):
        missing = self.marks.copy()
        del missing['verified']
        for marks in (missing, {**self.marks, 'start': 42}, {**self.marks, 'stopped': True},
                      {**self.marks, 'stopped': 0}, {**self.marks, 'captured': 118.0},
                      {**self.marks, 'restoring': 117}, {**self.marks, 'verified': 201}):
            with self.subTest(marks=marks), self.assertRaises(ValueError):
                outage.measure(marks, self.before, self.resumed)

    def test_equal_totals_do_not_mask_lost_and_repeated_work(self):
        rows = self.resumed['entry']
        audit = self.resumed['entry_audit']
        changed = {**self.resumed, 'entry': [rows[1], *rows[1:]], 'entry_attachment_sha256': '0' * 64,
                   'entry_audit': [audit[0], {**audit[0], 'createdAt': audit[1]['createdAt']}]}
        with self.assertRaisesRegex(ValueError, '손실 3건·중복 2건'):
            outage.measure(self.marks, self.before, changed)

    def test_valid_entry_does_not_prove_verified_recovery(self):
        for changes in ({'entry_audit': self.resumed['entry_audit'][::-1]},
                        {'audit': self.resumed['audit'][:2]}, {'new_attachment_sha256': None}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                outage.measure(self.marks, self.before, {**self.resumed, **changes})
