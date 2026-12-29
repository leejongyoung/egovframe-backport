from hashlib import sha256
import json

from tests.test_receipt_archive import ReceiptFixture
from tools import provenance, receipt_archive as archive


class ReceiptRestoreTests(ReceiptFixture):
    def setUp(self):
        super().setUp()
        self.digest = self.save()
        self.restored = self.root / 'restored'

    def restore(self, source):
        archive.restore(source, self.restored, self.digest, self.run, self.attempt)

    def test_recovery_before_and_after_expiry_preserves_failed_jobs_but_not_private_inputs(self):
        (self.capture / 'summary.md').write_text('privateLog')
        self.restore(self.capture)
        first = self.restored.rename(self.root / 'moved')
        self.capture.rename(self.root / 'expired')
        self.restore(self.output)
        expected = {'receipt.json', 'summary.md'}
        for folder in (first, self.restored):
            self.assertEqual(expected, {p.name for p in folder.iterdir()})
            self.assertEqual(self.output.read_bytes(), (folder / 'receipt.json').read_bytes())
        self.output.unlink()
        archive.verify(first, self.digest, self.run, self.attempt)
        report = (first / 'summary.md').read_text(encoding='utf-8')
        self.assertEqual(report, (self.restored / 'summary.md').read_text(encoding='utf-8'))
        self.assertIn('HOLD', report)
        self.assertRegex(report, r'\| Linux \| line43 \| \d+ \| 1 \| \d+/1/0 \| \d+ \| \d+/\d+ \| 0/0/4 \|')
        self.assertRegex(report, r'\| Linux \| line51 \| \d+ \| 0 \| \d+/0/0 \| \d+ \| \d+/\d+ \| 0/0/1 \|')
        for private in ('privateLog', 'conditional', 'org.egovframe.rte', str(self.root)):
            self.assertNotIn(private, report)

    def test_no_export_on_wrong_pin_attempt_or_ledger_conflict(self):
        for source in (self.capture, self.output):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, '외부'):
                archive.restore(source, self.restored, '0' * 64, self.run, self.attempt)
            with self.assertRaises(ValueError):
                archive.restore(source, self.restored, self.digest, self.run, '1')
            self.assertFalse(self.restored.exists())
        record = json.loads(self.output.read_bytes())
        record['jobs']['control-linux-line43-2']['maven_exit'] = 0
        changed = provenance.encode(record)
        self.output.write_bytes(changed)
        self.digest = sha256(changed).hexdigest()
        with self.assertRaisesRegex(ValueError, '원장'):
            self.restore(self.output)
        self.assertFalse(self.restored.exists())

    def test_invalid_last_zip_cannot_be_replaced_by_adjacent_receipt(self):
        self.output.rename(self.capture / 'receipt.json')
        (self.capture / f"{self.rows[-1]['artifact']}.zip").write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'ZIP SHA-256'):
            self.restore(self.capture)
        self.assertFalse(self.restored.exists())

    def test_restoration_does_not_merge_overwrite_or_write_inside_capture(self):
        with self.assertRaises(ValueError):
            archive.restore(self.capture, self.capture / 'out', self.digest, self.run, self.attempt)
        self.restored.mkdir()
        sentinel = self.restored / 'summary.md'
        sentinel.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            self.restore(self.output)
        self.assertEqual(b'original', sentinel.read_bytes())
        self.assertFalse((self.restored / 'receipt.json').exists())

    def test_recheck_rejects_forged_summary_extra_files_and_linked_evidence(self):
        self.restore(self.output)
        report = self.restored / 'summary.md'
        original = report.read_bytes()
        report.write_bytes(original.replace(b'HOLD', b'PASS'))
        with self.assertRaisesRegex(ValueError, '요약'):
            archive.verify(self.restored, self.digest, self.run, self.attempt)
        report.write_bytes(original)
        extra = self.restored / 'extra'
        extra.mkdir()
        with self.assertRaisesRegex(ValueError, '목록'):
            archive.verify(self.restored, self.digest, self.run, self.attempt)
        extra.rmdir()
        for name in ('summary.md', 'receipt.json'):
            path = self.restored / name
            moved = path.rename(self.root / ('other-' + name))
            path.symlink_to(moved)
            with self.subTest(name=name), self.assertRaises(ValueError):
                archive.verify(self.restored, self.digest, self.run, self.attempt)
            path.unlink()
            moved.rename(path)
