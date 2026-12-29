import csv
import hashlib
import io
import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

from tools import briefs, catalog, notice_drift, provenance, publication, review_packet, reviews, submission


class Page(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.links = set()
        self.text = []
        self.feed(page.decode())
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.add(dict(attrs)['href'])

    def handle_data(self, data):
        self.text.append(data)


class ApprovalScopeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ('advisories', 'history', 'artifacts', 'upstream', 'compatibility'):
            (self.root / name).symlink_to(catalog.ROOT / name, target_is_directory=True)
        (self.root / 'reviews').mkdir()
        for name in reviews.PRODUCTS.values():
            path = f'reviews/{name}.csv'
            (self.root / path).symlink_to(catalog.ROOT / path)
        with (self.root / reviews.HISTORY).open('w', newline='') as stream:
            csv.writer(stream).writerow(reviews.EVENT_FIELDS)
        _, current, _ = catalog.load(self.root)
        self.notes = reviews.load_reviews(current, self.root)
        self.line, self.other = catalog.LINES
        self.unit = next(key for key in self.notes if key[1] == self.line and (key[0], self.other) in self.notes)
        row = next(row for row in current if row['cve'] == self.unit[0])
        self.project = row['project']
        suffix = catalog.LINES[self.line]
        self.gav = f"{row[f'modules_{suffix}'].split(', ')[0]}:{row[f'version_{suffix}']}"
        self.decision('원문 확인')
        decisions = reviews.load_decisions(self.notes, self.root)
        self.digest = reviews.revisions(current, self.notes, decisions, self.root)[self.unit]

    def decision(self, reason):
        with (self.root / 'reviews/decisions.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(reviews.DECISION_FIELDS)
            writer.writerow((*self.unit, 'reviewed', reason, self.notes[self.unit]['advisory']))

    def test_reference_and_owner_do_not_approve_either_family_or_release(self):
        reviews.record(self.root, self.unit, 'reviewed', self.digest, 'owner', '1', '문서 대조')
        owner = review_packet.approval_scope(self.root)['families'][self.line][self.project]
        self.assertEqual((owner['recorded_references'], owner['independent_reviews']), (1, 0))
        reviews.record(self.root, self.unit, 'approved', self.digest, 'reader', '1', '독립 대조')
        result = review_packet.approval_scope(self.root)
        group = result['families'][self.line][self.project]
        self.assertEqual(group['independent_reviews'], 1)
        self.assertEqual(group['packages'][self.gav]['independent_reviews'], 1)
        self.assertEqual(result['families'][self.other][self.project]['independent_reviews'], 0)
        self.assertEqual((result['signed_release_decision'], result['release']), ('not-verified', 'HOLD'))

    def test_changed_decision_invalidates_coordinate_coverage(self):
        reviews.record(self.root, self.unit, 'reviewed', self.digest, 'owner', '1', '문서 대조')
        reviews.record(self.root, self.unit, 'approved', self.digest, 'reader', '1', '독립 대조')
        self.decision('다른 판단 근거')
        group = review_packet.approval_scope(self.root)['families'][self.line][self.project]
        self.assertEqual(group['history_problems'], 1)
        self.assertEqual(group['packages'][self.gav]['independent_reviews'], 0)


class ReviewPacketTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in (*submission.DRAFTS, *publication.SEPARATE, provenance.LOCK,
                     *provenance.LEDGERS, *notice_drift.LEDGERS.values()):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((catalog.ROOT / name).read_bytes())
        self.archive = self.root / 'build/submission.zip'
        self.output = self.root / 'build/handoff.zip'
        self.pdf = self.root / 'build/report.pdf'
        self.record = self.pdf.with_suffix('.pdf.json')
        submission.export(self.archive, self.root)

    def prepare(self):
        # 압축 단위 시험의 바이트 경계만 구성한다. PDF 인쇄·내용 확인은 실제 브라우저에서 별도로 한다.
        data = b'%PDF-1.4\n%%EOF\n'
        self.pdf.write_bytes(data)
        self.record.write_bytes(review_packet.receipt(review_packet.report(self.root), data))

    def pack(self):
        review_packet.pack(self.archive, self.pdf, output=self.output, root=self.root)

    def verify(self):
        review_packet.pack(self.archive, self.pdf, verify=self.output, root=self.root)

    def test_report_pairs_digests_and_public_links_without_local_context(self):
        raw = review_packet.report(self.root)
        page = Page(raw)
        self.assertTrue({*briefs.EXAMPLE, *briefs.QUESTIONS, f'{briefs.ARTIFACT}.jar'} <= page.links)
        self.assertIn(briefs.GAV, ''.join(page.text))
        for url in page.links:
            self.assertTrue(url.startswith((briefs.RUNTIME + '/', 'https://raw.githubusercontent.com/eGovFramework/',
                                            'https://github.com/eGovFramework/egovframe-web-sample/',
                                            'https://maven.egovframe.go.kr/maven/', 'https://spring.io/security/',
                                            *notice_drift.URLS.values())), url)
        self.assertNotRegex(raw.decode(), r'file:|/Users/|localhost|egovframe-backport|egov\.3|\b(?:reviews|contribution|build)/|\.csv\b')
        self.assertNotIn(str(self.root).encode(), raw)
        for digest in ('e183b8fb7f70c0f74bd93e85c30401c7237053503c88d681f1301ecc6fd6d068',
                       '9cc5a6646ba8d25bdf2f96c85e21c9c59cc5d7ebe0ac8a52ec912412f98bbc76'):
            self.assertIn(digest, ''.join(page.text))

    def test_report_stops_on_updated_faq_or_damaged_source_ledger(self):
        faq = self.root / notice_drift.LEDGERS['faq']
        original = faq.read_bytes()
        faq.write_bytes(b''.join(line for line in original.splitlines(True)
                                 if not (line.startswith(b'5.1.0-Beta-2,') and b'CVE-2026-40984' in line)))
        with self.assertRaisesRegex(ValueError, 'FAQ'):
            review_packet.report(self.root)
        faq.write_bytes(original)
        with (self.root / 'upstream/sources.csv').open('ab') as stream:
            stream.write(b'\n')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            review_packet.report(self.root)

    def test_only_the_three_declared_inputs_and_manifest_are_handed_off(self):
        self.prepare()
        archive = self.archive.read_bytes()
        (self.root / 'contribution/private.log').write_text('private notes', encoding='utf-8')
        self.pack()
        self.verify()
        first = self.output.read_bytes()
        self.assertNotIn(str(self.root).encode(), first)
        self.assertNotIn(b'private notes', first)
        self.assertEqual(self.archive.read_bytes(), archive)
        with ZipFile(self.output) as bundle:
            manifest = json.loads(bundle.read('manifest.json'))
            files = {'submission.zip': archive, 'readme-pr.md': (self.root / publication.PR).read_bytes(),
                     'center-technical.pdf': self.pdf.read_bytes()}
            self.assertCountEqual(bundle.namelist(), [*files, 'manifest.json'])
            self.assertEqual(manifest['files'].keys(), files.keys())
            for name, content in files.items():
                item = manifest['files'][name]
                self.assertEqual(bundle.read(name), content)
                self.assertEqual(item['sha256'], hashlib.sha256(content).hexdigest())
                self.assertEqual(item['bytes'], len(content))
                self.assertTrue(item['role'])
        self.pack()
        self.assertEqual(self.output.read_bytes(), first)

    def test_rewritten_pdf_and_manifest_or_trailing_data_cannot_pass(self):
        self.prepare()
        self.pack()
        original = self.output.read_bytes()
        with ZipFile(io.BytesIO(original)) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        files['center-technical.pdf'] = b'%PDF-1.4\nchanged\n%%EOF\n'
        manifest = json.loads(files['manifest.json'])
        manifest['files']['center-technical.pdf'].update(provenance.fingerprint(files['center-technical.pdf']))
        files['manifest.json'] = provenance.encode(manifest)
        with ZipFile(self.output, 'w') as archive:
            for name, data in files.items():
                archive.writestr(submission.member(name), data)
        with self.assertRaisesRegex(ValueError, '전체 바이트'):
            self.verify()
        self.output.write_bytes(original + b'notes')
        with self.assertRaisesRegex(ValueError, '전체 바이트'):
            self.verify()

    def test_different_report_or_receipt_cannot_be_substituted(self):
        self.prepare()
        self.pack()
        original = self.output.read_bytes()
        self.pdf.write_bytes(b'%PDF-1.4\nanother report\n%%EOF\n')
        with self.assertRaisesRegex(ValueError, '인쇄 기록'):
            self.pack()
        self.record.write_bytes(review_packet.receipt(b'old page', self.pdf.read_bytes()))
        with self.assertRaisesRegex(ValueError, '인쇄 기록'):
            self.verify()
        self.assertEqual(self.output.read_bytes(), original)

    def test_rejects_extra_inner_file_and_unreviewed_pr_even_when_prose_is_public(self):
        self.prepare()
        with ZipFile(self.archive, 'a') as archive:
            archive.writestr('readme-pr.md', b'other draft')
        with self.assertRaisesRegex(ValueError, 'ZIP'):
            self.pack()
        submission.export(self.archive, self.root)
        with (self.root / publication.PR).open('ab') as stream:
            stream.write(b'\nNew prose\n')
        with self.assertRaisesRegex(ValueError, 'PR'):
            self.pack()
        self.assertFalse(self.output.exists())

    def test_protects_original_zip_and_rejects_linked_inputs_and_output_escapes(self):
        self.prepare()
        for target in (self.archive, self.root / 'outside.zip'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                review_packet.pack(self.archive, self.pdf, output=target, root=self.root)
        submission.verify(self.archive, self.root)
        self.output.symlink_to(self.archive)
        with self.assertRaises(ValueError):
            self.pack()
        self.output.unlink()
        for path in (self.pdf, self.record):
            other = path.rename(self.root / path.name)
            path.symlink_to(other)
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.pack()
            path.unlink()
            other.rename(path)
