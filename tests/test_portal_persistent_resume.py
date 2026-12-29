from copy import deepcopy
import hashlib
import unittest

from verification.transition.portal.persistent import flow, resume


class ResumeTests(unittest.TestCase):
    def setUp(self):
        digest = hashlib.sha256(flow.CONTENT).hexdigest()
        audit = [{'actor': actor, 'action': action, 'createdAt': f'2026-12-29T11:32:0{i}'}
                 for i, (actor, action) in enumerate((('editor', 'APPLY'), ('editor', 'ATTACH'),
                                                      ('approver', 'APPROVE'), ('editor', 'APPLY'),
                                                      ('editor', 'ATTACH')))]
        entry = [flow.item(6, flow.TITLE), *flow.SEED]
        self.before = deepcopy({'boot': flow.BOOTS['before'], 'id': 6, 'entry': flow.SEED, 'rows': entry,
                                'attachment_sha256': digest, 'audit': audit[:2], 'summary': None})
        approved = flow.item(6, flow.TITLE, 'APPROVED')
        new = flow.item(9, flow.TITLE)
        self.result = {'boot': flow.BOOTS['restore'], 'entry': entry, 'entry_audit': deepcopy(audit[:2]),
                       'entry_attachment_sha256': digest, 'conflicts': ['requestKey', 'attachment', 'approval'],
                       'approved': approved, 'reapplied': new, 'rows': deepcopy([new, approved, *flow.SEED]),
                       'audit': audit[:3], 'new_audit': audit[3:], 'attachment_sha256': digest,
                       'new_attachment_sha256': digest, 'summary': {'day': '2026-12-29', 'pending': 3, 'approved': 4}}
        resume.check(self.result, self.before)

    def test_response_ids_bind_to_restored_and_new_rows_even_with_sequence_gaps(self):
        for key in ('approved', 'reapplied'):
            result = deepcopy(self.result)
            result[key]['id'] = 8
            with self.subTest(key=key), self.assertRaises(ValueError):
                resume.check(result, self.before)

    def test_replayed_attachment_time_cannot_replace_original_audit(self):
        for key in ('entry_audit', 'audit'):
            self.result[key][1]['createdAt'] = '2026-12-29T11:32:02'
        with self.assertRaises(ValueError):
            resume.check(self.result, self.before)

    def test_duplicate_approval_or_missing_new_attachment_cannot_hide_behind_counts(self):
        for key, value in [('audit', [*self.result['audit'], self.result['audit'][-1]]),
                           ('new_audit', self.result['new_audit'][:1]), ('new_attachment_sha256', '0' * 64),
                           ('conflicts', ['attachment', 'approval']),
                           ('summary', {'day': '2026-12-29', 'pending': 2, 'approved': 4})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                resume.check({**self.result, key: value}, self.before)
