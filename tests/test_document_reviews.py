import csv
import hashlib
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools import catalog, document_reviews as reviews, submission


class DocumentReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'contribution').mkdir()
        self.ledger = self.root / reviews.LEDGER
        with self.ledger.open('w', encoding='utf-8', newline='') as stream:
            csv.writer(stream, lineterminator='\n').writerow(reviews.FIELDS)
        self.first = 'contribution/issue-503.md'
        self.second = 'contribution/issue-505.md'
        self.sha = hashlib.sha256(b'draft').hexdigest()
        for name in (self.first, self.second, *reviews.SEPARATE):
            (self.root / name).write_bytes(b'draft')
        self.pins = {self.first: self.sha, self.second: self.sha}
        self.enterContext(patch.object(submission, 'DRAFTS', self.pins))

    def decide(self, state, name=None, sha=None):
        reviews.record(self.root, name or self.first, state, sha or self.sha, 'reviewer', '경로, 버전 대조')

    def status(self):
        return {name: state for name, _, state, _ in reviews.check(self.root)}

    def cli(self, *args):
        output = io.StringIO()
        with patch.object(catalog, 'ROOT', self.root), patch('sys.argv', ['document_reviews', *args]), \
                redirect_stdout(output):
            reviews.main()
        return output.getvalue()

    def test_same_bytes_do_not_transfer_approval_and_later_decision_supersedes_it(self):
        self.decide('approved')
        first = self.ledger.read_bytes()
        self.assertEqual(self.status(), {self.first: 'approved', self.second: 'pending',
                                         reviews.PR: 'pending', reviews.LETTER: 'pending'})
        self.decide('changes-requested')
        self.assertTrue(self.ledger.read_bytes().startswith(first))
        self.assertEqual(self.status()[self.first], 'changes-requested')
        records = list(reviews.history(self.root))
        self.assertEqual([row['state'] for row in records], ['approved', 'changes-requested'])
        self.assertEqual(records[0]['reason'], '경로, 버전 대조')

    def test_changed_draft_needs_both_new_pin_and_new_decision(self):
        self.decide('approved')
        path = self.root / self.first
        path.write_bytes(b'draft\n')
        changed = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.status()
        with self.assertRaisesRegex(ValueError, '제출 목록'):
            self.decide('approved', sha=changed)
        self.pins[self.first] = changed
        self.assertEqual(self.status()[self.first], 'pending')
        with self.assertRaisesRegex(ValueError, '검토한 SHA-256'):
            self.decide('approved')
        self.decide('deferred', sha=changed)
        self.assertEqual(self.status()[self.first], 'deferred')
        path.write_bytes(b'draft')
        self.pins[self.first] = self.sha
        self.assertEqual(self.status()[self.first], 'pending')
        self.assertEqual([row['sha256'] for row in reviews.history(self.root)], [self.sha, changed])

    def test_pr_text_change_does_not_carry_approval_or_expand_package(self):
        self.decide('approved', reviews.PR)
        self.assertEqual(self.status()[reviews.PR], 'approved')
        (self.root / reviews.PR).write_bytes(b'revision')
        self.assertEqual(self.status()[reviews.PR], 'pending')
        self.assertNotIn(reviews.PR, submission.DRAFTS)

    def test_corrupt_or_reordered_history_blocks_reads_and_appends(self):
        self.decide('approved')
        self.decide('deferred', self.second)
        header, first, second = self.ledger.read_bytes().splitlines(keepends=True)
        for body in (first.replace(b'approved', b'deferred') + second, second, second + first, first + first,
                     first + second.rstrip()):
            with self.subTest(body=body):
                self.ledger.write_bytes(header + body)
                with self.assertRaises(ValueError):
                    self.status()
                with self.assertRaises(ValueError):
                    self.decide('reviewing')
                self.assertEqual(self.ledger.read_bytes(), header + body)

    def test_invalid_inputs_and_linked_files_cannot_receive_decisions(self):
        before = self.ledger.read_bytes()
        for name, state, reviewer, reason in (
            ('contribution/../README.md', 'approved', 'reviewer', '범위 확인'),
            (self.first, 'pending', 'reviewer', '범위 확인'),
            (self.first, 'approved', '', '범위 확인'),
            (self.first, 'approved', 'reviewer', '  '),
            (self.first, 'approved', 'reviewer', '메모\n추가'),
            (self.first, 'approved', 'reviewer', '가' * 1025),
        ):
            with self.subTest(name=name, state=state, reviewer=reviewer, reason=reason), self.assertRaises(ValueError):
                reviews.record(self.root, name, state, self.sha, reviewer, reason)
        path = self.root / self.first
        path.unlink()
        path.symlink_to(self.root / self.second)
        with self.assertRaisesRegex(ValueError, '일반 파일'):
            self.decide('approved')
        target = self.ledger.rename(self.root / 'other.csv')
        self.ledger.symlink_to(target)
        with self.assertRaisesRegex(ValueError, '일반 파일'):
            self.decide('approved', self.second)
        self.assertEqual(target.read_bytes(), before)

    def test_cli_gate_is_scoped_and_history_includes_superseded_decisions(self):
        self.assertIn(f'미승인 문서 {len(self.status())}건', self.cli('check'))
        self.assertIn('과거 결정 0건', self.cli('history'))
        self.cli('record', self.first, 'reviewing', '--sha256', self.sha, '--reviewer', 'reviewer',
                 '--reason', '대조 중')
        self.decide('approved')
        self.decide('deferred', self.second)
        output = self.cli('history', self.first)
        self.assertLess(output.index('reviewing'), output.index('approved'))
        self.assertNotIn(self.second, output)
        self.assertIn('미승인 문서 0건', self.cli('check', self.first, '--require-approved'))
        with self.assertRaises(SystemExit) as caught:
            self.cli('check', '--require-approved')
        self.assertEqual(caught.exception.code, 1)
