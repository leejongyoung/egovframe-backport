import csv
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import catalog, submission


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / 'contribution'
        self.folder.mkdir()
        self.drafts = {}
        for filename in ('issue-503.md', 'issue-505.md', 'brief.ko.md', 'brief.en.md', 'runtime-readme.patch'):
            name = 'contribution/' + filename
            self.drafts[name] = (catalog.ROOT / name).read_bytes()
            (self.root / name).write_bytes(self.drafts[name])
        self.output = self.root / 'build/phase4/submission.zip'

    def test_only_public_drafts_and_checksums_independent_of_local_metadata(self):
        (self.folder / 'private.log').write_bytes(b'private-log')
        (self.folder / 'sources.jar').write_bytes(b'not for distribution')
        submission.export(self.output, self.root)
        original = self.output.read_bytes()
        with ZipFile(self.output) as archive:
            self.assertCountEqual(archive.namelist(), [*self.drafts, 'SHA256SUMS'])
            checksums = []
            for name, data in self.drafts.items():
                self.assertEqual(archive.read(name), data)
                self.assertNotRegex(data.decode('utf-8'),
                                    r'(?i)egovframe-backport|비공개|/Users/|(?<![\w.])/home/|file:|localhost|'
                                    r'\b(private|internal|password|secret|token)\b|\]\((?!https://)')
                checksums.append(f'{hashlib.sha256(data).hexdigest()}  {name}')
                os.utime(self.root / name, (946684800, 946684800))
                (self.root / name).chmod(0o600)
            self.assertCountEqual(archive.read('SHA256SUMS').decode('ascii').splitlines(), checksums)
        submission.export(self.output, self.root)
        self.assertEqual(self.output.read_bytes(), original)
        self.assertEqual(submission.verify(self.output, self.root), hashlib.sha256(original).hexdigest())

    def test_exact_action_target_path_and_latest_package_only(self):
        draft = self.folder / 'issue-503.md'
        other = self.folder / 'same.md'
        other.write_bytes(draft.read_bytes())
        digest = hashlib.sha256(draft.read_bytes()).hexdigest()
        record = self.root / 'private.csv'
        for action in submission.ACTIONS:
            with self.subTest(action=action):
                with record.open('w', newline='') as stream:
                    writer = csv.writer(stream)
                    writer.writerow(submission.DECISION_FIELDS)
                    writer.writerow(['2026-01-01T00:00:00.000000Z', action, 'A', draft, digest,
                                     'approved', 'test', 'test'])
                self.assertEqual(submission.check_scope(draft, action, 'A', record), digest)
                for different in set(submission.ACTIONS) - {action}:
                    with self.assertRaises(ValueError):
                        submission.check_scope(draft, different, 'A', record)
                with self.assertRaises(ValueError):
                    submission.check_scope(draft, action, 'B', record)
                with self.assertRaises(ValueError):
                    submission.check_scope(other, action, 'A', record)
                with self.assertRaises(ValueError):
                    submission.check_scope(draft, action, 'A')
                draft.write_bytes(other.read_bytes() + b'\n')
                with self.assertRaises(ValueError):
                    submission.check_scope(draft, action, 'A', record)
                draft.write_bytes(other.read_bytes())
                with record.open('a', newline='') as stream:
                    csv.writer(stream).writerow(['2026-01-02T00:00:00.000000Z', action, 'A', draft, digest,
                                                 'revoked', 'test', 'test'])
                with self.assertRaises(ValueError):
                    submission.check_scope(draft, action, 'A', record)

    def test_verified_package_is_not_an_inquiry_or_a_decision(self):
        digest = submission.export(self.output, self.root)
        self.assertEqual(digest, hashlib.sha256(self.output.read_bytes()).hexdigest())
        with self.assertRaisesRegex(ValueError, '문안'):
            submission.check_scope(self.output, 'send-inquiry', 'A')
        for action in ('adopt-candidate', 'release'):
            with self.assertRaisesRegex(ValueError, digest):
                submission.check_scope(self.output, action, 'A')

    def test_unpinned_edits_fail_both_operations_without_replacing_previous_zip(self):
        submission.export(self.output, self.root)
        original = self.output.read_bytes()
        for name, data in self.drafts.items():
            for extra in (b'\n<!-- private-log -->', b'\n'):
                with self.subTest(name=name, extra=extra):
                    (self.root / name).write_bytes(data + extra)
                    for operation in (submission.export, submission.verify):
                        with self.assertRaisesRegex(ValueError, 'SHA-256'):
                            operation(self.output, self.root)
                    self.assertEqual(self.output.read_bytes(), original)
                    (self.root / name).write_bytes(data)

    def test_matching_forged_manifest_does_not_authenticate_altered_draft(self):
        submission.export(self.output, self.root)
        changed = 'contribution/issue-503.md'
        with ZipFile(self.output) as archive:
            entries = archive.infolist()
            contents = {info.filename: archive.read(info) for info in entries}
        old = hashlib.sha256(contents[changed]).hexdigest().encode()
        contents[changed] += b'\n'
        new = hashlib.sha256(contents[changed]).hexdigest().encode()
        contents['SHA256SUMS'] = contents['SHA256SUMS'].replace(old, new)
        with ZipFile(self.output, 'w') as archive:
            for info in entries:
                archive.writestr(info, contents[info.filename])
        with self.assertRaisesRegex(ValueError, 'ZIP 불일치'):
            submission.verify(self.output, self.root)

    def test_unlisted_paths_and_trailing_bytes_rejected_without_extraction(self):
        submission.export(self.output, self.root)
        original = self.output.read_bytes()
        with ZipFile(self.output, 'a') as archive:
            archive.writestr('../extra.log', b'private-log')
        with self.assertRaisesRegex(ValueError, 'ZIP 불일치'):
            submission.verify(self.output, self.root)
        self.assertFalse((self.output.parent.parent / 'extra.log').exists())
        for corrupt in (original[:-1], original + b'private-log'):
            self.output.write_bytes(corrupt)
            with self.assertRaisesRegex(ValueError, 'ZIP 불일치'):
                submission.verify(self.output, self.root)

    def test_identical_input_through_a_link_and_output_escape_are_rejected(self):
        draft = self.folder / 'brief.en.md'
        draft.unlink()
        draft.symlink_to(catalog.ROOT / 'contribution/brief.en.md')
        with self.assertRaisesRegex(ValueError, '일반 파일'):
            submission.export(self.output, self.root)
        draft.unlink()
        draft.write_bytes(self.drafts['contribution/brief.en.md'])
        self.output.parent.mkdir(parents=True)
        link = self.output.parent / 'outside'
        link.symlink_to(self.folder, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'build/'):
            submission.export(link / 'submission.zip', self.root)
        self.assertFalse((self.folder / 'submission.zip').exists())
