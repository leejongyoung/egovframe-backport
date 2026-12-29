import hashlib
import os
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from tests import test_verification_summary
from tools import compatibility_archive as archive, sbom_history, verification_summary


class CompatibilityArchiveTests(unittest.TestCase):
    def setUp(self):
        fixture = test_verification_summary.VerificationSummaryTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.source = fixture.source
        self.history = self.source / 'history'

    def test_transport_strips_private_text_without_hiding_skips_or_duplicate_runtime(self):
        maven = self.source / 'line43-jdk8-maven/results'
        gradle = self.source / 'line51-jdk25-gradle/results'
        xml = maven / 'TEST-FrameworkTest.xml'
        tree = ET.parse(xml)
        tree.getroot().set('skipped', '1')
        ET.SubElement(tree.find('testcase'), 'skipped', message='privateReason').text = 'privateTrace'
        ET.SubElement(tree.find('testcase'), 'system-err').text = 'privateError'
        tree.write(xml)
        xml = gradle / 'TEST-FrameworkTest.xml'
        tree = ET.parse(xml)
        ET.SubElement(tree.getroot(), 'system-out').text = tree.find('system-out').text
        tree.write(xml)
        before, ok = verification_summary.report(self.source)
        self.assertFalse(ok)
        for folder in (maven, gradle):
            raw = folder.rename(self.source / folder.parent.name.replace('line', 'raw'))
            archive.reports(raw, folder)
            for path in folder.iterdir():
                text = path.read_text(encoding='utf-8')
                for secret in ('privateHost', 'privateLog', 'privateReason', 'privateTrace',
                               'privateError', str(self.source)):
                    self.assertNotIn(secret, text)
        after, ok = verification_summary.report(self.source)
        self.assertFalse(ok)
        self.assertEqual(after, before)
        self.assertEqual(after.count('| 미통과:'), 2)

    def test_stale_green_report_cannot_retain_missing_tests_or_mismatched_receipts(self):
        green, passed = verification_summary.report(self.source)
        self.assertTrue(passed)
        (self.source / 'summary.md').write_text(green, encoding='utf-8')
        test = next((self.source / 'sample-line51').rglob('TEST-*.xml'))
        test.rename(self.source / 'removed.xml')
        with self.assertRaisesRegex(ValueError, '미통과'):
            archive.archive(self.source, self.history)
        (self.source / 'removed.xml').rename(test)
        (self.source / 'sbom/receipt-4.3.2.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, '미통과'):
            archive.archive(self.source, self.history)
        self.assertFalse(self.history.exists())

    def test_dated_attempts_preserve_only_linked_verified_files(self):
        for name in ('summary.md', 'debug.log', 'sbom/private.json', 'sbom/sample.war'):
            (self.source / name).write_text('private inputs')
        metadata = dict(GITHUB_EVENT_NAME='schedule', GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1',
                        GITHUB_SHA='a' * 40, GITHUB_REPOSITORY='example/project')
        with patch.dict(os.environ, metadata):
            first = archive.archive(self.source, self.history, actions=True)
            os.environ['GITHUB_RUN_ATTEMPT'] = '2'
            second = archive.archive(self.source, self.history, actions=True)
            os.environ['GITHUB_EVENT_NAME'] = 'pull_request'
            with self.assertRaisesRegex(ValueError, '예약 실행'):
                archive.archive(self.source, self.history, actions=True)
        self.assertRegex(first.name, r'^compatibility-\d{4}-\d{2}-\d{2}-123-1$')
        self.assertNotEqual(first, second)
        point = sbom_history.identify(self.source / 'sbom')
        for attempt, folder in enumerate((first, second), 1):
            expected = {'summary.md', 'provenance.md', *(f for pair in sbom_history.FILES.values() for f in pair)}
            self.assertEqual({p.name for p in folder.iterdir()}, expected | {'SHA256SUMS'})
            checksums = (folder / 'SHA256SUMS').read_text().splitlines()
            for name in expected:
                raw = (folder / name).read_bytes()
                self.assertNotIn(b'private', raw)
                self.assertIn(f'{hashlib.sha256(raw).hexdigest()}  {name}', checksums)
            record = (folder / 'provenance.md').read_text(encoding='utf-8')
            self.assertIn(f'https://github.com/example/project/actions/runs/123/attempts/{attempt}', record)
            self.assertIn('https://github.com/example/project/commit/' + 'a' * 40, record)
            self.assertIn(point, record)
            self.assertEqual(sbom_history.snapshot(folder, self.source / 'restored'), point)
