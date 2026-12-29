import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

from verification.transition.starters import run


class StarterRunTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.module = Path(scratch.name)
        java = self.module / 'src/test/java/office'
        java.mkdir(parents=True)
        (java / 'PriceTest.java').write_text('package office;\nclass PriceTest {\n'
                                              ' @Test void read() {}\n @Test void list() {}\n}\n')
        self.reports = self.module / 'target/surefire-reports'
        self.reports.mkdir(parents=True)

    def suite(self, *methods, boot='4.1.4'):
        node = ET.Element('testsuite', name='office.PriceTest', tests=str(len(methods)),
                          errors='0', failures='0', skipped='0')
        props = ET.SubElement(node, 'properties')
        for name, value in (('java.version', '17.0.21'), ('boot.version', boot)):
            ET.SubElement(props, 'property', name=name, value=value)
        for method in methods:
            ET.SubElement(node, 'testcase', name=method, classname='office.PriceTest')
        ET.ElementTree(node).write(self.reports / 'TEST-office.PriceTest.xml')

    def test_reports_must_cover_the_same_cases_not_just_the_same_total(self):
        self.suite('read', 'list()')
        self.assertEqual(run.check_reports(self.module, '4.1.4')['tests'], 2)
        for methods in [('read',), ('read', 'read()'), ('read', 'create')]:
            self.suite(*methods)
            with self.subTest(methods=methods), self.assertRaises(ValueError):
                run.check_reports(self.module, '4.1.4')

    def test_reused_baseline_xml_cannot_prove_new_version(self):
        self.suite('read', 'list', boot='3.5.16')
        with self.assertRaisesRegex(ValueError, 'Boot'):
            run.check_reports(self.module, '4.1.4')

    def test_unchanged_build_must_not_count_download_failure_as_api_break(self):
        (self.module / 'exit.txt').write_text('1\n')
        (self.module / 'maven.log').write_text('Apache Maven 3.9.16 (test)\nJava version: 17, vendor: Eclipse\n'
                                                f':clean (default-clean) @ trial-{self.module.name} ---\n'
                                                '[ERROR] Could not resolve dependencies\n[INFO] BUILD FAILURE\n')
        with self.assertRaisesRegex(ValueError, '준비 오류'):
            run.result(self.module, 'unchanged', None, None)
