from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest

from tests import test_native_compare
from tools import native_cases


class NativeCaseJoinTest(unittest.TestCase):
    def setUp(self):
        self.data = test_native_compare.NativeComparisonTest()
        self.addCleanup(self.data.doCleanups)
        self.data.setUp()
        self.data.capture()

    def test_original_totals_supply_no_names_and_conditionals_are_counted_once(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(1, native_cases.main([*self.data.args, '--strict']))
        report = json.loads(self.data.output.read_bytes())
        original, linux, windows = 'original-windows-line43-1', 'control-linux-line43-1', 'control-windows-line43-1'
        jobs = report['jobs']
        self.assertEqual(jobs[original]['totals']['tests'], jobs[original]['unavailable']['tests'])
        self.assertEqual(4, jobs[linux]['reported']['tests'])
        self.assertEqual(4, jobs[windows]['reported']['passed'])
        line = report['lines']['line43']
        self.assertIsNone(line['common']['original'])
        self.assertIsNone(line['common']['diagnostic'])
        self.assertEqual(4, line['common']['control']['methods'])
        self.assertEqual(0, line['common']['control']['same_outcomes'])
        for row in line['methods']:
            self.assertIsNone(row['jobs'][original])
            self.assertEqual({'skipped': 1}, row['jobs'][linux])
            self.assertEqual({'passed': 1}, row['jobs'][windows])
            self.assertNotIn('control-windows-line51-1', row['jobs'])

    def test_matching_totals_do_not_turn_absent_methods_into_passes(self):
        file = self.data.beta / 'work/cases.json'
        data = json.loads(file.read_bytes())
        data['issues'][0]['classname'] = test_native_compare.FILE + '.OtherTest'
        test_native_compare.save(file, data)
        self.data.pack()
        report = native_cases.compare(*self.data.folders)
        line = report['lines']['line51']
        self.assertEqual(0, line['common']['control']['methods'])
        self.assertEqual(1, line['common']['diagnostic']['methods'])
        rows = {row['classname']: row['jobs'] for row in line['methods']}
        self.assertIsNone(rows[test_native_compare.FILE + '.OtherTest']['control-windows-line51-1'])
        self.assertIsNone(rows[test_native_compare.FILE + '.ExampleTest']['control-linux-line51-1'])

    def test_parameter_labels_lost_in_capture_are_not_reconstructed_or_collapsed(self):
        row = dict(module=test_native_compare.FILE, classname=test_native_compare.FILE + '.FileTest', name='read')
        evidence = dict(windows43=[], issues=[dict(row, status=s) for s in ('error', 'error', 'skipped')])
        methods = native_cases.method_counts(evidence, {test_native_compare.FILE: {'passed': 0}})
        self.assertEqual([{'error': 2, 'skipped': 1}], list(methods.values()))
        totals = dict(tests=3, passed=0, failures=0, errors=2, skipped=1)
        counts = native_cases.availability(totals, methods)
        self.assertEqual(1, counts['distinct_methods'])
        self.assertEqual(3, counts['reported']['tests'])

    def test_reference_passes_and_unreported_parameter_invocations_stay_local(self):
        module = test_native_compare.FILE
        owner = module + '.ExampleTest'
        first, second, extra = [(module, owner, name) for name in ('read', 'write', 'other')]
        linux = {first: Counter(passed=2), second: Counter(passed=1)}
        hosted = {first: Counter(error=1), extra: Counter(skipped=1)}
        projects = {module: test_native_compare.row('FAILURE', 'test-issues', passed=1, errors=1, skipped=1)}
        jobs = {'win': dict(variant='control', projects=native_cases.project_counts(projects, hosted))}
        line = native_cases.matrix({'win': hosted}, jobs, ({}, linux))
        by_method = {row['name']: row for row in line['methods']}
        self.assertIsNone(by_method['write']['jobs']['win'])
        self.assertEqual({'error': 1}, by_method['read']['jobs']['win'])
        self.assertIsNone(by_method['other']['linux'])
        suite = line['suites'][module + ':' + owner]
        self.assertEqual(3, suite['linux_passed'])
        self.assertEqual(2, suite['expected_methods'])
        self.assertEqual(dict(matched=1, unreported=1, outside_reference=1, same_outcomes=0,
                              reported_cases=2, reported_passed=0, module_xml=True), suite['jobs']['win'])
        self.assertEqual(1, jobs['win']['projects'][module]['unavailable']['passed'])

    def test_missing_xml_does_not_allocate_reference_passes_to_skipped_project(self):
        module = test_native_compare.EXCEL
        owner = module + '.ExampleTest'
        projects = {module: test_native_compare.row('SKIPPED', 'reactor-skipped')}
        jobs = {'mac': dict(variant='original', projects=native_cases.project_counts(projects, {}))}
        linux = {(module, owner, 'read'): Counter(passed=1)}
        line = native_cases.matrix({'mac': {}}, jobs, ({}, linux))
        self.assertFalse(line['suites'][module + ':' + owner]['jobs']['mac']['module_xml'])
        self.assertEqual(1, jobs['mac']['reference']['unreported'])
        self.assertEqual(0, jobs['mac']['projects'][module]['unavailable']['tests'])

    def test_changed_extract_is_not_treated_as_unavailable(self):
        (self.data.beta / 'work/cases.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'ZIP과 추출본'):
            native_cases.compare(*self.data.folders)
