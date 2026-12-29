import csv
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path

from tools import jdks, matrix, phase2, provenance, sbom, verification_summary as summary


class VerificationSummaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name)
        self.folder = self.source / 'sbom'
        self.folder.mkdir()
        with jdks.MATRIX.open(encoding='utf-8') as stream:
            for row in csv.DictReader(stream):
                run = matrix.Run(**row)
                if run.scope == 'excluded':
                    continue
                self.write_xml(run, run.directory, summary.inventory(summary.PROJECT))
                if run.scope == 'baseline':
                    self.write_xml(run, f'tomcat-{run.profile}', summary.inventory(summary.PROJECT / 'tomcat'))
                    self.write_xml(run, f'database-{run.profile}', summary.inventory(summary.PROJECT / 'database'))
                    self.write_xml(run, f'sample-{run.profile}', summary.inventory(summary.PROJECT / 'sample', run.profile))
                    self.write_receipt(run.line)

    def write_xml(self, run, directory, suites):
        target = self.source / directory / 'results'
        target.mkdir(parents=True)
        version = '1.8.0_514' if run.test_jdk == '8' else f'{run.test_jdk}.0.1-privateRuntime'
        for suite, methods in suites.items():
            name = matrix.PACKAGE + suite
            root = ET.Element('testsuite', name=name, tests=str(len(methods)), failures='0', skipped='0',
                              errors='0', time='0.01', hostname='privateHost')
            if run.tool == 'Maven':
                props = ET.SubElement(root, 'properties')
                for key, value in [('egov.line', run.line), ('java.version', version), ('user.dir', str(self.source))]:
                    ET.SubElement(props, 'property', name=key, value=value)
            elif suite == 'FrameworkTest':
                ET.SubElement(root, 'system-out').text = f'privateLog\nEGOV_TEST_RUNTIME {run.line} {version}'
            for method in methods:
                ET.SubElement(root, 'testcase', name=method, classname=name)
            ET.ElementTree(root).write(target / f'TEST-{suite}.xml')

    def write_receipt(self, line):
        version = {'4.3.2': '5.3.39-egov.2', '5.1.0-Beta-2': '6.2.19-egov.2'}[line]
        with (phase2.ROOT / 'artifacts/checksums.csv').open(encoding='utf-8') as stream:
            jar = next(row for row in csv.DictReader(stream)
                       if row['artifact'] == 'spring-core' and row['version'] == version)
        component = sbom.library(*(jar[key] for key in phase2.GAV))
        component['hashes'] = sbom.hashes(jar['sha256'])
        doc = sbom.document(line, 'verification-resolved', 'build', {}, [component])
        path = self.folder / f'verification-resolved-{line}.cdx.json'
        path.write_bytes(provenance.encode(doc))
        data = provenance.receipt(phase2.ROOT, line, path)
        (self.folder / f'receipt-{line}.json').write_bytes(provenance.encode(data))

    def test_complete_run_separates_excluded_jdk_and_only_renders_safe_fields(self):
        text, ok = summary.report(self.source)
        self.assertTrue(ok, text)
        self.assertIn('비공식 검증용 · 배포 금지', text)
        self.assertRegex(text, r'시험 조합 ([1-9]\d*)/\1 통과')
        self.assertIn('빌드 영수증 2/2 일치', text)
        self.assertIn('공통 | 5.1.0-Beta-2 | 8 | 제외', text)
        self.assertIn('Tomcat | 4.3.2 | 8 | 기준 | Maven | 8 | 1 | 3 |', text)
        self.assertIn('H2·HSQLDB | 4.3.2 | 8 | 기준 | Maven | 8 |', text)
        self.assertIn('H2·HSQLDB | 5.1.0-Beta-2 | 17 | 기준 | Maven | 17 |', text)
        self.assertIn('공식 예제 일부 | 5.1.0-Beta-2 | 17 | 기준 | Maven | 17 | 1 | 2 |', text)
        self.assertNotIn('private', text)
        self.assertNotIn(str(self.source), text)

    def test_wrong_line_and_skipped_cases_cannot_pass_or_publish_diagnostics(self):
        sample = next((self.source / 'sample-line43').rglob('TEST-*.xml'))
        tree = ET.parse(sample)
        tree.find("properties/property[@name='egov.line']").set('value', '5.1.0-Beta-2')
        tree.write(sample)
        path = self.source / 'line51-jdk25-gradle/results/TEST-FrameworkTest.xml'
        tree = ET.parse(path)
        case = tree.find('testcase')
        case.set('name', 'privateMethod')
        ET.SubElement(case, 'skipped').text = 'privateTrace\n# Untrusted title'
        tree.getroot().set('skipped', '1')
        tree.write(path)
        output = self.source / 'review/summary.md'
        with redirect_stderr(io.StringIO()):
            result = summary.main(['--input', str(self.source), '--output', str(output)])
        self.assertEqual(result, 1)
        text = output.read_text(encoding='utf-8')
        self.assertEqual(text.count('| 미통과:'), 2)
        self.assertIn('건너뜀 발생', text)
        self.assertNotIn('private', text)
        self.assertNotIn('Untrusted', text)

    def test_partial_integration_suite_and_missing_combination_are_not_successes(self):
        path = self.source / 'tomcat-line51/results/TEST-TomcatTest.xml'
        tree = ET.parse(path)
        root = tree.getroot()
        root.remove(root.find('testcase'))
        root.set('tests', str(len(root.findall('testcase'))))
        tree.write(path)
        (self.source / 'line43-jdk17-gradle').rename(self.source / 'old')
        text, ok = summary.report(self.source)
        self.assertFalse(ok)
        self.assertEqual(text.count('| 미통과:'), 2)
        self.assertIn('소스와 시험 목록 불일치', text)
        self.assertIn('XML 누락', text)

    def test_other_line_database_reports_cannot_substitute_for_missing_run(self):
        (self.source / 'database-line51').rename(self.source / 'detached')
        (self.source / 'database-line43').rename(self.source / 'database-line51')
        text, ok = summary.report(self.source)
        self.assertFalse(ok)
        failed = [row for row in text.splitlines() if '| 미통과:' in row]
        self.assertEqual(len(failed), 2)
        self.assertTrue(all(row.startswith('| H2·HSQLDB |') for row in failed))
        self.assertIn('XML 누락', failed[0])
        self.assertIn('JVM 정보 누락 또는 불일치', failed[1])

    def test_stale_receipt_and_missing_sbom_fail_independently_of_green_xml(self):
        path = self.folder / 'verification-resolved-4.3.2.cdx.json'
        path.write_bytes(path.read_bytes() + b'\n')
        (self.folder / 'verification-resolved-5.1.0-Beta-2.cdx.json').unlink()
        text, ok = summary.report(self.source)
        self.assertFalse(ok)
        self.assertRegex(text, r'시험 조합 ([1-9]\d*)/\1 통과')
        self.assertIn('빌드 영수증 0/2 일치', text)
        self.assertIn('영수증 대조 실패', text)
        self.assertIn('근거 파일 누락', text)
