import io
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import candidate, candidate_board, catalog, reactor43, runtime43_tests


class CandidateBoardTests(unittest.TestCase):
    def setUp(self):
        scratch = catalog.ROOT / 'build/phase15/61'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'private-input'
        self.source.mkdir()
        self.output = self.source.parent / 'candidate.html'

    def generate(self, *options):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return candidate_board.main(['--input', str(self.source), '--output', str(self.output), *options])

    def test_missing_inputs_stay_unchecked_even_with_stale_passing_summary(self):
        (self.source / 'summary.md').write_text('통과 · private log', encoding='utf-8')
        self.assertEqual(self.generate('--strict'), 1)
        page = self.output.read_text(encoding='utf-8')
        self.assertIn('지정 실행</dt><dd>미통과', page)
        for title in ('기준 Maven ↔ 검증 SBOM', '관리 모듈 캐시 일치', '권리 세 항목 모두 충족', '센터 대조 / 대상 JAR'):
            self.assertEqual(page.count(f'{title}</dt><dd>미대조'), 2)
        self.assertEqual(page.count('이식 패치와 독립 검토 승인 없음'), 1)
        self.assertIn('후보 보류', page)
        self.assertIn('--original</code> 입력 없음', page)
        self.assertIn('--native-control</code> 입력 없음', page)
        self.assertIn('--starters</code> 입력 없음', page)
        self.assertIn('--portal</code> 입력 없음', page)
        self.assertIn('--persistence</code> 입력 없음', page)
        self.assertIn('<small>5.1.0-Beta-2</small>Beta-2 포털: 영속 DB 전환·복원 미대조', page)
        self.assertNotIn('DB 조건 충족', page)
        self.assertNotIn('기록 증감', page)
        self.assertNotIn('시험 통과</span>', page)
        self.assertNotIn('private log', page)
        self.assertNotIn(str(self.source.parent), page)

    def test_missing_target_does_not_inflate_comparison_or_leak_to_other_line(self):
        data = candidate.assess(self.source)
        older, newer = data.lines
        older['rebuild'] = (dict(jar_projects=4, targets=3, compared=2, identical=1),
                            {'g:mvc:1': candidate.MISSING_TARGET, 'g:other:1': candidate.MISSING_REFERENCE,
                             'g:changed:1': candidate.DIFFERENT_JAR})
        older['holds'].append('실행환경 target 누락: `g:mvc:1`')
        newer['permissions'] = Counter(match=newer['modules'], approved=0)
        data.verification = data.parity = 'private run: ' + str(self.source)
        page = candidate_board.dashboard(data)
        self.assertIn('재빌드 target / 대상 JAR</dt><dd>3/4', page)
        self.assertIn('센터 대조 / 대상 JAR</dt><dd>2/4', page)
        self.assertIn('전체 SHA-256 일치 / 대조</dt><dd>1/2', page)
        self.assertIn('4.3.2 원본 JAR 배포 차단 3건', page)
        self.assertIn('g:mvc:1</code> · target 누락', page)
        self.assertIn('g:other:1</code> · 센터 JAR 미대조', page)
        self.assertIn('g:changed:1</code> · 전체 SHA-256 불일치', page)
        self.assertNotIn('5.1.0-Beta-2 원본 JAR 배포 차단', page)
        self.assertIn(f'관리 모듈 캐시 일치</dt><dd>{newer["modules"]}/{newer["modules"]}', page)
        self.assertIn(f'권리 세 항목 모두 충족</dt><dd>0/{newer["modules"]}', page)
        self.assertIn('<small>4.3.2</small>실행환경 target 누락: <code>g:mvc:1</code>', page)
        self.assertIn('<small>4.3.2 · 5.1.0-Beta-2</small>패치:', page)
        self.assertLess(page.index('실행환경 target 누락'), page.index('공개 권고:'))
        self.assertLess(page.index('공개 권고:'), page.index('패치:'))
        self.assertIn('data-lines="4.3.2" data-kind="evidence" data-scope="single"', page)
        self.assertIn('data-kind="manual" data-scope="shared"', page)
        self.assertNotIn('private run', page)
        self.assertNotIn(str(self.source), page)

    def test_service_build_success_with_skips_is_not_a_pass_or_an_original_result(self):
        data = candidate.assess(self.source)
        mvc = dict(classification='passed', missing={}, passed=2, tests=2)
        excel = dict(classification='partial', reactor='SUCCESS', missing={}, passed=3, tests=4,
                     failures=0, errors=0, skipped=1, exceptions=['private log'])
        service = dict(complete=False, exit_code=0, projects={reactor43.MVC: mvc, runtime43_tests.EXCEL: excel},
                       totals=dict(passed=5, tests=6, failures=0, errors=0, skipped=1, missing_methods=0))
        page = candidate_board.dashboard(data, services=service)
        self.assertIn('후보 보류', page)
        self.assertIn('--original</code> 입력 없음', page)
        self.assertIn('--derived</code> 입력 없음', page)
        self.assertIn('시험 미통과</span>', page)
        self.assertNotIn('시험 통과</span>', page)
        self.assertIn('통과 / 사례</dt><dd>5/6', page)
        self.assertIn('Excel 통과 / 사례</dt><dd>3/4', page)
        self.assertIn('건너뜀</dt><dd>1', page)
        self.assertNotIn('private log', page)

    def test_starter_compile_success_is_not_a_test_and_skips_survive_migration(self):
        data = candidate.assess(self.source)
        runs = []
        for module in ('access', 'security', 'logging', 'crypto'):
            for phase in ('migrated', 'baseline', 'unchanged'):
                compile_only = phase == 'unchanged'
                failed = compile_only and module == 'access'
                skipped = int(phase == 'migrated' and module == 'security')
                counts = dict(tests=0 if compile_only else 2, failures=0, errors=0, skipped=skipped)
                runs.append(dict(module=module, phase=phase, boot='3.5.16' if phase == 'baseline' else '4.1.4',
                                 exit=int(failed), counts=counts, passed=not (failed or skipped),
                                 jar_sha256=None if compile_only else 'a' * 64, log='private log'))
        data.starters = dict(revision='abc', runs=runs)
        page = candidate_board.dashboard(data)
        section = page.split('<section id="starters"', 1)[1].split('</section>', 1)[0]
        baseline, unchanged, migrated = section.split('<article>')[1:]
        self.assertIn('Boot 3.5.16 · 통과/기록 8/8', baseline)
        self.assertIn('3/4 모듈 컴파일 성공', unchanged)
        self.assertIn('시험 미실행 · 동작 미확인', unchanged)
        self.assertIn('access</dt><dd>실패 (종료 1)', unchanged)
        self.assertNotIn('통과', unchanged)
        self.assertNotIn('SHA-256', unchanged)
        self.assertIn('Boot 4.1.4 · 통과/기록 7/8', migrated)
        self.assertIn('security</dt><dd>미통과 · 1/2', migrated)
        self.assertIn('건너뜀 1', migrated)
        self.assertNotIn('private log', page)
        self.assertIn('후보 보류', page)

    def test_portal_keeps_phase_counts_and_war_digests_separate_from_starters(self):
        data = candidate.assess(self.source)
        data.portal = dict(revision='abc', starters=str(self.source), runs=[
            dict(phase='migrated', boot='4.1.4', passed=False, war_sha256='b' * 64,
                 counts=dict(tests=7, failures=1, errors=2, skipped=1), log='private log'),
            dict(phase='baseline', boot='3.5.16', passed=True, war_sha256='a' * 64,
                 counts=dict(tests=5, failures=0, errors=0, skipped=0)),
        ])
        page = candidate_board.dashboard(data)
        section = page.split('<section id="portal"', 1)[1].split('</section>', 1)[0]
        baseline, migrated = section.split('<article>')[1:]
        self.assertIn('기준 · Boot 3.5.16', baseline)
        self.assertIn('시험 통과</span>', baseline)
        self.assertIn('포털 시험 통과 / 기록</dt><dd>5/5', baseline)
        self.assertIn('a' * 64, baseline)
        self.assertIn('이행 후 · Boot 4.1.4', migrated)
        self.assertIn('시험 미통과</span>', migrated)
        self.assertIn('포털 시험 통과 / 기록</dt><dd>3/7', migrated)
        self.assertIn('실패 / 오류</dt><dd>1 / 2', migrated)
        self.assertIn('건너뜀</dt><dd>1', migrated)
        self.assertIn('b' * 64, migrated)
        self.assertIn('--persistence</code> 입력 없음', page)
        self.assertNotIn('전환·복원 통과', page)
        self.assertIn('--starters</code> 입력 없음', page)
        self.assertNotIn(str(self.source), page)
        self.assertNotIn('private log', page)
        self.assertIn('후보 보류', page)

    def test_partial_replay_identifies_missing_engines_without_claiming_all_databases(self):
        proof = dict(complete=False, run=str(self.source), war_sha256=dict(baseline='a' * 64, migrated='b' * 64),
                     engines=[dict(engine='mysql', version='8.0.46<script>', passed=True, restored=True,
                                   stages=['before', 'switch', 'restore'], log='private log')])
        section = candidate_board.persistence_comparison(proof)
        self.assertIn('전환·복원 통과 1/3종', section)
        self.assertIn('DB 조건 미충족', section)
        postgres, mysql, mariadb = section.split('<article>')[1:]
        for card, label in ((postgres, 'PostgreSQL'), (mariadb, 'MariaDB')):
            self.assertIn(label, card)
            self.assertIn('미대조', card)
            self.assertNotIn('전환·복원 통과', card)
        self.assertIn('MySQL', mysql)
        self.assertIn('8.0.46&lt;script&gt;', mysql)
        self.assertIn('전환·복원 통과', mysql)
        self.assertNotIn('<script>', section)
        self.assertNotIn(str(self.source), section)
        self.assertNotIn('private log', section)

    def test_full_replay_shows_return_to_baseline_and_keeps_release_on_hold(self):
        data = candidate.assess(self.source)
        data.persistence = dict(complete=True, war_sha256=dict(baseline='a' * 64, migrated='b' * 64),
                                engines=[dict(engine=name, version=version, passed=True, restored=True,
                                              stages=['before', 'switch', 'restore'])
                                         for name, version in (('mariadb', '11.4.14'), ('postgres', '17.6'),
                                                               ('mysql', '8.0.46'))])
        page = candidate_board.dashboard(data)
        section = page.split('<section id="persistence"', 1)[1].split('</section>', 1)[0]
        self.assertIn('DB 조건 충족', section)
        self.assertIn('전환·복원 통과 3/3종', section)
        self.assertIn('--freeze-run</code> 입력 없음', page)
        self.assertNotIn('복귀 확인 12/12', page)
        self.assertIn('기준 · Boot 3.5.16<code>' + 'a' * 64, section)
        self.assertIn('이행 후 · Boot 4.1.4<code>' + 'b' * 64, section)
        cards = section.split('<article>')[1:]
        for card, label, version in zip(cards, ('PostgreSQL', 'MySQL', 'MariaDB'), ('17.6', '8.0.46', '11.4.14'),
                                        strict=True):
            self.assertIn(label, card)
            self.assertIn('서버 버전 ' + version, card)
            self.assertIn('신청·첨부 후 백업</dt><dd>Boot 3.5.16', card)
            self.assertIn('전환 후 승인·집계</dt><dd>Boot 4.1.4', card)
            self.assertIn('복원 후 재승인·신청</dt><dd>Boot 3.5.16', card)
        self.assertIn('후보 보류', page)

    def test_freeze_does_not_fill_missing_cuts_from_another_jdk_or_engine(self):
        proof = dict(complete=False, run=str(self.source), trials=[
            dict(jdk=25, engine='mysql', cut='switch', recovery_ns=3_750_000_000,
                 window_ns=7_000_000_000, lost=0, duplicates=0),
            dict(jdk=21, engine='postgres', cut='backup', recovery_ns=999_999_999,
                 window_ns=9_000_000_000, lost=0, duplicates=0),
        ])
        section = candidate_board.freeze_comparison(proof)
        self.assertIn('복귀 확인 2/12조합 · 일부만 대조 · 미대조 10개', section)
        self.assertIn('복구 시간 0.999999999초 ~ 3.75초', section)
        self.assertIn('쓰기 중지 시간 7초 ~ 9초', section)
        first, second = section.split('<article>')[1:]
        self.assertIn('JDK 21', first)
        self.assertIn('백업 직후</dt><dd>복귀 확인 · 0.999999999초', first.split('MySQL')[0])
        self.assertNotIn('복귀 확인', first.split('MySQL')[1])
        self.assertIn('JDK 25', second)
        self.assertNotIn('복귀 확인', second.split('MySQL')[0])
        self.assertIn('조회 전용 전환 후</dt><dd>복귀 확인 · 3.75초', second.split('MariaDB')[0])
        self.assertEqual(section.count('미대조</span>'), 10)
        self.assertNotIn(str(self.source), section)

    def test_all_freeze_combinations_leave_legacy_restore_and_release_unconfirmed(self):
        data = candidate.assess(self.source)
        data.freeze = dict(complete=True, trials=[
            dict(jdk=jdk, engine=engine, cut=cut, recovery_ns=2_000_000_000,
                 window_ns=3_000_000_000, lost=0, duplicates=0)
            for jdk in (21, 25) for engine in ('postgres', 'mysql', 'mariadb') for cut in ('backup', 'switch')
        ])
        page = candidate_board.dashboard(data)
        self.assertIn('복귀 확인 12/12조합 · 전체 대조', page)
        self.assertIn('손실 0건 · 중복 0건', page)
        self.assertIn('--persistence</code> 입력 없음', page)
        self.assertNotIn('DB 조건 충족', page)
        self.assertIn('후보 보류 · HOLD', page)

    def test_portal_without_cases_is_not_a_pass_even_if_no_failures(self):
        run = dict(boot='4.1.4', passed=True, war_sha256='a' * 64,
                   counts=dict(tests=0, failures=0, errors=0, skipped=0))
        card = candidate_board.portal_panel('이행 후', run)
        self.assertIn('기록 없음', card)
        self.assertIn('시험 미통과</span>', card)

    def test_starter_metadata_cannot_inject_markup(self):
        text = '</code><script>run()</script>'
        runs = [dict(module=text, phase=phase, boot=text, exit=0, passed=True, jar_sha256=text,
                     counts=dict(tests=1, failures=0, errors=0, skipped=0))
                for phase in ('baseline', 'unchanged', 'migrated')]
        panel = candidate_board.starter_comparison(dict(revision=text, runs=runs))
        self.assertNotIn('<script>', panel)
        self.assertIn('&lt;script&gt;run()&lt;/script&gt;', panel)

    def test_native_success_with_skips_and_newly_recorded_tests_does_not_clear_holds(self):
        data = candidate.assess(self.source)
        name = 'mvc<private>'
        old = dict(reactor='SKIPPED', tests=0, passed=0, failures=0, errors=0, skipped=0)
        new = dict(reactor='SUCCESS', tests=3, passed=2, failures=0, errors=0, skipped=1)
        failed = dict(reactor='FAILURE', tests=2, passed=0, failures=1, errors=1, skipped=0)
        passed = dict(reactor='SUCCESS', tests=2, passed=2, failures=0, errors=0, skipped=0)
        pair = dict(os='linux', line='line51', delta={'totals': {'tests': 3}},
                    changes={name: dict(original='SKIPPED', control='SUCCESS'),
                             'io': dict(original='FAILURE', control='SUCCESS')},
                    original=dict(status='maven-failure', exit_code=1, reactor=dict(SUCCESS=0, FAILURE=1, SKIPPED=1),
                                  totals=failed, projects={name: old, 'io': failed}),
                    control=dict(status='success', exit_code=0, reactor=dict(SUCCESS=2, FAILURE=0, SKIPPED=0),
                                 totals=dict(tests=5, passed=4, skipped=1, failures=0, errors=0),
                                 projects={name: new, 'io': passed}, diagnostics=['private log']))
        runs = dict(original=dict(id='101', attempt='1'), control=dict(id='102', attempt='2'))
        page = candidate_board.dashboard(data, native=dict(runs=runs, pairs=[pair], decision='HOLD'))
        self.assertIn('후보 보류', page)
        self.assertIn('원본 #101 (시도 1) → 대조군 #102 (시도 2)', page)
        self.assertIn('Linux · 5.1.0-Beta-2', page)
        self.assertIn('실패 (1)</td><td>성공 (0)', page)
        self.assertIn('실패/생략</th><td>1/1</td><td>0/0', page)
        self.assertIn('시험 통과/기록</th><td>0/2</td><td>4/5', page)
        self.assertIn('실패/오류</th><td>1/1</td><td>0/0', page)
        self.assertIn('건너뜀</th><td>0</td><td>1', page)
        self.assertIn('기록 증감 +3건', page)
        self.assertIn('프로젝트 상세 · 상태 변경 2개', page)
        self.assertIn('mvc&lt;private&gt;', page)
        self.assertIn('생략 → 성공</strong> · 통과/기록: 기록 없음 → 2/3', page)
        self.assertNotIn('private log', page)
        self.assertNotIn('시험 통과</span>', page)

    def test_unpaired_or_invalid_native_inputs_preserve_previous_report(self):
        self.output.write_bytes(b'previous')
        original = ('--native-original', str(self.source))
        control = ('--native-control', str(self.source.parent / 'control'))
        for args in (original, control, original + control, original + ('--native-control', str(self.source.parent))):
            with self.subTest(args=args), self.assertRaises(SystemExit) as error:
                self.generate(*args)
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(self.output.read_bytes(), b'previous')

    def test_summary_without_trial_tree_and_log_cannot_replace_previous_report(self):
        self.output.write_bytes(b'previous')
        (self.source / 'results.json').write_text('{"complete":true}', encoding='utf-8')
        for option in ('--original', '--derived', '--services', '--starters', '--portal', '--persistence', '--freeze-run'):
            with self.subTest(option=option), self.assertRaises(SystemExit) as error:
                self.generate(option, str(self.source))
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(self.output.read_bytes(), b'previous')

    def test_no_compared_files_does_not_claim_hash_evidence(self):
        older = candidate.assess(self.source).lines[0]
        older['rebuild'] = (dict(jar_projects=1, targets=1, compared=0, identical=0),
                            {'g:other:1': candidate.MISSING_REFERENCE})
        panel = candidate_board.panel(older)
        self.assertIn('센터 대조 / 대상 JAR</dt><dd>0/1', panel)
        self.assertIn('전체 SHA-256 일치 / 대조</dt><dd>미대조', panel)

    def test_hold_text_is_not_executable_markup(self):
        item = candidate_board.item('누락: `</code><script>run()</script>`', ['4.3.2'])
        self.assertNotIn('<script>', item)
        self.assertIn('&lt;/code&gt;&lt;script&gt;run()&lt;/script&gt;', item)

    def test_invalid_input_cannot_replace_report_or_write_to_inputs(self):
        self.output.write_bytes(b'previous')
        malformed = self.source / 'invalid.json'
        malformed.write_text('{}', encoding='utf-8')
        with self.assertRaises(SystemExit) as error:
            self.generate('--rebuild', str(malformed))
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')
        with self.assertRaises(SystemExit) as error:
            self.generate('--transition', str(self.output.parent))
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.output.read_bytes(), b'previous')
        self.output = self.source.parent / 'public/repository/inside.html'
        with self.assertRaises(SystemExit) as error:
            self.generate('--transition', str(self.source.parent / 'recompile'))
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.output.exists())
        self.output = self.source / 'inside.html'
        with self.assertRaises(SystemExit) as error:
            self.generate()
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.output.exists())
