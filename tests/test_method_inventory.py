from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.method_inventory import KINDS, project_cases, reconcile
from tools.runtime43_tests import PARAMETERIZED


class MethodInventoryTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.xml = self.root / 'target/surefire-reports/TEST-example.SampleTest.xml'
        self.xml.parent.mkdir(parents=True)
        self.module = {'packaging': 'jar', 'suites': {'example.SampleTest': ['one', 'two']},
                       'enclosed': {'example.SampleTest': {'one': 'example.SampleTest$Inner'}}}

    def write_suite(self, body):
        self.xml.write_text(
            '<testsuite name="example.SampleTest" tests="2" failures="0" errors="1" skipped="1">'
            '<properties><property name="java.version" value="1.8.0_514"/>'
            '<property name="os.name" value="Linux"/><property name="os.arch" value="aarch64"/>'
            f'<property name="basedir" value="{self.root}"/></properties>{body}</testsuite>', encoding='utf-8')
        return {'reactor': 'FAILURE', 'phase': 'test', 'counts': (2, 0, 1, 1)}

    def test_missing_suite_partial_suite_and_runner_error_remain_distinct(self):
        row, expected, missing, absent, cases = project_cases('m', self.root, self.module, {'reactor': 'SKIPPED'}, set())
        self.assertEqual({'m:example.SampleTest$Inner#one', 'm:example.SampleTest#two'}, expected)
        self.assertEqual((expected, {'example.SampleTest'}, {}, 0), (missing, absent, cases, row['passed']))
        build = self.write_suite(
            '<testcase classname="example.SampleTest$Inner" name="one"><skipped/></testcase>'
            '<testcase classname="example.SampleTest" name="initializationError"><error/></testcase>')
        row, _, missing, absent, cases = project_cases('m', self.root, self.module, build, set())
        self.assertEqual(({'m:example.SampleTest#two'}, set(), 0), (missing, absent, row['passed']))
        self.assertEqual({'m:example.SampleTest$Inner#one': 'skipped',
                          'm:example.SampleTest#initializationError': 'error'}, cases)

    def test_duplicate_case_diagnostic_includes_id_and_both_outcomes(self):
        build = self.write_suite(
            '<testcase classname="example.SampleTest" name="two"><skipped/></testcase>'
            '<testcase classname="example.SampleTest" name="two"><error/></testcase>')
        with self.assertRaisesRegex(ValueError, 'm:example.SampleTest#two.*skipped.*error'):
            project_cases('m', self.root, self.module, build, set())

    def test_duplicate_method_is_not_collapsed_into_one_missing_id(self):
        self.module['suites']['example.SampleTest'].append('one')
        with self.assertRaisesRegex(ValueError, r'SampleTest\$Inner#one.*중복'):
            project_cases('m', self.root, self.module, {'reactor': 'SKIPPED'}, set())

    def executions(self, methods, *cases):
        runs = {}
        for i, (label, results) in enumerate(zip(KINDS, cases, strict=True)):
            summary = {'complete': False, 'platform': {'os.name': 'Linux', 'os.arch': 'aarch64'},
                       'classes_sha256': 'same', 'finished': f'2026-12-29T10:00:0{i}Z', 'log_sha256': label,
                       'missing_methods': sorted(methods - {key.partition('[')[0] for key in results})}
            runs[label] = methods, summary, results
        return runs

    def test_equal_totals_cannot_hide_swapped_results_or_disappearing_instances(self):
        one, two = 'm:C#vector[a #1]', 'm:C#vector[a #2]'
        other = 'n:C#vector[a #1]'
        data = reconcile(self.executions(
            {'m:C#vector', 'n:C#vector'}, {one: 'passed', two: 'failure'}, {two: 'passed', one: 'failure'},
            {two: 'passed', other: 'skipped'}, {one: 'passed', other: 'skipped'}))
        self.assertEqual({one: ('passed', 'failure', 'absent', 'passed'),
                          two: ('failure', 'passed', 'passed', 'absent'),
                          other: ('absent', 'absent', 'skipped', 'skipped')},
                         {key: tuple(group[kind] for kind in KINDS)
                          for group in data['case_groups'] for key in group['ids']})
        pairs = {(p['before'], p['after']): p for p in data['comparisons']}
        swapped = pairs['original', 'derived']
        self.assertEqual((1, 1, 1), (swapped['regressed'], swapped['recovered'], swapped['both_absent']))
        repeat = pairs['services', 'services_repeat']
        self.assertEqual((1, 1, 0), (repeat['added'], repeat['lost'], repeat['regressed']))
        self.assertEqual([two], data['runs']['services_repeat']['missing_cases'])
        self.assertFalse(data['complete'])

    def test_never_reported_case_is_not_replaced_by_runner_error(self):
        runner, absent = 'm:C#initializationError', 'm:C#missing'
        data = reconcile(self.executions({absent}, {runner: 'error'}, {}, {}, {}))
        original = data['runs']['original']
        self.assertEqual(([absent], [runner], 0), (original['missing_cases'], original['runner_cases'],
                                                  original['reported_cases']))
        self.assertTrue(all(p['both_absent'] == 1 and p['lost'] == 0 for p in data['comparisons']))

    def test_parameterized_denominator_requires_an_actual_case_list(self):
        with self.assertRaisesRegex(ValueError, '매개변수 사례 목록 누락'):
            reconcile(self.executions({f'm:{PARAMETERIZED}#vector'}, {}, {}, {}, {}))

    def test_other_os_and_duplicate_service_evidence_are_rejected(self):
        runs = self.executions({'m:C#one'}, {}, {}, {}, {})
        repeat = runs['services_repeat'][1]
        repeat['platform']['os.name'] = 'Windows'
        with self.assertRaisesRegex(ValueError, 'OS'):
            reconcile(runs)
        repeat['platform']['os.name'] = 'Linux'
        repeat['finished'] = '2026-12-29T19:00:02+09:00'
        with self.assertRaisesRegex(ValueError, '종료 시각 중복'):
            reconcile(runs)
        repeat['finished'] = '2026-12-29T10:00:03Z'
        repeat['log_sha256'] = runs['services'][1]['log_sha256']
        with self.assertRaisesRegex(ValueError, '로그'):
            reconcile(runs)

    def test_equal_method_counts_with_different_ids_do_not_reconcile(self):
        runs = {kind: ({'m:C#one'}, {'complete': False}, {}) for kind in KINDS}
        runs['services'] = ({'m:C#two'}, {'complete': False}, {})
        with self.assertRaisesRegex(ValueError, '메서드 ID'):
            reconcile(runs)
