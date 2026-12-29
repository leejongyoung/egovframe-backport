import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import actions_summary as summary

SHA = 'a' * 40
REPO = {'full_name': 'leejongyoung/egovframe-backport'}
PUSH = ('catalog.yml', 'push')
MANUAL = ('catalog.yml', 'workflow_dispatch')


def run(number, workflow='catalog.yml', event='push', **changes):
    row = dict(id=number, run_attempt=1, event=event, path=f'.github/workflows/{workflow}',
               repository=REPO, head_repository=REPO, head_branch='main', head_sha=SHA,
               created_at='2026-12-29T03:47:59Z', status='completed', conclusion='success')
    row.update(changes)
    return row


def jobs(row, *names):
    rows = [dict(id=row['id'] * 100 + index, run_id=row['id'], run_attempt=row['run_attempt'],
                 name=name, head_sha=row['head_sha'], head_branch=row['head_branch'],
                 status='completed', conclusion='success') for index, name in enumerate(names)]
    return {'total_count': len(rows), 'jobs': rows}


class ActionsSummaryTests(unittest.TestCase):
    def setUp(self):
        self.push = run(1)
        self.jobs = {'1': jobs(self.push, 'validate')}
        self.runs = [self.push]

    def fixture(self):
        return {'runs': {'total_count': len(self.runs), 'workflow_runs': self.runs}, 'jobs': self.jobs}

    def check(self, *expected, ok=False):
        text, actual = summary.report(SHA, 'main', expected or [PUSH], fixture=self.fixture())
        self.assertEqual(actual, ok, text)
        return text

    def test_manual_success_does_not_cover_push_or_share_its_result(self):
        manual = run(2, *MANUAL)
        self.runs = [manual]
        self.jobs['2'] = jobs(manual, 'validate')
        self.assertIn('실행 누락', self.check(PUSH, MANUAL))
        self.runs.append(self.push)
        self.push['conclusion'] = 'failure'
        text = self.check(PUSH, MANUAL)
        self.assertIn('실패(failure)', text)
        self.assertIn('/runs/2/attempts/1', text)
        self.assertIn('모두 성공: 1/2', text)

    def test_wrong_origin_event_commit_branch_and_workflow_are_excluded(self):
        self.runs = [run(2, head_sha='b' * 40), run(3, head_branch='topic'), run(4, event='pull_request'),
                     run(5, path='catalog.yml'), run(6, head_repository={'full_name': 'fork/project'}),
                     run(7, repository={'full_name': 'different/project'})]
        self.assertIn('실행 누락', self.check())

    def test_latest_creation_then_id_and_attempt_not_last_update_or_last_green(self):
        self.runs = [run(3, run_attempt=2, status='in_progress', conclusion=None), run(3),
                     run(12, run_attempt=8, created_at='2026-12-28T09:00:00+09:00',
                         updated_at='2026-12-30T00:00:00Z'), self.push]
        self.jobs['3'] = jobs(self.runs[0], 'validate')
        text = self.check()
        self.assertIn('/runs/3/attempts/2', text)
        self.assertIn('미완료', text)
        self.assertNotIn('/runs/12/', text)
        self.runs[0].update(status='completed', conclusion='success')
        self.assertIn('/runs/3/job/300', self.check(ok=True))

    def test_partial_rerun_must_not_borrow_jobs_from_another_attempt(self):
        self.push['run_attempt'] = 2
        self.assertIn('작업 목록 미확인', self.check())
        job = self.jobs['1']['jobs'][0]
        for change in ({'run_id': 9}, {'head_branch': 'other'}, {'head_sha': 'f' * 40}, {'run_attempt': None}):
            with self.subTest(change=change):
                self.jobs['1']['jobs'][0] = dict(job, run_attempt=2) | change
                self.assertIn('작업 목록 미확인', self.check())

    def test_missing_java_matrix_entry_and_skipped_report_block_green_run(self):
        java = ('verification.yml', 'push')
        self.runs.append(run(2, *java))
        self.jobs['2'] = jobs(self.runs[1], 'line43 / JDK 8 / maven', 'matrix-report')
        self.jobs['2']['jobs'][1]['conclusion'] = 'skipped'
        text = self.check(PUSH, java)
        self.assertIn('`line51 / JDK 17 / maven` 누락', text)
        self.assertIn('실패(skipped)', text)
        self.assertIn('모두 성공: 1/2', text)

    def test_selector_is_not_a_java_result_and_must_match_the_event(self):
        required = summary.required_jobs()['verification.yml']
        for event in ('pull_request', 'push', 'workflow_dispatch', 'schedule'):
            with self.subTest(event=event):
                java = ('verification.yml', event)
                self.runs = [run(2, *java)]
                self.jobs['2'] = jobs(self.runs[0], 'select-java', *required)
                selector = self.jobs['2']['jobs'][0]
                selector['conclusion'] = 'success' if event == 'pull_request' else 'skipped'
                self.assertIn('8/8', self.check(java, ok=True))
                selector['conclusion'] = 'skipped' if event == 'pull_request' else 'success'
                self.assertIn('예상 외', self.check(java))
        java = ('verification.yml', 'pull_request')
        self.runs = [run(2, *java)]
        self.jobs['2'] = jobs(self.runs[0], 'select-java', 'spring', 'matrix-report')
        for job in self.jobs['2']['jobs'][1:]:
            job['conclusion'] = 'skipped'
        self.assertIn('0/8', self.check(java))

    def test_platform_matrix_is_order_independent_but_requires_unique_jobs(self):
        platform = ('platform.yml', 'workflow_dispatch')
        self.runs = [run(5, *platform)]
        self.jobs['5'] = jobs(self.runs[0], 'linux / line43 / Temurin 8', 'linux / line51 / Temurin 17',
                              'windows / line43 / Temurin 8', 'windows / line51 / Temurin 17', 'report',
                              'macos / line43 / Temurin 8', 'macos / line51 / Temurin 17')
        full = self.jobs['5']
        self.jobs['5'] = jobs(self.runs[0], *(job['name'] for job in full['jobs'][:-2]))
        self.assertIn('macos / line43 / Temurin 8` 누락', self.check(platform))
        self.jobs['5'] = full
        rows = self.jobs['5']['jobs']
        text = self.check(platform, ok=True)
        rows.reverse()
        self.assertEqual(text, self.check(platform, ok=True))
        rows[1]['id'] = rows[0]['id']
        self.assertIn('중복 작업', self.check(platform))

    def test_confirmed_reproduction_of_failure_cannot_replace_an_original_build(self):
        original = ('runtime.yml', 'workflow_dispatch')
        repeat = ('reproducibility.yml', 'workflow_dispatch')
        self.runs = [run(7, *original, conclusion='failure'), run(8, *repeat)]
        self.jobs['7'] = jobs(self.runs[0], 'v4.3.2-Final / Temurin 8', 'v5.1.0-Beta-2 / Temurin 17')
        self.jobs['7']['jobs'][0]['conclusion'] = 'failure'
        self.jobs['8'] = jobs(self.runs[1], 'Repeat / 5.1.0-Beta-2 original',
                              'Repeat / 4.3.2 MVC failure control', 'Repeat / 4.3.2 rebuilt validation')
        text = self.check(original, repeat)
        self.assertIn('모두 성공: 1/2', text)
        self.assertIn('실패(failure)', text)

    def test_native_attempt_cannot_use_a_passing_consumer_matrix_or_hide_a_red_reactor(self):
        key = ('native.yml', 'push')
        self.runs = [run(6, *key)]
        names = [f'Original / {system} / {line}' for system in ('linux', 'macos', 'windows')
                 for line in ('line43', 'line51')]
        self.jobs['6'] = jobs(self.runs[0], *names)
        self.assertIn('6/6', self.check(key, ok=True))
        self.jobs['6']['jobs'][2]['conclusion'] = 'failure'
        self.jobs['6']['jobs'][4]['name'] = 'windows / line43 / Temurin 8'
        text = self.check(key)
        self.assertIn('`Original / windows / line43` 누락', text)
        self.assertIn('4/6', text)

    def test_control_branch_requires_control_jobs_even_with_matching_source_revision(self):
        key = ('native.yml', 'push')
        self.runs = [run(6, *key, head_branch=summary.CONTROL_BRANCH)]
        names = [f'Control / {system} / {line}' for system in ('linux', 'macos', 'windows')
                 for line in ('line43', 'line51')]
        self.jobs['6'] = jobs(self.runs[0], *names)
        self.assertTrue(summary.report(SHA, summary.CONTROL_BRANCH, [key], fixture=self.fixture())[1])
        self.jobs['6']['jobs'][0]['name'] = 'Original / linux / line43'
        text, passed = summary.report(SHA, summary.CONTROL_BRANCH, [key], fixture=self.fixture())
        self.assertFalse(passed)
        self.assertIn('`Control / linux / line43` 누락', text)

    def test_partial_service_matrix_is_not_full_verification(self):
        services = ('services.yml', 'workflow_dispatch')
        self.runs = [run(9, *services)]
        self.jobs['9'] = jobs(self.runs[0], 'service (mongodb)', 'service (cassandra)',
                              'service (redis)', 'service (r2dbc)')
        self.assertIn('`service (boot)` 누락', self.check(services))

    def test_extra_duplicate_and_untrusted_job_data_cannot_pass_or_inject_markdown(self):
        self.jobs['1'] = jobs(self.push, 'validate', 'validate', '| untrusted\n::notice::')
        self.jobs['1']['jobs'][0].update(html_url='https://untrusted.example', conclusion='untrusted')
        text = self.check()
        self.assertNotIn('untrusted', text)
        self.assertIn('결론 미확인', text)
        self.assertIn('/runs/1/job/100', text)
        self.assertIn('중복 작업', text)

    def test_unavailable_or_partial_job_list_preserves_other_evidence(self):
        self.runs.append(run(2, *MANUAL))
        self.jobs['2'] = jobs(self.runs[1], 'validate')
        self.jobs['1']['total_count'] += 1
        text = self.check(PUSH, MANUAL)
        self.assertIn('작업 목록 미확인', text)
        self.assertIn('/runs/2/job/200', text)
        del self.jobs['1']
        self.assertEqual(text, self.check(PUSH, MANUAL))

    def test_offline_cli_distinguishes_failure_and_incomplete_or_invalid_input(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'actions.json'
            args = ['--input', str(source), '--commit', SHA, '--branch', 'main', '--expect', 'catalog.yml:push']
            fixture = self.fixture()
            self.jobs['1']['jobs'][0]['conclusion'] = 'cancelled'
            source.write_text(json.dumps(fixture), encoding='utf-8')
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(summary.main(args), 1)
            self.assertIn('실패(cancelled)', output.getvalue())
            fixture['runs']['total_count'] += 1
            for data in (json.dumps(fixture), 'null', '{"runs": {}, "runs": {}}'):
                source.write_text(data, encoding='utf-8')
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(summary.main(args), 2)
