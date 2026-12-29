import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import actions_usage as usage


def job(number, **changes):
    return dict(id=number, run_id=10, run_attempt=1, head_sha='a' * 40,
                run_url='https://api.github.com/repos/leejongyoung/egovframe-backport/actions/runs/10',
                status='completed', conclusion='failure', runner_id=12, runner_group_id=0,
                runner_group_name='GitHub Actions', labels=['ubuntu-24.04'], step_count=4,
                started_at='2026-12-29T08:00:00Z', completed_at='2026-12-29T08:01:01Z') | changes


def page(*rows):
    return {'total_count': len(rows), 'jobs': list(rows)}


class ActionsUsageTests(unittest.TestCase):
    def test_failure_with_timestamps_but_no_runner_or_steps_is_not_execution(self):
        blocked = job(1, runner_id=0, runner_group_name='', step_count=0)
        skipped = dict(blocked, id=2, conclusion='skipped', started_at=None)
        text, complete = usage.report({'10:1': page(blocked, skipped)})
        self.assertTrue(complete)
        self.assertIn('미시작 | 61 |', text)
        self.assertIn('미시작 1 · 건너뜀 1 · 미확인 0', text)
        self.assertIn('| 합계 | — | 0 | 0 | 0 |', text)

    def test_reversed_timestamps_are_ignored_only_for_unassigned_skipped_jobs(self):
        skipped = job(2, conclusion='skipped', runner_id=None, runner_group_id=None,
                      runner_group_name=None, step_count=0, completed_at='2026-12-29T07:59:59Z')
        text, complete = usage.report({'10:1': page(job(1), skipped)})
        self.assertTrue(complete)
        self.assertIn('건너뜀 | — |', text)
        self.assertIn('| 1 | 0 | 1 | 0 | 61 | 61 | 2 |', text)
        for change in (dict(runner_id=12), dict(runner_group_id=7), dict(step_count=1),
                       dict(conclusion='failure', runner_id=0), dict(status='queued')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                usage.report({'10:1': page(skipped | change)})

    def test_parallel_failed_and_cancelled_jobs_count_individually_across_time_zones(self):
        first = job(1)
        second = job(2, conclusion='cancelled', labels=['macos-15-intel'],
                     started_at='2026-12-29T17:00:02+09:00', completed_at='2026-12-29T08:00:03Z')
        text, complete = usage.report({'10:1': page(second, first)})
        self.assertTrue(complete)
        self.assertIn('| 2 | 0 | 0 | 0 | 61 | 62 | 3 |', text)
        self.assertIn('| GitHub Actions | macos-15-intel | 1 | 1 | 1 |', text)
        self.assertEqual(usage.report({'10:1': page(first, second)})[0], text)

    def test_unknown_does_not_become_free_time_or_hide_valid_measurements(self):
        for change in (dict(runner_id=None), dict(step_count=0), dict(completed_at=None),
                       dict(status='in_progress', conclusion=None), dict(runner_id=0, step_count=3)):
            with self.subTest(change=change):
                text, complete = usage.report({'10:1': page(job(1), job(2, **change))})
                self.assertFalse(complete)
                self.assertIn('미확인 1', text)
                self.assertIn('| 합계 | — | 1 | 61 | 2 |', text)

    def test_second_attempt_stays_separate_and_custom_runner_is_not_hosted(self):
        rerun = job(2, run_attempt=2, labels=['self-hosted', 'ubuntu-24.04'], runner_group_id=7,
                    runner_group_name='other', completed_at='2026-12-29T08:01:00Z')
        text, _ = usage.report({'10:2': page(rerun), '10:1': page(job(1))})
        self.assertIn('/runs/10/attempts/2)', text)
        self.assertIn('| 그룹 7 | self-hosted | 1 | 60 | 1 |', text)
        self.assertIn('| 합계 | — | 2 | 121 | 3 |', text)

    def test_incomplete_duplicate_cross_attempt_or_invalid_jobs_are_not_summed(self):
        bad_pages = [page(), dict(page(job(1)), total_count=2), page(job(1), job(1))]
        for change in (dict(run_id=9), dict(run_url='https://example.com/10'), dict(run_attempt=2),
                       dict(head_sha='b' * 40), dict(runner_id=False), dict(step_count=-1),
                       dict(completed_at='2026-12-29T07:00:00Z'), dict(started_at='2026-12-29T08:00:00')):
            bad_pages.append(page(job(1), job(2, **change)))
        for bad in bad_pages:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                usage.report({'10:1': bad})

    def test_cli_never_reprints_private_job_data_or_accepts_duplicate_keys(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'usage.json'
            for data, expected in [(json.dumps({'10:1': page(job(1, name='private', completed_at=None))}), 1),
                                   ('{"10:1": "private", "10:1": {}}', 2),
                                   (json.dumps({'10:1': page(job(1, labels=['private']))}), 2)]:
                path.write_text(data, encoding='utf-8')
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(usage.main(['--input', str(path)]), expected)
                self.assertNotIn('private', out.getvalue() + err.getvalue())
