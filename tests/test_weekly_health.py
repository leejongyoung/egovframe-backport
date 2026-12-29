import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import weekly_health as health


def scheduled(number, created, *names):
    run = dict(id=number, run_attempt=1, event='schedule', head_branch='main', created_at=created,
               status='completed', conclusion='success')
    jobs = [dict(name=name, run_id=number, run_attempt=1, status='completed', conclusion='success')
            for name in names]
    return {'total_count': 1, 'workflow_runs': [run]}, {'total_count': len(jobs), 'jobs': jobs}


class WeeklyHealthTests(unittest.TestCase):
    def setUp(self):
        runs, jobs = {}, {}
        runs['upstream.yml'], jobs['1'] = scheduled(1, '2027-01-03T22:17:00Z', 'observe')
        runs['advisories.yml'], jobs['2'] = scheduled(2, '2027-01-03T23:30:00Z', 'disclosures')
        runs['verification.yml'], jobs['3'] = scheduled(
            3, '2027-01-04T00:20:00Z', 'line43 / JDK 8 / maven', 'line43 / JDK 17 / gradle',
            'line43 / JDK 21 / gradle', 'line43 / JDK 25 / gradle', 'line51 / JDK 17 / maven',
            'line51 / JDK 21 / gradle', 'line51 / JDK 25 / gradle', 'matrix-report')
        runs['web-sample.yml'], jobs['4'] = scheduled(4, '2027-01-04T10:01:00+09:00', 'board')
        self.fixture = {'now': '2027-01-04T04:17:00Z', 'runs': runs, 'jobs': jobs,
                        'state': dict.fromkeys(runs, 'active')}
        self.upstream = runs['upstream.yml']
        self.web = runs['web-sample.yml']['workflow_runs'][0]
        self.java = jobs['3']

    def check(self, weeks=1, *, ok=False):
        text, passed = health.report(health.timestamp(self.fixture['now']), weeks, fixture=self.fixture)
        self.assertEqual(passed, ok, text)
        return text

    def test_monday_kst_includes_sunday_utc_and_delayed_web_run(self):
        text = self.check(ok=True)
        self.assertIn('2027-01-04 07:17', text)
        self.assertIn('01-04 10:01', text)
        self.assertIn('작업 8개 완료', text)

    def test_disabled_after_success_fails_without_changing_previous_results(self):
        self.fixture['state']['upstream.yml'] = 'disabled_manually'
        text = self.check()
        self.assertIn('활성 워크플로: 3/4', text)
        self.assertIn('upstream.yml) 비활성(disabled_manually)', text)
        self.assertIn('확인 필요: 0/4', text)
        self.assertNotIn('예약 누락', text)

    def test_missing_or_unknown_state_does_not_pass_or_expose_api_text(self):
        del self.fixture['state']['upstream.yml']
        self.fixture['state']['verification.yml'] = 'untrusted\n::notice::'
        text = self.check()
        self.assertEqual(text.count('상태 미확인'), 2)
        self.assertNotIn('untrusted', text)
        self.assertIn('작업 8개 완료', text)

    def test_unreadable_registration_does_not_turn_an_empty_page_into_a_missed_run(self):
        self.fixture['created_at'] = {'upstream.yml': 'not-a-date'}
        self.upstream.update(total_count=0, workflow_runs=[])
        text = self.check()
        self.assertIn('등록 시각 미확인', text)
        self.assertNotIn('예약 누락', text)
        self.assertIn('/runs/4)', text)

    def test_dispatch_push_other_branches_and_previous_week_cannot_cover_missing_schedule(self):
        run = self.upstream['workflow_runs'][0]
        self.upstream.update(total_count=5, workflow_runs=[
            dict(run, event='workflow_dispatch'), dict(run, event='push'), dict(run, head_branch='topic'),
            dict(run, created_at='2026-12-27T22:18:00Z'), dict(run, created_at='2027-01-04T04:18:00Z')])
        text = self.check()
        self.assertIn('예약 누락', text)
        self.assertNotIn('/runs/1)', text)

    def test_before_next_schedule_prior_week_is_still_current(self):
        self.fixture['now'] = '2027-01-11T07:16:59+09:00'
        self.check(ok=True)
        self.fixture['now'] = '2027-01-11T07:17:00+09:00'
        text = self.check()
        self.assertIn('생성 대기: 10:17', text)
        self.assertNotIn('예약 누락', text)
        self.fixture['now'] = '2027-01-11T10:17:00+09:00'
        self.assertIn('예약 누락', self.check())

    def test_multiple_weeks_expose_older_gap_across_new_year(self):
        text = self.check(weeks=2)
        self.assertIn('2026-12-28 09:47', text)
        self.assertEqual(text.count('예약 누락'), 4)
        self.assertIn('확인 필요: 4/8', text)

    def test_weeks_before_registration_do_not_trigger_false_missing_alerts(self):
        self.fixture['created_at'] = {w: '2026-12-29T01:00:00Z' for w in self.fixture['runs']}
        text = self.check(weeks=2, ok=True)
        self.assertIn('확인 필요: 0/4', text)
        self.assertIn('등록 전 4건', text)
        self.assertNotIn('예약 누락', text)
        self.fixture['now'] = '2026-12-29T04:00:00Z'
        self.assertIn('예약 실행 확인 대상 없음', self.check())

    def test_slot_at_registration_time_is_not_excused(self):
        self.fixture['created_at'] = {'upstream.yml': '2027-01-03T22:17:00Z'}
        self.upstream.update(total_count=0, workflow_runs=[])
        self.assertIn('예약 누락', self.check())

    def test_latest_failure_wins_even_if_older_success_appears_first(self):
        run = self.upstream['workflow_runs'][0]
        self.upstream['workflow_runs'].append(dict(run, id=5, created_at='2027-01-03T22:20:00Z',
                                                   conclusion='timed_out'))
        self.upstream['total_count'] = 2
        text = self.check()
        self.assertIn('실행 실패(timed_out)', text)
        self.assertIn('/runs/5)', text)
        self.assertNotIn('/runs/1)', text)
        self.assertIn('작업 목록 미확인', text)

    def test_in_progress_run_and_cancelled_or_skipped_jobs_are_not_green(self):
        self.web.update(status='in_progress', conclusion=None)
        self.java['jobs'][0].update(status='queued', conclusion=None)
        self.java['jobs'][1]['conclusion'] = 'cancelled'
        self.java['jobs'][-1]['conclusion'] = 'skipped'
        text = self.check()
        self.assertIn('실행 미완료', text)
        self.assertIn('`line43 / JDK 8 / maven` 미완료(queued): 러너 배정·승인 대기 확인', text)
        self.assertIn('실패(cancelled)', text)
        self.assertIn('`matrix-report` 실패(skipped)', text)

    def test_only_one_skipped_pr_selector_is_allowed_alongside_the_scheduled_matrix(self):
        selector = dict(self.java['jobs'][0], name='select-java', conclusion='skipped')
        self.java['jobs'].append(selector)
        self.java['total_count'] += 1
        self.assertIn('작업 8개 완료', self.check(ok=True))
        selector['conclusion'] = 'success'
        self.assertIn('예상 외', self.check())
        selector['conclusion'] = 'skipped'
        self.java['jobs'][-2] = selector.copy()
        text = self.check()
        self.assertIn('중복 작업', text)
        self.assertIn('`matrix-report` 누락', text)

    def test_replaced_matrix_job_and_raw_api_text_are_not_trusted(self):
        self.java['jobs'][0]['name'] = '| <b>untrusted</b>\n::notice::'
        self.java['jobs'][1]['conclusion'] = 'untrusted'
        self.web['html_url'] = 'https://untrusted.example/'
        text = self.check()
        self.assertIn('`line43 / JDK 8 / maven` 누락', text)
        self.assertNotIn('untrusted', text)

    def test_successful_rerun_cannot_substitute_for_scheduled_attempt(self):
        self.web['run_attempt'] = 2
        text = self.check()
        self.assertIn('[최초 시도 확인]', text)
        self.assertIn('/runs/4/attempts/1)', text)
        self.assertIn('작업 목록 미확인', text)
        self.fixture['jobs']['4']['jobs'][0]['run_attempt'] = 2
        self.assertIn('재실행', self.check())

    def test_job_must_identify_the_exact_run_and_attempt(self):
        job = self.fixture['jobs']['1']['jobs'][0]
        del job['run_attempt']
        self.assertIn('작업 목록 미확인', self.check())
        job['run_attempt'] = True
        self.assertIn('작업 목록 미확인', self.check())
        job.update(run_attempt=1, run_id=True)
        self.assertIn('작업 목록 미확인', self.check())

    def test_incomplete_pages_are_unknown_not_missing_or_successful(self):
        self.upstream['total_count'] = 2
        self.java['total_count'] += 1
        text = self.check()
        self.assertIn('실행 목록 미확인', text)
        self.assertIn('작업 목록 미확인', text)
        self.assertNotIn('예약 누락', text)
        self.assertIn('/runs/4)', text)

    def test_cli_offline_failure_keeps_summary_and_rejects_ambiguous_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'weekly.json'
            self.fixture['jobs']['4'] = {'total_count': 0, 'jobs': []}
            path.write_text(json.dumps(self.fixture), encoding='utf-8')
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(health.main(['--input', str(path)]), 1)
            self.assertIn('`board` 누락', output.getvalue())
            self.fixture['now'] = '2027-01-04T04:17:00'
            path.write_text(json.dumps(self.fixture), encoding='utf-8')
            with redirect_stderr(io.StringIO()):
                self.assertEqual(health.main(['--input', str(path)]), 2)
