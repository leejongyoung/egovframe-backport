from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verification.runtime.services.automation import OUTPUT, class_hashes, lifecycle
from tools import reactor43
from verification.runtime.services.repeat import WINDOWS, case_inventory, changes, compare_runs, logged_suites


class ServicesAutomationTest(unittest.TestCase):
    def setUp(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(TemporaryDirectory(dir=OUTPUT)))

    def snapshots(self, *, mode=None, binding='none', omit=None, replacement=False):
        prefix = 'egov43-' + 'a' * 24
        rows = [f'{prefix}-holder {"0" * 64} true none false none']
        for index, name in enumerate(('mysql', 'mongodb', 'redis', 'cassandra'), 1):
            if name != omit:
                network = mode or 'container:' + '0' * 64
                rows.append(f'{prefix}-{name} {str(index) * 64} true {network} false {binding}')
        before = '\n'.join(rows) + '\n'
        after = before.replace('2' * 64, 'e' * 64) if replacement else before
        (self.root / 'network.before').write_text(before)
        (self.root / 'network.after').write_text(after)
        (self.root / 'cleaned').write_text(prefix + '\n')
        removed = [' '.join(row.split()[:2]) for row in reversed(rows)]
        (self.root / 'cleanup.removed').write_text('\n'.join(removed) + '\n')

    def test_archived_run_does_not_supply_fresh_cleanup_evidence(self):
        with TemporaryDirectory() as tmp:
            legacy = Path(tmp)
            self.assertIsNone(lifecycle(legacy))
            with self.assertRaises(FileNotFoundError):
                lifecycle(legacy, required=True)
        with self.assertRaises(FileNotFoundError):
            lifecycle(self.root)
        self.snapshots()
        check = lifecycle(self.root)
        self.assertEqual('2' * 64, check['containers']['mongodb'])
        self.assertEqual(['cassandra', 'redis', 'mongodb', 'mysql', 'holder'], check['removal_order'])
        (self.root / 'cleaned').write_text('egov43-' + 'b' * 24 + '\n')
        with self.assertRaises(ValueError):
            lifecycle(self.root)

    def test_cleanup_must_match_exact_ids_once_in_reverse_order(self):
        self.snapshots()
        receipt = self.root / 'cleanup.removed'
        rows = receipt.read_text().splitlines(keepends=True)
        for changed in (rows[1:], rows[::-1], rows + rows[:1], [rows[0].replace('4' * 64, 'f' * 64), *rows[1:]]):
            receipt.write_text(''.join(changed))
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, '정리 순서'):
                lifecycle(self.root)

    def test_windows_skips_require_exact_ids_linux_and_assumption_evidence(self):
        cases = dict.fromkeys(WINDOWS, 'skipped')
        linux = {'os.name': 'Linux'}
        self.assertTrue(case_inventory(cases, linux, WINDOWS)['windows_only_skips'])
        self.assertFalse(case_inventory(cases, linux, set())['windows_only_skips'])
        self.assertFalse(case_inventory(cases, {'os.name': 'Windows'}, WINDOWS)['windows_only_skips'])
        cases.pop(next(iter(WINDOWS)))
        cases['other:Test#skipped'] = 'skipped'
        self.assertFalse(case_inventory(cases, linux, cases.keys())['windows_only_skips'])

    def test_assumption_does_not_explain_other_skips_or_missing_evidence(self):
        unknown = 'other:Test#skipped'
        unsupported = min(WINDOWS)
        cases = dict.fromkeys(WINDOWS | {unknown}, 'skipped')
        data = case_inventory(cases, {'os.name': 'Linux'}, cases.keys() - {unsupported})
        self.assertFalse(data['windows_only_skips'])
        self.assertEqual('unverified', data['skip_reasons'][unknown])
        self.assertEqual('unverified', data['skip_reasons'][unsupported])
        for key in WINDOWS - {unsupported}:
            self.assertEqual('windows-required', data['skip_reasons'][key])

    def test_full_case_groups_keep_passes_and_never_fill_gaps_from_other_run(self):
        def record(label, cases):
            summary = dict(finished=label, log_sha256=label, complete=False, build='SUCCESS',
                           exit_code=0, missing={}, totals={'passed': 2, 'skipped': 1})
            return summary, {}, {}, cases

        before = {'m:C#p[0]': 'passed', 'm:C#p[1]': 'passed', 'm:C#p[2]': 'skipped'}
        after = {'m:C#p[0]': 'passed', 'm:C#p[1]': 'skipped', 'm:C#p[3]': 'passed'}
        data = compare_runs(record('first', before), record('second', after), case_ids=True)
        self.assertFalse(data['reproducible'])
        self.assertEqual({('passed', 'passed'): ['m:C#p[0]'], ('passed', 'skipped'): ['m:C#p[1]'],
                          ('skipped', 'absent'): ['m:C#p[2]'], ('absent', 'passed'): ['m:C#p[3]']},
                         {(row['before'], row['after']): row['ids'] for row in data['case_groups']})

    def test_log_binds_each_suite_to_the_source_copy_and_one_start(self):
        paths = {reactor43.ROOT: self.root}
        header = (f'[INFO] Building {reactor43.ROOT} 4.3.2 [1/1]\n'
                  f'[INFO] argLine set to -javaagent:agent.jar=destfile={self.root}/target/jacoco.exec\n')
        suite = ('[INFO] Running C\n'
                 '[ERROR] Tests run: 4, Failures: 1, Errors: 1, Skipped: 1, Time elapsed: 0.1 s <<< FAILURE! -- in C\n')
        self.assertEqual({(reactor43.ROOT, 'C'): ('4', '1', '1', '1')}, logged_suites(header + suite, paths))
        for log in (header.replace('/target/', '/other/target/') + suite, header + suite * 2,
                    header + suite.replace('in C', 'in D'), header + '[INFO] Running C\n'):
            with self.subTest(log=log), self.assertRaises(ValueError):
                logged_suites(log, paths)

    def test_failed_and_error_ids_are_not_collapsed_into_totals(self):
        def record(label, first, second):
            summary = dict(finished=label, log_sha256=label, complete=False, build='FAILURE',
                           exit_code=1, missing={}, totals={'failures': 1, 'errors': 1})
            return summary, {}, {}, {'m:C#a': first, 'm:C#b': second}

        data = compare_runs(record('first', 'error', 'failure'), record('second', 'failure', 'error'),
                            case_ids=True)
        self.assertFalse(data['reproducible'])
        self.assertEqual({'m:C#a': ['error', 'failure'], 'm:C#b': ['failure', 'error']}, data['case_changes'])
        self.assertEqual([['m:C#a'], ['m:C#b']], [group['ids'] for group in data['case_groups']])

    def test_complete_flags_cannot_certify_substituted_pass_ids(self):
        cases = {f'm:C#{i}': 'passed' for i in range(1957)}
        summary = dict(complete=True, full_inventory=True, build='SUCCESS', exit_code=0, missing={},
                       totals={'passed': 1957})
        with self.assertRaisesRegex(ValueError, '전체 통과'):
            compare_runs((dict(summary, finished='a', log_sha256='a'), {}, {}, cases),
                         (dict(summary, finished='b', log_sha256='b'), {}, {}, cases))

    def test_case_count_cannot_substitute_for_the_default_inventory(self):
        cases = {f'm:Test#case[{i}]': 'passed' for i in range(1957)}
        data = case_inventory(cases, {'os.name': 'Linux'}, set())
        self.assertFalse(data['full_inventory'])

    def test_rejects_isolation_drift_even_if_maven_passed(self):
        for options in ({'mode': 'container:' + 'f' * 64}, {'binding': 'bound'},
                        {'omit': 'redis'}, {'replacement': True}):
            self.snapshots(**options)
            with self.subTest(options=options), self.assertRaises(ValueError):
                lifecycle(self.root)

    def test_equal_sized_class_swap_is_visible_and_not_merged_by_name(self):
        (self.root / 'pom.xml').write_text('<project xmlns="http://maven.apache.org/POM/4.0.0">'
                                           '<modules><module>m</module></modules></project>')
        main, test = (self.root / 'm/target' / folder / 'A.class' for folder in ('classes', 'test-classes'))
        for path, value in ((main, b'foo'), (test, b'bar')):
            path.parent.mkdir(parents=True)
            path.write_bytes(value)
        before = class_hashes(self.root)
        main.write_bytes(b'bar')
        test.write_bytes(b'foo')
        self.assertEqual({'m/target/classes/A.class', 'm/target/test-classes/A.class'},
                         set(changes(before, class_hashes(self.root))))

    def test_rejects_link_to_other_build_classes(self):
        (self.root / 'pom.xml').write_text('<project xmlns="http://maven.apache.org/POM/4.0.0">'
                                           '<modules><module>m</module></modules></project>')
        target = self.root / 'm/target'
        target.mkdir(parents=True)
        other = self.root / 'other'
        other.mkdir()
        (other / 'A.class').write_bytes(b'foo')
        (target / 'classes').symlink_to(other, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '경로 변경'):
            class_hashes(self.root)
