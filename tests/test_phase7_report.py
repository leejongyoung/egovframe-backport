import csv
import io
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools import catalog, document_reviews, matrix, phase7_report, reviews, submission, verification_summary


class Phase7ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.run = self.root / 'build/verification/run-private'
        self.run.mkdir(parents=True)
        self.out = self.root / 'build/phase7/report.md'
        for name in ('compatibility/runtime.csv', 'compatibility/bom.csv', 'history/official.csv',
                     'advisories/egov.3.csv', 'advisories/prior.csv',
                     *(f'reviews/{product}.csv' for product in reviews.PRODUCTS.values()),
                     *submission.DRAFTS, *document_reviews.SEPARATE):
            target = self.root / name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(catalog.ROOT / name, target)
        self.decisions = self.root / 'reviews/decisions.csv'
        self.ledger = self.root / document_reviews.LEDGER
        for file, fields in ((self.decisions, reviews.DECISION_FIELDS), (self.ledger, document_reviews.FIELDS)):
            with file.open('w', encoding='utf-8', newline='') as stream:
                csv.writer(stream).writerow(fields)

    def generate(self, output=None):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return phase7_report.main(['--input', str(self.run), '--output', str(output or self.out)], self.root)

    def approve_fixture(self, name):
        digest = document_reviews.digest(self.root, name)
        document_reviews.record(self.root, name, 'approved', digest, 'private-reviewer', 'private-reason')

    def test_saved_success_cannot_replace_missing_xml_or_receipts(self):
        (self.run / 'summary.md').write_text('통과 · untrusted-summary', encoding='utf-8')
        target = self.run / 'sample-line43'
        target.mkdir()
        suites = verification_summary.inventory(verification_summary.PROJECT / 'sample', 'line43')
        for suite, methods in suites.items():
            name = matrix.PACKAGE + suite
            xml = ET.Element('testsuite', name=name, tests=str(len(methods)), failures='0', errors='0', skipped='0')
            props = ET.SubElement(xml, 'properties')
            for key, value in [('egov.line', '4.3.2'), ('java.version', '1.8.0_514')]:
                ET.SubElement(props, 'property', name=key, value=value)
            for method in methods:
                ET.SubElement(xml, 'testcase', name=method, classname=name)
            ET.SubElement(xml, 'system-out').text = 'private-run-log'
            ET.ElementTree(xml).write(target / f'TEST-{suite}.xml')
        self.assertEqual(self.generate(), 1)
        text = self.out.read_text(encoding='utf-8')
        self.assertIn('지정 실행 미통과', text)
        self.assertRegex(text, r'공식 예제 일부 \| 4\.3\.2 .*\| 통과 \|')
        self.assertRegex(text, r'공식 예제 일부 \| 5\.1\.0-Beta-2 .*\| 미통과:')
        self.assertIn('빌드 영수증 0/', text)
        for private in ('untrusted-summary', 'private-run-log', str(self.run)):
            self.assertNotIn(private, text)

    def test_same_advisory_with_two_decisions_only_closes_reviewed_line(self):
        _, current, _ = catalog.load(self.root)
        notes = reviews.load_reviews(current, self.root)
        first, second = catalog.LINES
        cve = next(cve for cve, line in notes if line == first and (cve, second) in notes)
        with self.decisions.open('a', encoding='utf-8', newline='') as stream:
            for line, state in ((first, 'reviewed'), (second, 'needs-confirmation')):
                csv.writer(stream).writerow([cve, line, state, 'private-reason', notes[cve, line]['advisory']])
        text, _ = phase7_report.report(self.run, self.root)
        self.assertIn(f'공개 권고 {len({key[0] for key in notes})}건 · 계열별 문서 검토 1/{len(notes)}건', text)
        for line, statuses in ((first, '0 | 0 | 0 | 1'), (second, '0 | 1 | 0 | 0')):
            units = sum(key[1] == line for key in notes)
            self.assertIn(f'| {line} | {units} | {units - 1} | {statuses} |', text)
        self.assertNotIn('private-reason', text)

    def test_revised_pr_loses_approval_while_patch_keeps_its_own(self):
        patch = 'contribution/runtime-readme.patch'
        pr = document_reviews.PR
        for name in (pr, patch):
            self.approve_fixture(name)
        (self.root / pr).write_text('검토 뒤 바뀐 본문', encoding='utf-8')
        before = self.ledger.read_bytes()
        text, _ = phase7_report.report(self.run, self.root)
        self.assertIn('내부 문안 동의 1/', text)
        self.assertIn(f'`{pr}` | pending · 원문 변경, 재검토 | `{document_reviews.digest(self.root, pr)}`', text)
        self.assertIn(f'`{patch}` | approved |', text)
        self.assertNotIn('private-reviewer', text)
        self.assertNotIn('private-reason', text)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_all_internal_consents_do_not_authorize_external_release(self):
        names = (*submission.DRAFTS, *document_reviews.SEPARATE)
        for name in names:
            self.approve_fixture(name)
        text, _ = phase7_report.report(self.run, self.root)
        self.assertIn(f'내부 문안 동의 {len(names)}/{len(names)}건', text)
        self.assertIn('외부 제출은 보류', text)

    def test_broken_review_chain_cannot_replace_previous_report(self):
        self.approve_fixture(document_reviews.LETTER)
        self.ledger.write_bytes(self.ledger.read_bytes().replace(b'private-reason', b'changed'))
        self.out.parent.mkdir()
        self.out.write_bytes(b'previous')
        with self.assertRaises(SystemExit) as failure:
            self.generate()
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(self.out.read_bytes(), b'previous')

    def test_output_must_not_replace_input_summary(self):
        summary = self.run / 'summary.md'
        summary.write_bytes(b'original')
        with self.assertRaises(SystemExit) as failure:
            self.generate(summary)
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(summary.read_bytes(), b'original')
