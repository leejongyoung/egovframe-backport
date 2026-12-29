from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
import unittest
from unittest.mock import patch

from tests import test_native_compare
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


class HistoricalRecoveryTests(unittest.TestCase):
    def setUp(self):
        # 기존 원본·대조군·진단 ZIP 구성기를 사용하되 영수증 해시는 시험별로 별도 고정한다.
        data = test_native_compare.NativeComparisonTest()
        self.addCleanup(data.doCleanups)
        data.setUp()
        data.capture()
        self.captures = dict(original=data.before, control=data.after, diagnostic=data.diagnostic)
        self.receipts = data.before.parent / 'receipts'
        self.receipts.mkdir()
        self.output = data.before.parent / 'recovered'
        history = {}
        for variant, (pin, _) in archive.HISTORY.items():
            path = self.receipts / f"{pin['id']}-{pin['attempt']}.json"
            digest = archive.archive(self.captures[variant], path, pin['id'], pin['attempt'])
            history[variant] = (pin, digest)
        self.enterContext(patch.object(archive, 'HISTORY', history))
        self.last = self.receipts / f"{history['diagnostic'][0]['id']}-1.json"

    def restore(self):
        return archive.restore_all(self.captures, self.receipts, self.output)

    def test_relocated_pairs_recheck_without_sources_and_preserve_maven_failures(self):
        results = self.restore()
        for path in (*self.captures.values(), self.receipts):
            path.rename(path.with_suffix('.expired'))
        moved = self.output.rename(self.output.with_suffix('.moved'))
        self.assertEqual(results, archive.verify_all(moved))
        self.assertIn('original', results[0])
        self.assertIn('0/6', results[0])
        for pin, digest in archive.HISTORY.values():
            zips = moved / f"{pin['id']}-zips"
            receipt = moved / f"{pin['id']}-receipt"
            self.assertEqual(digest, sha256((zips / 'receipt.json').read_bytes()).hexdigest())
            self.assertEqual((zips / 'summary.md').read_bytes(), (receipt / 'summary.md').read_bytes())
        report = receipt / 'summary.md'
        report.write_bytes(report.read_bytes().replace(b'HOLD', b'PASS'))
        with self.assertRaisesRegex(ValueError, '요약'):
            archive.verify_all(moved)
        receipt.rename(moved.parent / 'removed')
        with self.assertRaisesRegex(ValueError, '목록'):
            archive.verify_all(moved)

    def test_recheck_with_originals_reads_both_inputs_again(self):
        results = self.restore()
        self.assertEqual(results, archive.verify_all(self.output, self.captures, self.receipts))
        folder = self.captures['diagnostic']
        zipped = next(folder.glob('*.zip'))
        for path in (zipped, zipped.with_suffix('') / 'work/result.json', self.last):
            original = path.read_bytes()
            path.write_bytes(original + b' ')
            with self.subTest(path=path), self.assertRaises(ValueError):
                archive.verify_all(self.output, self.captures, self.receipts)
            self.assertEqual(results, archive.verify_all(self.output))
            path.write_bytes(original)

    def test_same_content_does_not_make_links_independent(self):
        self.restore()
        run = archive.HISTORY['diagnostic'][0]['id']
        zips = self.output / f'{run}-zips'
        receipt = self.output / f'{run}-receipt'
        for path, other in ((zips / 'receipt.json', self.last),
                            (receipt / 'receipt.json', zips / 'receipt.json'),
                            (zips / 'summary.md', receipt / 'summary.md')):
            path.unlink()
            path.hardlink_to(other)
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, '독립'):
                archive.verify_all(self.output)
            path.unlink()
            path.write_bytes(other.read_bytes())

    def test_incomplete_reused_and_extra_input_sets_do_not_restore(self):
        before = self.captures['original']
        for paths in ({'original': before}, dict(self.captures, diagnostic=before),
                      dict(self.captures, extra=before)):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                archive.restore_all(paths, self.receipts, self.output)
            self.assertFalse(self.output.exists())

    def test_duplicate_or_partial_cli_input_does_not_silently_select_a_source(self):
        inputs = [arg for key, folder in self.captures.items() for arg in (f'--{key}', str(folder))]
        inputs.extend(['--receipts', str(self.receipts)])
        self.restore()
        for options in (inputs[:-2], ['--original', str(self.captures['control']), *inputs]):
            with self.subTest(options=options), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                archive.main(['verify-all', '--input', str(self.output), *options])
            self.assertEqual(2, error.exception.code)

    def test_mislinked_inventory_or_missing_extraction_cannot_back_valid_zips(self):
        folder = self.captures['diagnostic']
        path = folder / 'artifacts.json'
        original = path.read_bytes()
        inventory = json.loads(original)
        entry = inventory['artifacts'][0]
        entry['workflow_run']['id'] = int(archive.HISTORY['control'][0]['id'])
        path.write_bytes(json.dumps(inventory).encode())
        with self.assertRaisesRegex(ValueError, 'artifacts.json'):
            self.restore()
        self.assertFalse(self.output.exists())
        path.write_bytes(original)
        (folder / entry['name']).rename(folder.parent / 'missing')
        with self.assertRaisesRegex(ValueError, '목록'):
            self.restore()
        self.assertFalse(self.output.exists())

    def test_zip_only_sets_remain_independent_of_expired_metadata(self):
        for variant, folder in self.captures.items():
            relocated = folder.parent / f'{variant}-zips'
            relocated.mkdir()
            for path in folder.glob('*.zip'):
                path.rename(relocated / path.name)
            self.captures[variant] = relocated
        self.restore()
        for pin, _ in archive.HISTORY.values():
            run = pin['id']
            original = self.receipts / f"{run}-{pin['attempt']}.json"
            for kind in ('zips', 'receipt'):
                recovered = self.output / f'{run}-{kind}' / 'receipt.json'
                self.assertFalse(original.samefile(recovered))
                self.assertEqual(original.read_bytes(), recovered.read_bytes())

    def test_incomplete_or_stale_last_capture_leaves_no_earlier_pairs(self):
        folder = self.captures['diagnostic']
        path = next(folder.glob('*.zip'))
        extra = folder / 'stale.ZIP'
        extra.write_bytes(path.read_bytes())
        for missing in (False, True):
            if missing:
                extra.unlink()
                path.unlink()
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, 'ZIP 목록'):
                self.restore()
            self.assertFalse(self.output.exists())

    def test_missing_or_substituted_receipt_cannot_be_rebuilt_from_valid_zips(self):
        self.last.unlink()
        with self.assertRaisesRegex(ValueError, '목록'):
            self.restore()
        other = next(self.receipts.iterdir())
        self.last.write_bytes(other.read_bytes())
        with self.assertRaisesRegex(ValueError, '외부'):
            self.restore()
        self.assertEqual(other.read_bytes(), self.last.read_bytes())
        self.assertFalse(self.output.exists())

    def test_existing_or_nested_output_is_untouched(self):
        self.restore()
        with self.assertRaises(FileExistsError):
            self.restore()
        archive.verify_all(self.output)
        nested = self.captures['diagnostic'] / 'nested'
        with self.assertRaises(ValueError):
            archive.restore_all(self.captures, self.receipts, nested)
        self.assertFalse(nested.exists())
