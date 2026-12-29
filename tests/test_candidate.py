import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import candidate, catalog, classpath_parity, matrix, phase2, provenance, sbom, verification_summary


class CandidateTests(unittest.TestCase):
    def setUp(self):
        scratch = catalog.ROOT / 'build/phase7/30'
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'private-run'
        self.source.mkdir()
        self.output = self.source.parent / 'candidate.md'
        self.runs = classpath_parity.plan()

    def xml(self, run, directory, project, source_set='test'):
        path = self.source / directory
        path.mkdir(exist_ok=True)
        for suite, methods in verification_summary.inventory(project, source_set).items():
            name = matrix.PACKAGE + suite
            root = ET.Element('testsuite', name=name, tests=str(len(methods)), errors='0', failures='0', skipped='0')
            if run.tool == 'Maven':
                props = ET.SubElement(root, 'properties')
                ET.SubElement(props, 'property', name='java.version', value=run.test_jdk)
                ET.SubElement(props, 'property', name='egov.line', value=run.line)
            elif suite == 'FrameworkTest':
                ET.SubElement(root, 'system-out').text = f'EGOV_TEST_RUNTIME {run.line} {run.test_jdk}'
            for method in methods:
                ET.SubElement(root, 'testcase', name=method, classname=name)
            ET.ElementTree(root).write(path / f'TEST-{suite}.xml')

    def complete_run(self):
        folder = self.source / 'sbom'
        folder.mkdir()
        _, pins, jars = provenance.check(catalog.ROOT)
        project = verification_summary.PROJECT
        for run in self.runs:
            self.xml(run, run.directory, project)
            key = next(k for k in pins if k[1] == 'spring-core' and phase2.CURRENT[run.line] in pins[k])
            data = {':'.join(key): jars[key]['sha256'], run.servlet_api: 'a' * 64}
            (self.source / run.directory / 'parity.json').write_text(json.dumps(data), encoding='utf-8')
            if run.scope == 'baseline':
                for module in ('tomcat', 'database', 'sample'):
                    self.xml(run, f'{module}-{run.profile}', project / module,
                             run.profile if module == 'sample' else 'test')
                components = [dict(sbom.library(*gav.split(':')), hashes=sbom.hashes(digest))
                              for gav, digest in data.items()]
                doc = sbom.document(run.line, 'verification-resolved', 'build', {}, components)
                path = folder / f'verification-resolved-{run.line}.cdx.json'
                path.write_bytes(provenance.encode(doc))
                receipt = provenance.receipt(catalog.ROOT, run.line, path)
                (folder / f'receipt-{run.line}.json').write_bytes(provenance.encode(receipt))

    def test_green_verification_cannot_approve_a_substituted_build_or_a_patch(self):
        self.complete_run()
        args = ['--input', str(self.source), '--output', str(self.output)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(candidate.main(args), 0)
            text = self.output.read_text(encoding='utf-8')
            self.output.unlink()
            self.assertEqual(candidate.main([*args, '--strict']), 1)
        self.assertEqual(self.output.read_text(encoding='utf-8'), text)
        self.assertEqual(text.count('기준 Maven ↔ 검증 SBOM: 일치'), 2)
        self.assertIn('4.3.2 · 보류', text)
        self.assertIn('FieldChecks', text)
        self.assertIn('5.1.0-Beta-2 · 보류', text)
        self.assertEqual(text.count('수정·재배포 승인 근거 없음'), 2)
        self.assertEqual(text.count('이식 패치와 독립 검토 승인 없음'), 2)
        self.assertNotIn('private-run', text)

    def test_identical_dependency_change_in_both_tools_does_not_match_an_old_sbom(self):
        self.complete_run()
        for run in self.runs:
            if run.line == '4.3.2':
                path = self.source / run.directory / 'parity.json'
                data = json.loads(path.read_text())
                data[run.servlet_api] = 'b' * 64
                path.write_text(json.dumps(data), encoding='utf-8')
        text, complete = candidate.report(self.source)
        self.assertFalse(complete)
        self.assertIn('Maven·Gradle 시험 JAR: 일치', text)
        old, new = text.split('## 5.1.0-Beta-2')
        self.assertIn('기준 Maven ↔ 검증 SBOM: 불일치', old)
        self.assertIn('기준 Maven ↔ 검증 SBOM: 일치', new)

    def test_stale_summary_cannot_mask_missing_tomcat_xml_or_gradle_receipt(self):
        self.complete_run()
        (self.source / 'summary.md').write_text('private stale success', encoding='utf-8')
        next((self.source / 'tomcat-line43').glob('TEST-*.xml')).unlink()
        run = next(run for run in self.runs if run.scope == 'exploratory' and run.line == '5.1.0-Beta-2')
        (self.source / run.directory / 'parity.json').unlink()
        text, complete = candidate.report(self.source)
        self.assertFalse(complete)
        self.assertIn('XML 누락', text)
        self.assertIn(f'`{run.directory}`: 입력 누락', text)
        self.assertNotIn('private', text)
        self.assertNotIn('기준 Maven ↔ 검증 SBOM: 일치', text)

    def test_same_advisory_may_be_reviewed_deferred_or_pending_per_line(self):
        _, current, _ = catalog.load()
        row = next(r for r in catalog.select(current, 'core', '4.3.2') if r['decision_51'] == catalog.CANDIDATE)
        decisions = {(row['cve'], '4.3.2'): {'state': 'reviewed'}}
        product = row['project']
        self.assertEqual(candidate.review_counts([row], decisions, '4.3.2')[product], {'reviewed': 1})
        self.assertEqual(candidate.review_counts([row], decisions, '5.1.0-Beta-2')[product], {'pending': 1})
        decisions[row['cve'], '5.1.0-Beta-2'] = {'state': 'deferred'}
        self.assertEqual(candidate.review_counts([row], decisions, '5.1.0-Beta-2')[product], {'deferred': 1})

    def test_output_cannot_replace_input_or_follow_an_alias(self):
        original = self.source / 'summary.md'
        original.write_text('original', encoding='utf-8')
        self.output.symlink_to(original)
        for target in (original, self.output, self.source.parent / 'wrong.csv'):
            with self.subTest(target=target), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                candidate.main(['--input', str(self.source), '--output', str(target)])
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(original.read_text(encoding='utf-8'), 'original')
