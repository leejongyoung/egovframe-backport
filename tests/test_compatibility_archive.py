import hashlib
import os
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from tests import test_verification_summary
from tools import compatibility_archive as archive, sbom_history, spdx, verification_summary


def digest(folder):
    return hashlib.sha256((folder / 'SHA256SUMS').read_bytes()).hexdigest()


def relist(folder):
    manifest = folder / 'SHA256SUMS'
    manifest.write_bytes(archive.checksums(folder, {p.name for p in folder.iterdir() if p != manifest}))
    return digest(folder)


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
        point = sbom_history.identify(self.source / 'sbom')
        report = self.source / 'verification-reports/snapshot.md'
        report.parent.mkdir()
        report.write_text(f"검증 커밋 `{'a' * 40}` · SBOM 시점 `{point}`\n", encoding='utf-8')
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
        for attempt, folder in enumerate((first, second), 1):
            expected = {'summary.md', 'provenance.md', *spdx.FILES.values(),
                        *(f for pair in sbom_history.FILES.values() for f in pair)}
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
            self.assertEqual(archive.verify(folder, digest(folder), name=folder.name, commit='a' * 40), point)
            with self.assertRaisesRegex(ValueError, '검증 커밋'):
                archive.verify(folder, digest(folder), commit='b' * 40)
        with self.assertRaisesRegex(ValueError, '이름'):
            archive.verify(first, digest(first), name=second.name)

    def test_offline_copy_requires_a_separate_digest_and_exact_manifest(self):
        saved = archive.archive(self.source, self.history)
        pin = digest(saved)
        folder = saved.rename(self.source / 'downloaded')
        point = sbom_history.identify(self.source / 'sbom')
        self.assertEqual(archive.verify(folder, pin, name=saved.name), point)
        with self.assertRaisesRegex(ValueError, '로컬'):
            archive.verify(folder, pin, commit='a' * 40)
        manifest = folder / 'SHA256SUMS'
        raw = manifest.read_bytes()
        manifest.write_bytes(hashlib.sha256(b'other').hexdigest().encode() + raw[64:])
        with self.assertRaisesRegex(ValueError, '외부'):
            archive.verify(folder, pin)
        lines = raw.splitlines(keepends=True)
        for invalid in (raw + lines[0], raw.replace(b'  summary.md', b'  ../side.md'),
                        b''.join(lines[1:]), b''.join(reversed(lines))):
            manifest.write_bytes(invalid)
            with self.assertRaises(ValueError):
                archive.verify(folder, pin)
            with self.assertRaisesRegex(ValueError, '목록'):
                archive.verify(folder, digest(folder))
        manifest.write_bytes(raw)
        (folder / 'summary.md').write_bytes(b'')
        with self.assertRaisesRegex(ValueError, '해시'):
            archive.verify(folder, pin)

    def test_extra_entries_and_linked_payload_are_not_portable_files(self):
        folder = archive.archive(self.source, self.history)
        pin = digest(folder)
        extra = folder / '.extra'
        extra.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, '예상하지 않은'):
            archive.verify(folder, pin)
        extra.unlink()
        extra.mkdir()
        with self.assertRaisesRegex(ValueError, '일반 파일'):
            archive.verify(folder, pin)
        extra.rmdir()
        path = folder / 'receipt-4.3.2.json'
        path.unlink()
        path.symlink_to(self.source / 'sbom' / path.name)
        with self.assertRaisesRegex(ValueError, '일반 파일'):
            archive.verify(folder, pin)

    def test_even_a_new_manifest_cannot_bind_stale_evidence(self):
        folder = archive.archive(self.source, self.history)
        point = sbom_history.identify(folder)
        for filename, before, after, message in (
                ('provenance.md', point, 'c' * 64, '시점'),
                ('summary.md', '| 4.3.2 | 1 | 0 |', '| 4.3.2 | 2 | 0 |', '요약'),
                ('receipt-4.3.2.json', '4.3.2', '4.3.1', '영수증'),
                (spdx.FILES['4.3.2'], point, 'd' * 64, 'SPDX')):
            path = folder / filename
            raw = path.read_text(encoding='utf-8')
            path.write_text(raw.replace(before, after), encoding='utf-8', newline='\n')
            with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, message):
                archive.verify(folder, relist(folder))
            path.write_text(raw, encoding='utf-8', newline='\n')

    def test_partial_spdx_or_downgrade_fails_but_original_six_file_manifest_still_works(self):
        folder = archive.archive(self.source, self.history)
        for name in spdx.FILES.values():
            (folder / name).unlink()
            with self.assertRaises(ValueError):
                archive.verify(folder, relist(folder))
        record = folder / 'provenance.md'
        old = record.read_bytes().partition('\n보관본: '.encode())[0]
        record.write_bytes(old)
        pin = relist(folder)
        self.assertEqual(archive.verify(folder, pin), sbom_history.identify(folder))
        self.assertEqual(record.read_bytes(), old)
        (folder / 'receipt-4.3.2.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, '영수증'):
            archive.verify(folder, relist(folder))

    def test_other_runs_snapshot_is_not_accepted_for_a_scheduled_archive(self):
        report = self.source / 'verification-reports/snapshot.md'
        report.parent.mkdir()
        point = sbom_history.identify(self.source / 'sbom')
        metadata = dict(GITHUB_EVENT_NAME='schedule', GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1',
                        GITHUB_SHA='a' * 40, GITHUB_REPOSITORY='example/project')
        with patch.dict(os.environ, metadata):
            with self.assertRaisesRegex(ValueError, '보고서'):
                archive.archive(self.source, self.history, actions=True)
            for commit, snapshot in [('a' * 40, 'c' * 64), ('b' * 40, point)]:
                report.write_text(f'검증 커밋 `{commit}` · SBOM 시점 `{snapshot}`\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, '보고서'):
                    archive.archive(self.source, self.history, actions=True)
        self.assertFalse(self.history.exists())
