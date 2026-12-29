from copy import deepcopy
import hashlib
import unittest

from verification.transition.portal.persistent import flow


class PersistentFlowTests(unittest.TestCase):
    def setUp(self):
        pending = flow.item(6, flow.TITLE)
        approved = flow.item(6, flow.TITLE, 'APPROVED')
        audit = [{'actor': 'editor', 'action': 'APPLY', 'createdAt': '2026-12-29T11:32:01.123456'},
                 {'actor': 'editor', 'action': 'ATTACH', 'createdAt': '2026-12-29T11:32:02'},
                 {'actor': 'approver', 'action': 'APPROVE', 'createdAt': '2026-12-29T11:32:03'}]
        before = {'boot': flow.BOOTS['before'], 'id': 6, 'entry': flow.SEED, 'rows': [pending, *flow.SEED],
                  'attachment_sha256': hashlib.sha256(flow.CONTENT).hexdigest(), 'audit': audit[:2], 'summary': None}
        switch = {**before, 'boot': flow.BOOTS['switch'], 'entry': before['rows'], 'rows': [approved, *flow.SEED],
                  'audit': audit, 'summary': {'day': '2026-12-29', 'pending': 2, 'approved': 4}}
        # 충돌한 INSERT가 번호를 소비할 수 있으므로 바로 다음 번호일 필요는 없다.
        restore = {**switch, 'boot': before['boot'], 'summary': None,
                   'rows': [flow.item(9, flow.TITLE), *switch['rows']]}
        self.stages = [deepcopy(stage) for stage in (before, switch, restore)]
        flow.check(self.stages)

    def test_live_database_cannot_stand_in_for_restored_backup(self):
        self.stages[2]['entry'] = self.stages[1]['rows']
        with self.assertRaisesRegex(ValueError, '대기 신청'):
            flow.check(self.stages)

    def test_same_counts_cannot_hide_changes_to_original_rows_or_file(self):
        for key, value in [('attachment_sha256', hashlib.sha256(b'replacement').hexdigest()),
                           ('rows', [*self.stages[2]['rows'][:-1], flow.item(1, '변경', 'APPROVED')])]:
            stages = deepcopy(self.stages)
            stages[2][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                flow.check(stages)

    def test_replaying_events_instead_of_restoring_timestamps_fails(self):
        self.stages[1]['audit'][1]['createdAt'] = '2026-12-29T11:32:03'
        with self.assertRaisesRegex(ValueError, '감사 기록'):
            flow.check(self.stages)

    def test_sequence_must_advance_after_restore(self):
        self.stages[2]['rows'][0]['id'] = self.stages[0]['id']
        with self.assertRaisesRegex(ValueError, '신청 번호'):
            flow.check(self.stages)

    def test_batch_must_count_the_new_approval(self):
        self.stages[1]['summary'].update(pending=3, approved=3)
        with self.assertRaisesRegex(ValueError, '집계'):
            flow.check(self.stages)
