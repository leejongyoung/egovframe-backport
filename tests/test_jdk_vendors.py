import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tools import jdk_vendors as vendors


class VendorInputs(unittest.TestCase):
    def test_same_vendor_at_different_patch_levels_is_not_a_pair(self):
        pair = [(Path('/one'), {'java.version': '1.8.0_514', 'java.vendor': 'Azul Systems, Inc.'}),
                (Path('/two'), {'java.version': '1.8.0_512', 'java.vendor': 'Azul Systems, Inc.'})]
        with self.assertRaisesRegex(ValueError, 'java.vendor'):
            vendors.group(pair, [8])

    def test_distinct_vendors_must_cover_each_baseline(self):
        pair = [(Path('/one'), {'java.version': '1.8.0_514', 'java.vendor': 'Azul Systems, Inc.'}),
                (Path('/two'), {'java.version': '1.8.0_512', 'java.vendor': 'Amazon.com Inc.'})]
        with self.assertRaisesRegex(ValueError, 'JDK 17'):
            vendors.group(pair, [8, 17])

    def test_relative_java_home_is_not_a_path_lookup(self):
        with self.assertRaisesRegex(ValueError, '절대 경로'):
            vendors.probe(Path('java'))


class VendorParity(unittest.TestCase):
    def setUp(self):
        self.expected = {'java.vendor': 'Amazon.com Inc.', 'java.version': '17.0.21.1',
                         'java.runtime.version': '17.0.21.1+2-LTS', 'java.vm.vendor': 'Amazon.com Inc.',
                         'java.vm.name': 'OpenJDK 64-Bit Server VM', 'java.vm.version': '17.0.21.1+2-LTS',
                         'java.home': '/private/jdk17'}
        settings = '\n'.join(f'    {key} = {value}' for key, value in self.expected.items())
        self.output = (settings + '\nJUnit version 4.13.2\nEGOV_TEST_RUNTIME 5.1.0-Beta-2 17.0.21.1\n'
                       '..\nTime: 0.2\n\nOK (2 tests)\n\n')

    def check_result(self, output):
        vendors.check_junit(output, self.expected, '5.1.0-Beta-2', 2)

    def test_runtime_marker_cannot_mask_a_different_supplier(self):
        self.check_result(self.output)
        with self.assertRaisesRegex(ValueError, 'JDK 불일치'):
            self.check_result(self.output.replace('Amazon.com Inc.', 'Eclipse Adoptium'))

    def test_matching_java_does_not_excuse_wrong_or_ambiguous_line(self):
        for text in ('4.3.2', '5.1.0-Beta-2 17.0.21.1\nEGOV_TEST_RUNTIME 5.1.0-Beta-2'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, '실행환경'):
                self.check_result(self.output.replace('5.1.0-Beta-2', text))

    def test_junit_ok_is_not_enough_if_progress_includes_an_ignored_case_or_count_drops(self):
        for output in (self.output.replace('..', '.I.'), self.output.replace('2 tests', '1 test')):
            with self.assertRaisesRegex(ValueError, '시험 수'):
                self.check_result(output)

    def test_identical_outer_bytecode_does_not_hide_changed_and_missing_inner_classes(self):
        left = {'FrameworkTest.class': 'a', 'FrameworkTest$Visit.class': 'b', 'FrameworkTest$Form.class': 'c'}
        right = {'FrameworkTest.class': 'a', 'FrameworkTest$Visit.class': 'd', 'FrameworkTest$Draft.class': 'c'}
        self.assertEqual(vendors.class_differences(left, right),
                         ['FrameworkTest$Draft.class', 'FrameworkTest$Form.class', 'FrameworkTest$Visit.class'])


class VendorReports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name)
        self.row = dict(line='4.3.2', profile='line43', test_jdk='8', target='8',
                        servlet_api='javax.servlet:javax.servlet-api:4.0.1', scope='baseline')
        self.attempts = []
        for vendor, patch in [('Azul Systems, Inc.', '512'), ('Amazon.com Inc.', '514')]:
            folder = self.output / patch
            reports = folder / 'target/surefire-reports'
            reports.mkdir(parents=True)
            props = {'java.vendor': vendor, 'java.version': f'1.8.0_{patch}',
                     'java.runtime.version': f'1.8.0_{patch}-b01', 'java.vm.vendor': vendor,
                     'java.vm.name': 'OpenJDK 64-Bit Server VM', 'java.vm.version': f'25.{patch}-b01',
                     'java.home': f'/private/{patch}/jre'}
            self.attempts.append((folder, props, 0))
            for suite in ['FrameworkTest', 'IntegrationTest', 'JdbcTest', 'MvcTest', 'SecurityTest']:
                name = 'org.egovframe.backport.' + suite
                root = ET.Element('testsuite', name=name, tests='1', failures='0', errors='0', skipped='0')
                properties = ET.SubElement(root, 'properties')
                for key, value in {**props, 'egov.line': self.row['line']}.items():
                    ET.SubElement(properties, 'property', name=key, value=value)
                ET.SubElement(root, 'testcase', classname=name, name='request')
                path = reports / f'TEST-{name}.xml'
                ET.ElementTree(root).write(path)
                if suite == 'JdbcTest':
                    self.path = path

    def report(self):
        lines, ok = vendors.compare(self.output, self.row, self.attempts)
        return '\n'.join(lines), ok

    def test_different_patch_levels_can_pass_without_exposing_local_paths(self):
        text, ok = self.report()
        self.assertTrue(ok, text)
        self.assertIn('25.514-b01', text)
        self.assertIn('1.8.0_512', text)
        self.assertNotIn('/private/', text)

    def test_single_suite_running_on_a_different_jvm_invalidates_pair(self):
        for key in ('java.home', 'java.vendor', 'java.vm.version', 'java.runtime.version', 'java.version'):
            with self.subTest(key=key):
                tree = ET.parse(self.path)
                prop = tree.find(f"properties/property[@name='{key}']")
                prop.set('value', self.attempts[0][1][key])
                tree.write(self.path)
                text, ok = self.report()
                self.assertFalse(ok)
                self.assertIn(f'JdbcTest: {key}', text)
                prop.set('value', self.attempts[1][1][key])
                tree.write(self.path)

    def test_duplicate_vm_name_is_ambiguous_even_when_values_agree(self):
        tree = ET.parse(self.path)
        ET.SubElement(tree.find('properties'), 'property', name='java.vm.name', value='OpenJDK 64-Bit Server VM')
        tree.write(self.path)
        text, ok = self.report()
        self.assertFalse(ok)
        self.assertIn('JdbcTest: java.vm.name', text)

    def test_case_replacement_with_same_totals_is_reported_by_name(self):
        tree = ET.parse(self.path)
        tree.find('testcase').set('name', 'different')
        tree.write(self.path)
        text, ok = self.report()
        self.assertFalse(ok)
        self.assertIn('JdbcTest.request', text)
        self.assertIn('JdbcTest.different', text)

    def test_skipped_case_is_not_a_matching_pass(self):
        tree = ET.parse(self.path)
        tree.getroot().set('skipped', '1')
        ET.SubElement(tree.find('testcase'), 'skipped')
        tree.write(self.path)
        text, ok = self.report()
        self.assertFalse(ok)
        self.assertIn('JdbcTest.request: 건너뜀', text)

    def test_successful_xml_cannot_mask_nonzero_maven_status(self):
        folder, props, _ = self.attempts[0]
        self.attempts[0] = (folder, props, 1)
        text, ok = self.report()
        self.assertFalse(ok)
        self.assertIn('Maven 종료 코드 1', text)
