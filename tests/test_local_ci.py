import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.local_ci import Step, artifact, execute


class LocalCiTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.work = self.root / 'current'
        self.work.mkdir()
        (self.work / 'input.json').write_text('{"line":"4.3.2"}', encoding='utf-8')
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def test_empty_discovery_preserves_earlier_summary_but_stops_the_run(self):
        (self.work / 'tests').mkdir()
        steps = (Step('-m json.tool input.json', ('catalog.md',), summary=True),
                 Step('-m unittest discover -s tests'),
                 Step('-m json.tool input.json after.json'))
        records = []
        with self.assertRaises((subprocess.CalledProcessError, ValueError)):
            execute(self.work, steps, records)
        self.assertEqual([row['status'] for row in records], ['passed', 'failed', 'not_run'])
        self.assertEqual(records[1]['tests'], 0)
        self.assertEqual(json.loads((self.work / 'catalog.md').read_bytes()), {'line': '4.3.2'})
        self.assertFalse((self.work / 'after.json').exists())

    def test_previous_run_cannot_supply_missing_output_even_on_exit_zero(self):
        old = self.root / 'previous'
        old.mkdir()
        (old / 'summary.md').write_text('previous', encoding='utf-8')
        records = []
        with self.assertRaisesRegex(ValueError, 'summary.md'):
            execute(self.work, (Step('-m json.tool input.json result.json', ('summary.md',)),), records)
        self.assertEqual(records[0]['exit'], 0)
        self.assertEqual(records[0]['status'], 'failed')
        (self.work / 'summary.md').symlink_to(old / 'summary.md')
        with self.assertRaises(ValueError):
            artifact(self.work, 'summary.md')

    def test_matrix_report_must_be_nonempty_and_unambiguous(self):
        pattern = 'run-*/summary.md'
        first = self.work / 'run-a/summary.md'
        first.parent.mkdir()
        first.touch()
        with self.assertRaises(ValueError):
            artifact(self.work, pattern)
        first.write_text('first', encoding='utf-8')
        self.assertEqual(artifact(self.work, pattern), 'run-a/summary.md')
        second = self.work / 'run-b/summary.md'
        second.parent.mkdir()
        second.write_text('second', encoding='utf-8')
        with self.assertRaises(ValueError):
            artifact(self.work, pattern)
