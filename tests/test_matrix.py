import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path

from tools import matrix


class MatrixTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name)
        for profile, line, jdks in [('line43', '4.3.2', [8, 17, 21, 25]),
                                    ('line51', '5.1.0-Beta-2', [17, 21, 25])]:
            for jdk in jdks:
                tool = 'maven' if jdk == jdks[0] else 'gradle'
                directory = self.source / f'{profile}-jdk{jdk}-{tool}' / 'results'
                directory.mkdir(parents=True)
                version = '1.8.0_514' if jdk == 8 else f'{jdk}.0.1'
                for suite, methods in [('SecurityTest', ['principal']), ('IntegrationTest', ['delivery']),
                                       ('MvcTest', ['bind']), ('JdbcTest', ['rollback']),
                                       ('FrameworkTest', ['validation', 'versions'])]:
                    name = f'org.egovframe.backport.{suite}'
                    root = ET.Element('testsuite', name=name, tests=str(len(methods)), failures='0',
                                      skipped='0', errors='0', time='0.031', hostname='private-host')
                    if tool == 'maven':
                        props = ET.SubElement(root, 'properties')
                        for key, value in [('egov.line', line), ('java.version', version), ('user.dir', str(self.source))]:
                            ET.SubElement(props, 'property', name=key, value=value)
                    elif suite == 'FrameworkTest':
                        ET.SubElement(root, 'system-out').text = f'private-log\nEGOV_TEST_RUNTIME {line} {version}\n'
                    for method in methods:
                        ET.SubElement(root, 'testcase', name=method, classname=name)
                    ET.ElementTree(root).write(directory / f'TEST-{name}.xml')

    def xml(self, run, suite):
        return self.source / run / 'results' / f'TEST-org.egovframe.backport.{suite}Test.xml'

    def test_nested_reports_distinguish_test_jvm_and_excluded_target(self):
        text, ok = matrix.report(self.source)
        self.assertTrue(ok, text)
        self.assertIn('4.3.2 | 8 | 기준 | Maven | 1.8.0_514 | 5 | 6 | 0 | 0 | 0 | 0.155 | 통과', text)
        self.assertIn('5.1.0-Beta-2 | 25 | 탐색 | Gradle | 25.0.1', text)
        self.assertIn('5.1.0-Beta-2 | 8 | 제외', text)
        self.assertNotIn('private-', text)
        self.assertNotIn(str(self.source), text)

    def test_same_number_of_tests_does_not_hide_replaced_method(self):
        path = self.xml('line43-jdk21-gradle', 'Framework')
        tree = ET.parse(path)
        tree.find('testcase').set('name', 'differentMethod')
        tree.write(path)
        text, ok = matrix.report(self.source)
        self.assertFalse(ok)
        self.assertIn('line43-jdk8-maven 대비 누락: FrameworkTest.validation', text)
        self.assertIn('추가: FrameworkTest.differentMethod', text)

    def test_runtime_must_match_even_when_all_tests_pass(self):
        missing = self.xml('line43-jdk17-gradle', 'Framework')
        tree = ET.parse(missing)
        tree.find('system-out').text = 'private-log'
        tree.write(missing)
        moved = self.xml('line51-jdk25-gradle', 'Framework')
        moved.write_bytes(self.xml('line43-jdk21-gradle', 'Framework').read_bytes())
        stale = self.xml('line51-jdk17-maven', 'Security')
        tree = ET.parse(stale)
        tree.find("properties/property[@name='java.version']").set('value', '17.0.2')
        tree.write(stale)
        text, ok = matrix.report(self.source)
        self.assertFalse(ok)
        self.assertIn('line43-jdk17-gradle`: FrameworkTest: EGOV_TEST_RUNTIME', text)
        self.assertIn('line51-jdk25-gradle`: FrameworkTest: 실행환경 불일치', text)
        self.assertIn('요청 25, 관측 21.0.1', text)
        self.assertIn('line51-jdk17-maven`: 클래스별 java.version 불일치', text)

    def test_invalid_or_absent_xml_is_not_zero_failures(self):
        (self.source / 'line43-jdk8-maven').rename(self.source / 'old')
        self.xml('line51-jdk21-gradle', 'Integration').unlink()
        self.xml('line43-jdk21-gradle', 'Security').write_bytes(b'<testsuite>')
        path = self.xml('line43-jdk25-gradle', 'Framework')
        (path.parent.parent / path.name).write_bytes(path.read_bytes())
        text, ok = matrix.report(self.source)
        self.assertFalse(ok)
        self.assertIn('line43-jdk8-maven`: 조합 누락', text)
        self.assertIn('line51-jdk21-gradle`: IntegrationTest: 클래스 누락', text)
        self.assertIn('line43-jdk21-gradle`: JUnit XML', text)
        self.assertIn('line43-jdk25-gradle`: FrameworkTest: 클래스 XML 중복', text)

    def test_cli_keeps_diagnostics_for_failures_and_inconsistent_counts(self):
        for suite, tag in [('Framework', 'failure'), ('Security', 'skipped'), ('Integration', 'error')]:
            path = self.xml('line51-jdk17-maven', suite)
            tree = ET.parse(path)
            ET.SubElement(tree.find('testcase'), tag).text = 'private-stack-trace'
            if tag != 'skipped':
                tree.getroot().set(tag + 's', '1')
            tree.write(path)
        output = self.source / 'review' / 'matrix.md'
        with redirect_stderr(io.StringIO()):
            code = matrix.main(['--input', str(self.source), '--output', str(output)])
        self.assertEqual(code, 1)
        text = output.read_text(encoding='utf-8')
        self.assertIn('5 | 6 | 1 | 1 | 1 | 0.155 | 미통과', text)
        self.assertIn('SecurityTest.principal: 건너뜀', text)
        self.assertIn('skipped 집계와 testcase 불일치', text)
        self.assertIn('IntegrationTest.delivery: 오류', text)
        self.assertIn('FrameworkTest.validation: 실패', text)
        self.assertNotIn('private-', text)
