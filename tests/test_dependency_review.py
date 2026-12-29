import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import classpath_parity, dependency_review, matrix, phase2, provenance, sbom, verification_summary


class DependencyReviewTests(unittest.TestCase):
    def setUp(self):
        scratch = phase2.ROOT / 'build/phase8/33'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.before = Path(tmp.name) / 'private-before'
        self.after = Path(tmp.name) / 'private-after'
        self.output = Path(tmp.name) / 'review.md'
        self.plan = classpath_parity.plan()
        self.line = '4.3.2'
        _, pins, jars = provenance.check(phase2.ROOT)
        key = next(k for k in pins if k[1] == 'spring-core' and phase2.CURRENT[self.line] in pins[k])
        self.core = {':'.join(key): jars[key]['sha256']}
        for source in (self.before, self.after):
            self.write_run(source)
        self.args = ['--before', str(self.before), '--after', str(self.after), '--line', self.line,
                     '--output', str(self.output)]

    def write_run(self, source, version='1', digest='b' * 64):
        folder = source / 'sbom'
        folder.mkdir(parents=True, exist_ok=True)
        for job in self.plan:
            directory = source / job.directory
            directory.mkdir(exist_ok=True)
            jars = {job.servlet_api: 'a' * 64}
            if job.line == self.line:
                jars.update(self.core)
                jars[f'example:lib:{version}'] = digest
                self.write_xml(job, directory, verification_summary.PROJECT)
                if job.scope == 'baseline':
                    for module in ('tomcat', 'database', 'sample'):
                        self.write_xml(job, source / f'{module}-{job.profile}', verification_summary.PROJECT / module,
                                       job.profile if module == 'sample' else 'test')
                    components = [dict(sbom.library(*gav.split(':')), hashes=sbom.hashes(value))
                                  for gav, value in jars.items()]
                    doc = sbom.document(job.line, 'verification-resolved', 'build', {}, components)
                    path = folder / f'verification-resolved-{job.line}.cdx.json'
                    path.write_bytes(provenance.encode(doc))
                    receipt = provenance.receipt(phase2.ROOT, job.line, path)
                    (folder / f'receipt-{job.line}.json').write_bytes(provenance.encode(receipt))
            (directory / 'parity.json').write_text(json.dumps(jars), encoding='utf-8')

    def write_xml(self, job, directory, project, source_set='test'):
        directory.mkdir(exist_ok=True)
        for suite, methods in verification_summary.inventory(project, source_set).items():
            name = matrix.PACKAGE + suite
            root = ET.Element('testsuite', name=name, tests=str(len(methods)), errors='0', failures='0', skipped='0')
            if job.tool == 'Maven':
                props = ET.SubElement(root, 'properties')
                ET.SubElement(props, 'property', name='java.version', value=job.test_jdk)
                ET.SubElement(props, 'property', name='egov.line', value=job.line)
            elif suite == 'FrameworkTest':
                ET.SubElement(root, 'system-out').text = f'EGOV_TEST_RUNTIME {job.line} {job.test_jdk}'
            for method in methods:
                ET.SubElement(root, 'testcase', name=method, classname=name)
            ET.ElementTree(root).write(directory / f'TEST-{suite}.xml')

    def test_rerun_is_not_a_dependency_change_and_ignores_saved_summary(self):
        (self.after / 'summary.md').write_text('private stale failure', encoding='utf-8')
        text, ok = dependency_review.report(self.before, self.after, self.line)
        self.assertTrue(ok)
        self.assertIn('차이 없음 — 의존성 교체를 시험한 근거가 아니다', text)
        self.assertIn('제거 0개 · 공통 3개 · 추가 0개', text)
        self.assertNotIn('private', text)
        self.assertNotIn('5.1.0-Beta-2', text)

    def test_changed_version_and_test_regression_are_separate_observations(self):
        self.write_run(self.after, version='2')
        path = next((self.after / 'tomcat-line43').glob('TEST-*.xml'))
        tree = ET.parse(path)
        ET.SubElement(tree.find('testcase'), 'failure').text = 'private stack trace'
        tree.getroot().set('failures', '1')
        tree.write(path)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(dependency_review.main(self.args), 1)
        text = self.output.read_text(encoding='utf-8')
        self.assertIn('| `example:lib` | `1` | — | `2` |', text)
        self.assertRegex(text, r'Tomcat .* / 1 / 0 / 0 \| 통과 → 미통과')
        self.assertNotIn('private', text)

    def test_same_coordinate_hash_change_requires_review_even_when_every_test_passes(self):
        self.write_run(self.after, digest='c' * 64)
        text, ok = dependency_review.report(self.before, self.after, self.line)
        self.assertFalse(ok)
        self.assertIn('같은 좌표의 SHA-256 불일치', text)
        self.assertIn('`example:lib@1` | SHA-256 해시 불일치', text)

    def test_matching_gradle_and_maven_cannot_mask_stale_sbom(self):
        for job in self.plan:
            if job.line == self.line:
                path = self.after / job.directory / 'parity.json'
                data = json.loads(path.read_text(encoding='utf-8'))
                data['example:lib:1'] = 'c' * 64
                path.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '기준 Maven과 검증 SBOM'):
            dependency_review.report(self.before, self.after, self.line)

    def test_missing_parity_and_stale_receipt_each_block_comparison(self):
        (self.after / 'line43-jdk17-gradle/parity.json').unlink()
        with self.assertRaisesRegex(ValueError, '변경 후: .*Maven·Gradle'):
            dependency_review.report(self.before, self.after, self.line)
        path = self.before / 'sbom/verification-resolved-4.3.2.cdx.json'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, '변경 전: .*영수증'):
            dependency_review.report(self.before, self.after, self.line)

    def test_wrong_line_xml_cannot_be_counted_as_a_test_failure(self):
        path = next((self.after / 'sample-line43').glob('TEST-*.xml'))
        tree = ET.parse(path)
        tree.find("properties/property[@name='egov.line']").set('value', '5.1.0-Beta-2')
        ET.SubElement(tree.find('testcase'), 'skipped')
        tree.getroot().set('skipped', '1')
        tree.write(path)
        with self.assertRaisesRegex(ValueError, '변경 후: sample-line43'):
            dependency_review.report(self.before, self.after, self.line)

    def test_input_alias_and_output_inside_run_are_refused(self):
        alias = self.after.parent / 'alias'
        alias.symlink_to(self.before, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '분리된'):
            dependency_review.report(self.before, alias, self.line)
        original = self.before / 'summary.md'
        original.write_bytes(b'original')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            dependency_review.main([*self.args[:-1], str(original)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(original.read_bytes(), b'original')
