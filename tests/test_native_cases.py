from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from verification.runtime.native.cases import WINDOWS_CLASS, WINDOWS_METHODS, collect


FILE = 'org.egovframe.rte.fdl.filehandling'
SAMPLE = FILE + '.FilehandlingServiceTest'


class NativeCasesTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name)
        self.reports = self.source / 'Foundation' / FILE / 'target/surefire-reports'
        self.reports.mkdir(parents=True)

    def suite(self, classname, cases, *, java='17.0.21', system='Linux', **changes):
        counts = dict(tests=str(len(cases)), failures='0', errors='0', skipped='0')
        suite = ET.Element('testsuite', name=classname)
        props = ET.SubElement(suite, 'properties')
        ET.SubElement(props, 'property', name='java.version', value=java)
        ET.SubElement(props, 'property', name='os.name', value=system)
        for method, result in cases:
            case = ET.SubElement(suite, 'testcase', classname=classname, name=method)
            if result:
                node = ET.fromstring(result)
                case.append(node)
                field = {'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}.get(node.tag)
                if field:
                    counts[field] = str(int(counts[field]) + 1)
            ET.SubElement(case, 'system-out').text = 'private stdout'
        suite.attrib.update(counts | changes)
        ET.ElementTree(suite).write(self.reports / f'TEST-{classname}.xml', encoding='utf-8')

    def test_windows_four_keep_passes_and_overlap_issues_without_counting_other_methods(self):
        a, b, c, d = sorted(WINDOWS_METHODS)
        self.suite(WINDOWS_CLASS, [(a, ''), (b, '<skipped message="private"/>'),
                                  (c, '<failure type="java.lang.AssertionError"/>'),
                                  (d, '<error/>'), ('ordinary', '')], java='1.8.0_504', system='Windows Server 2025')
        result = collect(self.source, 'line43')
        self.assertEqual([(a, 'passed'), (b, 'skipped'), (c, 'failure'), (d, 'error')],
                         [(row['name'], row['status']) for row in result['windows43']])
        self.assertEqual(result['windows43'][1:], result['issues'])
        self.assertEqual(dict(module=FILE, classname=WINDOWS_CLASS, name=a, status='passed', type=''),
                         result['windows43'][0])
        self.assertEqual(dict(module=FILE, classname=WINDOWS_CLASS, name=d, status='error', type='',
                              line=None, cause=''), result['issues'][-1])

    def test_non_windows_skips_are_issues_and_beta_does_not_supply_line43_evidence(self):
        cases = [(name, '<skipped/>') for name in WINDOWS_METHODS]
        self.suite(WINDOWS_CLASS, cases, java='1.8.0_504')
        linux = collect(self.source, 'line43')
        self.assertEqual(linux['windows43'], linux['issues'])
        self.suite(WINDOWS_CLASS, cases)
        self.assertEqual({'issues': linux['issues'], 'windows43': []}, collect(self.source, 'line51'))

    def test_only_matching_class_frame_and_last_cause_leave_the_report(self):
        error = f'''<error type="java.lang.IllegalStateException" message="/private/source:91">
java.lang.IllegalStateException: private
    at org.example.Other.testIOUtils(Other.java:901)
    at {SAMPLE}.testIOUtils(FilehandlingServiceTest.java:503)
Caused by: org.springframework.beans.BeanInstantiationException: private
Caused by: java.net.UnknownHostException: private
</error>'''
        failure = f'''<failure type="java.lang.Error: private">
    at {SAMPLE}.helper(/private/FilehandlingServiceTest.java:72)
Caused by: java.net.ConnectException: private
Caused by: private.data.CustomException: private
</failure>'''
        self.suite(SAMPLE, [('testIOUtils(Path)[/private]', error), ('testIOUtils(Path)[other]', failure),
                            ('다른_시험', '<skipped type="private/message"/>'), ('ordinary', '')])
        self.assertEqual([
            dict(module=FILE, classname=SAMPLE, name='testIOUtils', status='error',
                 type='java.lang.IllegalStateException', line=503, cause='java.net.UnknownHostException'),
            dict(module=FILE, classname=SAMPLE, name='testIOUtils', status='failure', type='', line=None, cause=''),
            dict(module=FILE, classname=SAMPLE, name='다른_시험', status='skipped', type=''),
        ], collect(self.source, 'line51')['issues'])

    def test_no_green_from_missing_duplicate_decorated_or_non_windows_ids(self):
        cases = [(name, '') for name in sorted(WINDOWS_METHODS)]
        for rows, system in [(cases[:-1], 'Windows 11'), (cases + cases[:1], 'Windows 11'),
                             (cases[1:] + [(cases[0][0] + '[label]', '')], 'Windows 11'), (cases, 'Linux')]:
            with self.subTest(system=system, count=len(rows)), self.assertRaises(ValueError):
                self.suite(WINDOWS_CLASS, rows, java='1.8.0_504', system=system)
                collect(self.source, 'line43')

    def test_empty_duplicate_retry_unknown_and_inconsistent_results_fail_closed(self):
        with self.assertRaises(ValueError):
            collect(self.source, 'line51')
        for cases, changes in [([], {}), ([('one', ''), ('one', '<error/>')], {}),
                               ([('one', '<flakyFailure/>')], {}), ([('one', '<rerunError/>')], {}),
                               ([('one', '<skipped/>')], {'skipped': '0'}), ([('one', '')], {'flakes': '1'}),
                               ([('/private/name', '<error/>')], {}), ([('one', '')], {'java': '1.8.0_504'})]:
            with self.subTest(cases=cases, changes=changes), self.assertRaises(ValueError):
                self.suite(SAMPLE, cases, **changes)
                collect(self.source, 'line51')
