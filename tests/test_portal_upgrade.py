from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import phase2
from verification.transition.portal import upgrade


class PortalUpgradeTests(unittest.TestCase):
    def setUp(self):
        base = phase2.ROOT / 'build/phase14/37'
        base.mkdir(parents=True, exist_ok=True)
        temp = TemporaryDirectory(dir=base)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / 'upgrade.json'
        self.build = ['--maven', '.', '--starters', '.', '--persistent', '--output', str(self.output)]
        self.replay = ['--run', str(self.root), '--output', str(self.output)]

    def rejected(self, args):
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as failure:
            upgrade.main(args)
        self.assertEqual(failure.exception.code, 2)
        return err.getvalue()

    def test_build_exit_or_failed_tests_stop_before_deployment(self):
        for failure in (None, {'runs': [{'passed': True}, {'passed': False}]}):
            with self.subTest(failure=failure), patch.object(upgrade.run, 'build', return_value=(self.root, failure)):
                self.assertEqual(upgrade.main(self.build), 1)
                self.assertFalse(self.output.exists())

    def test_missing_portal_records_do_not_become_a_successful_replay(self):
        self.assertIn('results.json', self.rejected(self.replay))
        self.assertFalse(self.output.exists())

    def test_replay_cannot_start_a_new_job_or_replace_evidence(self):
        for flag in ('--online', '--persistent'):
            with self.subTest(flag=flag):
                self.assertIn('오프라인', self.rejected([*self.replay, flag]))
        self.output.write_bytes(b'prior')
        self.assertIn('덮어쓸', self.rejected(self.build))
        self.assertEqual(self.output.read_bytes(), b'prior')

    def test_missing_database_is_not_treated_as_opt_out(self):
        with patch.object(upgrade.parity, 'compare', return_value={'runs': []}):
            self.assertIn('DB별 복귀 기록 누락', self.rejected([*self.replay, '--persistent-run', str(self.root)]))
        self.assertFalse(self.output.exists())

    def test_partial_database_run_remains_incomplete_and_cannot_be_dropped_on_replay(self):
        pair = {'runs': [{'phase': phase, 'boot': boot, 'war_sha256': phase}
                         for phase, boot in upgrade.run.PHASES.items()], 'methods': [], 'dependency_changes': {}}
        partial = {'run': self.root.name, 'war_sha256': {phase: phase for phase in upgrade.run.PHASES},
                   'complete': False}
        with patch.object(upgrade.parity, 'compare', return_value=pair), \
                patch.object(upgrade.persistent, 'verify', return_value=partial), redirect_stdout(io.StringIO()):
            self.assertEqual(upgrade.main([*self.replay, '--persistent-run', str(self.root)]), 1)
            self.assertEqual(json.loads(self.output.read_bytes())['database_restore'], 'INCOMPLETE')
            self.assertIn('불일치', self.rejected(['--run', str(self.root), '--verify', str(self.output)]))

    def test_rejects_different_war_even_when_run_name_matches(self):
        pair = {'runs': [{'phase': 'migrated', 'war_sha256': 'new'}]}
        database = {'run': self.root.name, 'war_sha256': {'migrated': 'prior'}}
        with self.assertRaisesRegex(ValueError, 'WAR 불일치'):
            upgrade.summarize(self.root, pair, database)
