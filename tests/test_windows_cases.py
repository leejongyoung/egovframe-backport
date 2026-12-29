from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from tools.windows_cases import validate, windows_methods


class WindowsCasesTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.methods = {'example.A': ['단일'], 'example.B': ['첫째', '둘째']}
        for cls, names in self.methods.items():
            suite = ET.Element('testsuite', name=cls, tests=str(len(names)), failures='0', errors='0', skipped='0')
            properties = ET.SubElement(suite, 'properties')
            for key, value in [('os.name', 'Windows 11'), ('os.arch', 'aarch64'),
                               ('java.version', '17.0.21'), ('java.specification.version', '17')]:
                ET.SubElement(properties, 'property', name=key, value=value)
            for name in reversed(names):
                ET.SubElement(suite, 'testcase', classname=cls, name=name)
            ET.ElementTree(suite).write(self.root / f'TEST-{cls}.xml', encoding='utf-8')
        self.path = self.root / 'TEST-example.B.xml'

    def test_same_count_cannot_hide_duplicate_or_wrong_class(self):
        self.assertEqual(['example.A#단일', 'example.B#둘째', 'example.B#첫째'],
                         validate(self.root, self.methods)['cases'])
        original = self.path.read_bytes()
        for key, value in [('name', '첫째'), ('classname', 'example.A')]:
            with self.subTest(key=key):
                suite = ET.fromstring(original)
                suite.find('testcase').set(key, value)
                ET.ElementTree(suite).write(self.path)
                with self.assertRaises(ValueError):
                    validate(self.root, self.methods)

    def test_clean_totals_do_not_override_case_result(self):
        original = self.path.read_bytes()
        for tag in ('skipped', 'failure', 'error', 'flakyFailure', 'rerunError'):
            with self.subTest(tag=tag):
                suite = ET.fromstring(original)
                ET.SubElement(suite.find('testcase'), tag)
                ET.ElementTree(suite).write(self.path)
                with self.assertRaises(ValueError):
                    validate(self.root, self.methods)

    def test_reject_mixed_runs_and_non_windows(self):
        for os_name in ('Windows 10', 'Mac OS X'):
            with self.subTest(os_name=os_name):
                tree = ET.parse(self.path)
                tree.find("properties/property[@name='os.name']").set('value', os_name)
                tree.write(self.path)
                with self.assertRaises(ValueError):
                    validate(self.root, self.methods)

    def test_other_run_in_directory_is_not_ignored(self):
        (self.root / 'TEST-stale.xml').write_bytes(self.path.read_bytes())
        with self.assertRaises(ValueError):
            validate(self.root, self.methods)

    def test_matching_maven_version_does_not_identify_source(self):
        (self.root / 'pom.xml').write_text('<project><version>5.1.0</version></project>', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            windows_methods(self.root)
