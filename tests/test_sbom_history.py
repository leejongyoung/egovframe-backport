import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from tools import phase2, provenance, sbom, sbom_history


class HistoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.history = self.root / 'history'
        self.source = self.root / 'private-run'
        self.source.mkdir()
        self.core = {}
        for line in phase2.CURRENT:
            group, name = 'org.springframework', 'spring-core'
            version, digest = sbom.pinned_jars(line)[group, name]
            self.core[line] = dict(sbom.library(group, name, version), hashes=sbom.hashes(digest))
            self.record(line)

    def record(self, line, *extra):
        source = self.source / f'verification-resolved-{line}.cdx.json'
        doc = sbom.document(line, 'verification-resolved', 'build', {}, [self.core[line], *extra])
        source.write_bytes(provenance.encode(doc))
        receipt = provenance.receipt(phase2.ROOT, line, source)
        (self.source / f'receipt-{line}.json').write_bytes(provenance.encode(receipt))

    def save(self):
        return sbom_history.snapshot(self.source, self.history)

    def test_same_filenames_preserve_both_runs_and_report_each_line_separately(self):
        external = sbom.library('org.example', 'driver', '1.0', 'tests')
        self.record('4.3.2', dict(external, hashes=sbom.hashes('a' * 64)))
        before = self.save()
        self.record('4.3.2', dict(external, hashes=sbom.hashes('b' * 64)))
        self.record('5.1.0-Beta-2', dict(external, hashes=sbom.hashes('c' * 64)))
        after = self.save()
        output = self.root / 'diff.md'
        with redirect_stdout(StringIO()):
            status = sbom_history.main(['compare', before, after, '--history', str(self.history),
                                        '--output', str(output), '--strict'])
        self.assertEqual(status, 1)
        report = output.read_text(encoding='utf-8')
        self.assertNotIn('private-run', report)
        left, right = report.split('## 5.1.0-Beta-2')
        self.assertIn('org.example:driver:tests@1.0', left)
        self.assertIn(f'SHA-256 해시 불일치 | {"a" * 64} | {"b" * 64}', left)
        self.assertIn('제거 0개 · 공통 1개 · 추가 1개', right)
        self.assertNotIn('해시 불일치', right)

    def test_corruption_is_not_silently_repaired_by_repeating_snapshot(self):
        baseline = self.save()
        self.assertEqual(self.save(), baseline)
        self.assertFalse(sbom_history.compare(self.history, baseline, baseline)[1])
        path = self.history / baseline / 'receipt-4.3.2.json'
        path.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'ID 불일치'):
            sbom_history.compare(self.history, baseline, baseline)
        with self.assertRaisesRegex(ValueError, 'ID 불일치'):
            self.save()
        self.assertEqual(path.read_bytes(), b'{}')

    def test_stale_receipt_cannot_publish_partial_pair(self):
        source = self.source / 'verification-resolved-5.1.0-Beta-2.cdx.json'
        source.write_bytes(source.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, '영수증 불일치'):
            self.save()
        self.assertEqual(list(self.history.iterdir()), [])

    def test_swapped_lines_and_managed_inventories_are_not_samples(self):
        source = self.source / 'verification-resolved-4.3.2.cdx.json'
        wrong = self.source / 'verification-resolved-5.1.0-Beta-2.cdx.json'
        source.write_bytes(wrong.read_bytes())
        with self.assertRaisesRegex(ValueError, '검증 빌드 목록'):
            self.save()
        source.write_bytes(provenance.encode(sbom.document('4.3.2', 'managed', 'pre-build', {}, [])))
        with self.assertRaisesRegex(ValueError, '검증 빌드 목록'):
            self.save()
