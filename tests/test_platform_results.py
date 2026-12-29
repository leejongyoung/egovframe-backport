import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path

from tools import matrix, platform_results as platform, verification_summary


class PlatformResultsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / '한글 경로'
        self.inputs = self.root / 'surefire-reports'
        self.inputs.mkdir(parents=True)
        self.results = self.root / 'results'
        self.plan = platform.baselines()
        self.expected = platform.methods()

    def write_suites(self, system='linux', profile='line43'):
        version, vendor = ('1.8.0_504', 'Temurin') if profile == 'line43' else ('17.0.20.1', 'Eclipse Adoptium')
        props = {'java.version': version, 'java.vendor': vendor, 'egov.line': self.plan[profile]['line'],
                 'os.name': 'Linux' if system == 'linux' else 'Windows Server 2025',
                 'os.arch': 'aarch64' if system == 'linux' else 'amd64', 'user.home': 'privatePath'}
        for suite, methods in verification_summary.inventory(verification_summary.PROJECT).items():
            name = matrix.PACKAGE + suite
            root = ET.Element('testsuite', name=name, tests=str(len(methods)), errors='0', failures='0', skipped='0')
            properties = ET.SubElement(root, 'properties')
            for key, value in props.items():
                ET.SubElement(properties, 'property', name=key, value=value)
            for method in methods:
                ET.SubElement(root, 'testcase', name=method, classname=name)
            ET.SubElement(root, 'system-out').text = 'privateOutput'
            ET.ElementTree(root).write(self.inputs / f'TEST-{suite}.xml')

    def collect(self, system='linux', profile='line43', maven='success'):
        return platform.main(['collect', '--os', system, '--profile', profile, '--maven', maven,
                              '--input', str(self.inputs), '--output', str(self.results)])

    def report(self):
        return platform.report(self.results, self.plan, len(self.expected))

    def test_both_baselines_on_both_systems_publish_only_projected_values(self):
        for system in ('linux', 'windows'):
            for profile in ('line43', 'line51'):
                self.write_suites(system, profile)
                self.assertEqual(self.collect(system, profile), 0)
        text, ok = self.report()
        self.assertTrue(ok, text)
        self.assertIn('통과 4/4', text)
        self.assertIn('windows / amd64 | 1.8.0_504', text)
        self.assertIn('linux / aarch64 | 17.0.20.1', text)
        for path in self.results.iterdir():
            self.assertNotRegex(path.read_text(), 'private|testcase|FrameworkTest')

    def test_missing_cells_cannot_inherit_linux_results_or_replace_existing_evidence(self):
        self.write_suites()
        self.assertEqual(self.collect(), 0)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.collect(maven='failure'), 1)
        self.assertEqual(self.collect('windows'), 1)
        output = self.root / 'report.md'
        self.assertEqual(platform.main(['report', '--input', str(self.results), '--output', str(output)]), 1)
        text = output.read_text(encoding='utf-8')
        self.assertIn('통과 1/4', text)
        self.assertEqual(text.count('자료 누락'), 2)
        self.assertIn('OS·아키텍처 확인 필요', text)

    def test_skips_reduce_the_executed_count_and_fail_even_with_green_maven(self):
        self.write_suites()
        path = self.inputs / 'TEST-JdbcTest.xml'
        tree = ET.parse(path)
        tree.getroot().set('skipped', '1')
        ET.SubElement(tree.find('testcase'), 'skipped').text = 'privateReason'
        tree.write(path)
        self.assertEqual(self.collect(), 1)
        text, _ = self.report()
        total = len(self.expected)
        self.assertIn(f'| {total} | {total - 1} | 0 | 0 | 1 |', text)
        self.assertNotIn('private', (self.results / 'linux-line43.json').read_text())

    def test_same_count_with_replaced_method_and_wrong_profile_are_not_coverage(self):
        self.write_suites()
        path = self.inputs / 'TEST-MvcTest.xml'
        tree = ET.parse(path)
        tree.find('testcase').set('name', 'privateMethod')
        tree.write(path)
        self.assertEqual(self.collect(), 1)
        self.write_suites()
        self.assertEqual(self.collect(profile='line51'), 1)
        text, _ = self.report()
        self.assertIn('소스 목록 불일치', text)
        self.assertIn('Temurin·JDK 불일치', text)
        self.assertNotIn('private', text)

    def test_mixed_vendor_and_malformed_suite_cannot_be_hidden_by_good_cases(self):
        self.write_suites()
        path = self.inputs / 'TEST-SecurityTest.xml'
        tree = ET.parse(path)
        tree.find("properties/property[@name='java.vendor']").set('value', 'privateVendor')
        tree.write(path)
        self.assertEqual(self.collect(), 1)
        self.write_suites('windows')
        (self.inputs / 'TEST-extra.xml').write_text('<testsuite')
        self.assertEqual(self.collect('windows'), 1)
        text, _ = self.report()
        self.assertIn('Temurin·JDK 불일치', text)
        self.assertIn('XML 집계', text)
        self.assertNotIn('private', text)

    def test_no_xml_is_not_execution_and_green_xml_does_not_override_build_failure(self):
        self.assertEqual(self.collect(maven='skipped'), 1)
        self.write_suites('windows')
        self.assertEqual(self.collect('windows', maven='failure'), 1)
        text, _ = self.report()
        self.assertIn('시험 기록 1개', text)
        self.assertIn('통과 0/4', text)
        self.assertIn('Maven failure', text)
        self.assertIn('Maven skipped', text)

    def test_renamed_and_corrupt_summaries_are_rejected_without_interpolation(self):
        self.write_suites()
        self.assertEqual(self.collect(), 0)
        path = self.results / 'linux-line43.json'
        data = json.loads(path.read_text())
        path.rename(self.results / 'windows-line43.json')
        path.write_text(json.dumps(dict(data, jdk='8\n# privateHeading')))
        (self.results / 'linux-line51.json').write_text('{')
        text, _ = self.report()
        self.assertEqual(text.count('자료 오류'), 3)
        self.assertNotIn('private', text)
