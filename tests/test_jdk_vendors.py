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
