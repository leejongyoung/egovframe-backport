import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from tools import phase2, provenance, sbom, sbom_board, sbom_diff, sbom_history


class BoardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.history = self.root / 'history'
        self.output = self.root / 'report' / 'board.html'

    def snapshot(self, version, digest):
        for line, (name, receipt) in sbom_history.FILES.items():
            group, artifact = 'org.springframework', 'spring-core'
            pinned, sha = sbom.pinned_jars(line)[group, artifact]
            core = dict(sbom.library(group, artifact, pinned), hashes=sbom.hashes(sha))
            driver = sbom.library('org.example', 'driver', version if line == '4.3.2' else '1', 'tests')
            driver['hashes'] = sbom.hashes(digest * 64)
            doc = sbom.document(line, 'verification-resolved', 'build', {}, [core, driver])
            source = self.root / name
            source.write_bytes(provenance.encode(doc))
            data = provenance.receipt(phase2.ROOT, line, source)
            (self.root / receipt).write_bytes(provenance.encode(data))
        return sbom_history.snapshot(self.root, self.history)

    def render(self, before, after):
        with redirect_stdout(StringIO()):
            return sbom_board.main(['--history', str(self.history), before, after,
                                    '--output', str(self.output), '--strict'])

    def test_version_replacement_is_not_hash_drift_across_versions_or_lines(self):
        before, after = self.snapshot('1', 'a'), self.snapshot('2', 'b')
        self.assertEqual(1, self.render(before, after))
        html = self.output.read_text(encoding='utf-8')
        self.assertNotIn(str(self.root), html)
        self.assertEqual(1, html.count('SHA-256 해시 불일치'))
        self.assertIn('기준 2개 · 비교 2개 · 공통 1개', html)
        self.assertIn('기준 2개 · 비교 2개 · 공통 2개', html)
        for line, state, version in [('4.3.2', 'removed', '1'), ('4.3.2', 'added', '2'),
                                     ('5.1.0-Beta-2', 'changed', '1')]:
            row = html.split(f'<details class="record" data-line="{line}" data-state="{state}">')[1]
            row = row.split('</details>')[0]
            self.assertIn('org.example:driver:tests@' + version, row)
            self.assertEqual('a' * 64 in row, state != 'added')
            self.assertEqual('b' * 64 in row, state != 'removed')

    def test_identical_snapshot_keeps_browsable_common_coordinates(self):
        digest = self.snapshot('1', 'a')
        self.assertEqual(0, self.render(digest, digest))
        html = self.output.read_text(encoding='utf-8')
        self.assertEqual(2, html.count('비교 항목 차이 없음'))
        self.assertEqual(2, html.count('org.example:driver:tests@1'))
        self.assertNotIn('이 좌표 없음', html)

    def test_reidentified_invalid_receipt_cannot_overwrite_report(self):
        digest = self.snapshot('1', 'a')
        directory = self.history / digest
        (directory / 'receipt-4.3.2.json').write_bytes(b'{}')
        altered = sbom_history.identify(directory)
        directory.rename(self.history / altered)
        self.output.parent.mkdir()
        self.output.write_bytes(b'previous')
        with redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit):
            self.render(altered, altered)
        self.assertIn('영수증 불일치', err.getvalue())
        self.assertEqual(b'previous', self.output.read_bytes())

    def test_missing_algorithm_is_not_mismatch_and_license_markup_is_text(self):
        old = sbom_diff.Component({}, ('</dd><script>alert(1)</script>',), '')
        new = sbom_diff.Component({'SHA-256': 'a' * 64}, (), 'required')
        row = sbom_board.record('4.3.2', 'changed', 'g:a@1', old, new)
        self.assertIn('SHA-256 해시 기재 차이', row)
        self.assertNotIn('해시 불일치', row)
        self.assertIn('scope 변경', row)
        self.assertIn('라이선스 변경', row)
        self.assertNotIn('<script>', row)
        self.assertIn('&lt;script&gt;', row)
