import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from tools import phase2, provenance, sbom, sbom_history, sbom_lifecycle


def driver(version, digest, classifier=None):
    return dict(sbom.library('org.example', 'driver', version, classifier), hashes=sbom.hashes(digest * 64))


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.history = self.root / 'history'
        self.output = self.root / 'timeline.md'
        self.core = {}
        for line in phase2.CURRENT:
            group, name = 'org.springframework', 'spring-core'
            version, digest = sbom.pinned_jars(line)[group, name]
            self.core[line] = dict(sbom.library(group, name, version), hashes=sbom.hashes(digest))
        self.record('5.1.0-Beta-2', driver('1', 'd'))

    def record(self, line, *extra):
        name, receipt = sbom_history.FILES[line]
        source = self.root / name
        doc = sbom.document(line, 'verification-resolved', 'build', {}, [self.core[line], *extra])
        source.write_bytes(provenance.encode(doc))
        (self.root / receipt).write_bytes(provenance.encode(provenance.receipt(phase2.ROOT, line, source)))

    def snapshot(self, *extra):
        self.record('4.3.2', *extra)
        return sbom_history.snapshot(self.root, self.history)

    def run_cli(self, *points):
        args = ['--history', str(self.history), '--output', str(self.output), '--strict']
        for number, digest in enumerate(points, 1):
            args.extend(['--record', f'run-{number}', digest])
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return sbom_lifecycle.main(args)

    def test_round_trip_keeps_intermediate_absence_and_changes_across_gap(self):
        baseline = self.snapshot(driver('1', 'a'))
        gap = self.snapshot(driver('2', 'b'), driver('1', 'a', 'tests'))
        back = self.snapshot(driver('1', 'c'))
        self.assertEqual(self.run_cli(baseline, gap, gap, back, baseline), 1)
        report = self.output.read_text(encoding='utf-8')
        self.assertNotIn(str(self.root), report)
        left, right = report.split('## 5.1.0-Beta-2')
        self.assertIn('| 2 | 3 | 2 | 1 | 0 | 0 |', left)
        self.assertIn('| 3 | 3 | 0 | 0 | 0 | 0 |', left)
        self.assertIn('| 4 | 2 | 0 | 2 | 1 | 1 |', left)
        self.assertIn('`org.example:driver@1` | 범위 밖 | 1 | 5 | 관측 | '
                      '2 미관측 · 4 재등장 · 4 기록 변경 · 5 기록 변경', left)
        for key in ('driver@2', 'driver:tests@1'):
            self.assertIn(f'`org.example:{key}` | 범위 밖 | 2 | 3 | 미관측 | 2 추가 · 4 미관측', left)
        self.assertIn(f'1 → 4 | SHA-256 해시 불일치 | {"a" * 64} | {"c" * 64}', left)
        self.assertIn(f'4 → 5 | SHA-256 해시 불일치 | {"c" * 64} | {"a" * 64}', left)
        self.assertIn('`org.example:driver@1` | 범위 밖 | 1 | 5 | 관측 | —', right)
        self.assertIn('| 일치 | 1 | 5 | 관측 | —', right)
        self.assertNotIn('해시 불일치', right)

    def test_distinct_builds_with_same_inventory_are_not_changes(self):
        first = self.snapshot(driver('1', 'a'), driver('1', 'b', 'tests'))
        second = self.snapshot(driver('1', 'b', 'tests'), driver('1', 'a'))
        self.assertEqual(self.run_cli(first, second, second), 0)
        self.assertIn(f'| 3 | `run-3` | `{second}` |', self.output.read_text(encoding='utf-8'))
        for label in ('same', '../other'):
            with self.assertRaisesRegex(ValueError, '빌드 식별자'):
                sbom_lifecycle.report(self.history, [('same', first), (label, second)])

    def test_readdressed_mixed_middle_receipt_cannot_overwrite_report(self):
        first = self.snapshot()
        middle = self.snapshot(driver('1', 'a'))
        receipt = sbom_history.FILES['4.3.2'][1]
        folder = self.history / middle
        (folder / receipt).write_bytes((self.history / first / receipt).read_bytes())
        mixed = sbom_history.identify(folder)
        folder.rename(self.history / mixed)
        self.output.write_bytes(b'previous')
        with self.assertRaises(SystemExit) as caught:
            self.run_cli(first, mixed, first)
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')

    def test_output_cannot_follow_links_or_publish_inside_history(self):
        first = self.snapshot()
        inside = self.history / first / 'report.md'
        self.output.symlink_to(inside)
        for self.output in (self.output, inside):
            with self.assertRaises(SystemExit) as caught:
                self.run_cli(first, first)
            self.assertEqual(caught.exception.code, 2)
        self.assertFalse(inside.exists())
