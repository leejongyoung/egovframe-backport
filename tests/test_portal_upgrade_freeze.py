from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import phase2
from verification.transition.portal import upgrade


class FrozenUpgradeTests(unittest.TestCase):
    def setUp(self):
        base = phase2.ROOT / 'build/phase15/46'
        base.mkdir(parents=True, exist_ok=True)
        temp = TemporaryDirectory(dir=base)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.output = self.root / 'upgrade.json'
        self.run = ['--run', str(self.root)]
        self.freeze = ['--freeze-run', str(self.root / 'freeze')]
        self.hashes = {'baseline': 'a' * 64, 'migrated': 'b' * 64}
        self.pair = {'runs': [{'phase': phase, 'war_sha256': self.hashes[phase], 'boot': boot}
                              for phase, boot in upgrade.run.PHASES.items()], 'methods': [], 'dependency_changes': {}}
        self.receipt = {'run': self.root.name, 'war_sha256': self.hashes, 'release': 'HOLD', 'complete': True,
                        'trials': [{'jdk': major, 'engine': engine, 'cut': cut, 'lost': 0, 'duplicates': 0,
                                    'recovery_ns': 10, 'window_ns': 20, 'sha256': 'c' * 64}
                                   for major, engine, cut in upgrade.freeze.MATRIX]}

    def rejected(self, args):
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as failure:
            upgrade.main(args)
        self.assertEqual(failure.exception.code, 2)
        return err.getvalue()

    def test_no_mixing_with_build_or_ordinary_rollback(self):
        for flags in (['--maven', '.', '--starters', '.'], [*self.run, '--persistent'],
                      [*self.run, '--persistent-run', '.']):
            with self.subTest(flags=flags):
                self.rejected([*flags, *self.freeze, '--output', str(self.output)])
                self.assertFalse(self.output.exists())

    def test_rejects_unrelated_portal_or_war(self):
        for change in ({'run': 'other'}, {'war_sha256': {**self.hashes, 'baseline': 'd' * 64}}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'WAR 불일치'):
                upgrade.summarize(self.root, self.pair, None, frozen=self.receipt | change)

    def test_full_and_partial_replay_cannot_exchange_receipts(self):
        args = [*self.run, *self.freeze]
        verify = ['--verify', str(self.output)]
        with patch.object(upgrade.parity, 'compare', return_value=self.pair), \
                patch.object(upgrade.freeze, 'verify', return_value=self.receipt) as verifier, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(upgrade.main([*args, '--output', str(self.output)]), 0)
            data = json.loads(self.output.read_bytes())
            self.assertEqual(data['database_restore'], 'SAMPLE_RECOVERED')
            self.assertIsNone(data['persistent'])
            self.assertEqual(data['release'], 'HOLD')
            self.assertEqual(upgrade.main([*args, *verify]), 0)
            self.assertIn('불일치', self.rejected([*self.run, *verify]))
            for field in ('jdk', 'engine', 'cut'):
                with self.subTest(field=field):
                    trials = self.receipt['trials']
                    subset = [row for row in trials if row[field] == trials[0][field]]
                    verifier.return_value = self.receipt | {'complete': False, 'trials': subset}
                    self.assertIn('불일치', self.rejected([*args, *verify]))
                    partial = self.root / f'{field}.json'
                    self.assertEqual(upgrade.main([*args, '--output', str(partial)]), 1)
                    report = json.loads(partial.read_bytes())
                    self.assertEqual(report['database_restore'], 'INCOMPLETE')
                    self.assertEqual(report['freeze']['trials'], subset)
