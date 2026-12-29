from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from tools import excel_coverage as excel


class ExcelCoverageTest(unittest.TestCase):
    suites = {'example.ExcelTest': ['download'], 'example.POIExcelTest': ['download']}

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.run = Path(work.name).resolve()
        self.module = self.run / 'source43/Foundation' / excel.EXCEL
        self.reports = self.module / 'target/surefire-reports'
        self.reports.mkdir(parents=True)
        self.build = {'reactor': 'SUCCESS', 'phase': 'test', 'counts': (2, 0, 0, 0)}

    def suite(self, name, *, cases=('download',), owner=None, status=None, properties=None, **attrs):
        counts = {'tests': str(len(cases)), 'failures': '0', 'errors': '0', 'skipped': '0'}
        root = ET.Element('testsuite', name=name, **(counts | attrs))
        props = ET.SubElement(root, 'properties')
        values = {'java.version': '1.8.0_504', 'os.name': 'Linux', 'os.arch': 'aarch64',
                  'basedir': str(self.module)}
        for key, value in (values | (properties or {})).items():
            ET.SubElement(props, 'property', name=key, value=value)
        for method in cases:
            case = ET.SubElement(root, 'testcase', classname=owner or name, name=method)
            if status:
                ET.SubElement(case, status)
        ET.ElementTree(root).write(self.reports / f'TEST-{name}.xml', encoding='utf-8')

    def test_distinguishes_same_method_in_two_classes_and_rejects_wrong_owner(self):
        for name in self.suites:
            self.suite(name)
        row = excel.audit(self.module, self.suites, self.build)
        self.assertTrue(row['excel_complete'])
        self.assertEqual({'example.ExcelTest#download', 'example.POIExcelTest#download'}, set(row['cases']))
        self.suite('example.POIExcelTest', owner='example.ExcelTest')
        with self.assertRaises(ValueError):
            excel.audit(self.module, self.suites, self.build)

    def test_identical_total_cannot_hide_duplicates_renames_or_parameter_suffixes(self):
        for cases in [('download', 'download'), ('download', 'other'), ('download[0]', 'download[1]')]:
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                self.suite('example.ExcelTest', cases=cases)
                excel.audit(self.module, self.suites, self.build)

    def test_reactor_skip_is_not_a_surefire_skip_or_an_empty_success(self):
        row = excel.audit(self.module, self.suites, {'reactor': 'SKIPPED'})
        self.assertFalse(row['excel_complete'])
        self.assertEqual((0, 0, 2), (row['tests'], row['skipped'], len(row['missing'])))
        self.suite('example.POIExcelTest', status='skipped', skipped='1')
        with self.assertRaises(ValueError):
            excel.audit(self.module, self.suites, {'reactor': 'SKIPPED'})
        row = excel.audit(self.module, self.suites, self.build | {'counts': (1, 0, 0, 1)})
        self.assertFalse(row['excel_complete'])
        self.assertEqual((0, 1, ['example.ExcelTest#download']), (row['passed'], row['skipped'], row['missing']))

    def test_checks_outcomes_against_both_xml_and_maven(self):
        self.suite('example.ExcelTest', status='failure', failures='1')
        self.suite('example.POIExcelTest', status='error', errors='1')
        failed = self.build | {'reactor': 'FAILURE', 'counts': (2, 1, 1, 0)}
        row = excel.audit(self.module, self.suites, failed)
        self.assertFalse(row['excel_complete'])
        self.assertEqual((0, 1, 1), (row['passed'], row['failures'], row['errors']))
        with self.assertRaises(ValueError):
            excel.audit(self.module, self.suites, self.build)
        self.suite('example.ExcelTest', status='failure')
        with self.assertRaises(ValueError):
            excel.audit(self.module, self.suites, failed)

    def test_rejects_mixed_selections_and_wrong_workspaces(self):
        selector = excel.selector(self.suites)
        props = {'test': selector, 'user.home': str(self.run / 'home'), 'java.io.tmpdir': str(self.run / 'tmp'),
                 'maven.repo.local': str(self.run / 'repo')}
        for name in self.suites:
            self.suite(name, properties=props)
        self.assertTrue(excel.audit(self.module, self.suites, self.build, selector)['excel_complete'])
        with self.assertRaises(ValueError):
            excel.audit(self.module, self.suites, self.build)
        for change in ({'test': '*Test'}, {'user.home': str(self.module)}, {'java.version': '17'},
                       {'basedir': str(self.run)}, {'maven.repo.local': str(self.run / 'shared')}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.suite('example.ExcelTest', properties=props | change)
                excel.audit(self.module, self.suites, self.build, selector)
