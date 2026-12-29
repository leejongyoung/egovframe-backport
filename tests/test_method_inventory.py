from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.method_inventory import KINDS, project_cases, reconcile


class MethodInventoryTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.xml = self.root / 'target/surefire-reports/TEST-example.SampleTest.xml'
        self.xml.parent.mkdir(parents=True)
        self.module = {'packaging': 'jar', 'suites': {'example.SampleTest': ['one', 'two']},
                       'enclosed': {'example.SampleTest': {'one': 'example.SampleTest$Inner'}}}

    def test_missing_suite_partial_suite_and_runner_error_remain_distinct(self):
        row, expected, missing, absent, cases = project_cases('m', self.root, self.module, {'reactor': 'SKIPPED'})
        self.assertEqual({'m:example.SampleTest$Inner#one', 'm:example.SampleTest#two'}, expected)
        self.assertEqual((expected, {'example.SampleTest'}, {}, 0), (missing, absent, cases, row['passed']))
        self.xml.write_text(
            '<testsuite name="example.SampleTest" tests="2" failures="0" errors="1" skipped="1">'
            '<properties><property name="java.version" value="1.8.0_514"/>'
            f'<property name="basedir" value="{self.root}"/></properties>'
            '<testcase classname="example.SampleTest$Inner" name="one"><skipped/></testcase>'
            '<testcase classname="example.SampleTest" name="initializationError"><error/></testcase></testsuite>',
            encoding='utf-8')
        build = {'reactor': 'FAILURE', 'phase': 'test', 'counts': (2, 0, 1, 1)}
        row, _, missing, absent, cases = project_cases('m', self.root, self.module, build)
        self.assertEqual(({'m:example.SampleTest#two'}, set(), 0), (missing, absent, row['passed']))
        self.assertEqual({'m:example.SampleTest$Inner#one': 'skipped',
                          'm:example.SampleTest#initializationError': 'error'}, cases)

    def test_equal_totals_cannot_hide_swapped_results_or_disappearing_instances(self):
        one, two = 'm:C#vector[a #1]', 'm:C#vector[a #2]'
        other = 'n:C#vector[a #1]'
        methods = {'m:C#vector', 'n:C#vector'}
        summary = {'complete': False}
        data = reconcile({'original': (methods, summary, {one: 'passed', two: 'failure'}),
                          'derived': (methods, summary, {two: 'passed', one: 'failure'}),
                          'services': (methods, summary, {two: 'passed', other: 'skipped'})})
        self.assertEqual({one: ('passed', 'failure', 'absent'), two: ('failure', 'passed', 'passed'),
                          other: ('absent', 'absent', 'skipped')},
                         {key: tuple(group[kind] for kind in KINDS)
                          for group in data['case_groups'] for key in group['ids']})
        self.assertFalse(data['complete'])

    def test_equal_method_counts_with_different_ids_do_not_reconcile(self):
        runs = {kind: ({'m:C#one'}, {'complete': False}, {}) for kind in KINDS}
        runs['services'] = ({'m:C#two'}, {'complete': False}, {})
        with self.assertRaisesRegex(ValueError, '메서드 ID'):
            reconcile(runs)
