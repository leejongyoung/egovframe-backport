import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import notice_audit as audit


class NoticeAuditTest(unittest.TestCase):
    def archive(self, raw, name='NOTICE', expected=None, version='1.2.3-egov.1'):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'module.jar'
            with ZipFile(path, 'w') as jar:
                jar.writestr(name, raw)
            pin = expected or hashlib.sha256(raw).hexdigest()
            return audit.entries(path, [('notice', name, pin)], version)

    def scan(self, files, version='1.2.3'):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'module.jar'
            with ZipFile(path, 'w') as jar:
                for name, raw in files.items():
                    jar.writestr(name, raw)
            return audit.public_archive(path, hashlib.sha256(path.read_bytes()).hexdigest(), version)

    def test_only_bom_and_line_endings_are_ignored(self):
        left = self.archive(b'\xef\xbb\xbfTitle\r\nCopyright (c) 2020 X\r\n')
        right = self.archive(b'Title\nCopyright (c) 2020 X\n', 'META-INF/NOTICE.txt')
        self.assertNotEqual(left['notice'][0]['raw_sha256'], right['notice'][0]['raw_sha256'])
        for kind in ('notice', 'copyright'):
            self.assertEqual(audit.compare(left[kind], right[kind]), 'equal')
            for line in ('Copyright (c) 2021 X', 'Copyright (c) 2020 x', 'Copyright (c) 2020  X'):
                changed = self.archive(f'Title\n{line}\n'.encode())
                self.assertEqual(audit.compare(left[kind], changed[kind]), 'conflict')

    def test_repeated_attribution_is_not_collapsed(self):
        line = '© 2020 X\n'.encode()
        one = self.archive(line)['copyright']
        two = self.archive(line * 2)['copyright']
        self.assertEqual(audit.compare(two, one), 'binary-extra')
        self.assertEqual(audit.compare(one, two), 'sources-extra')
        self.assertEqual(audit.compare([], one), 'sources-only')
        self.assertEqual(audit.compare([], []), 'absent')

    def test_mismatched_body_is_not_classified_as_absent(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.archive(b'changed', expected='0' * 64)

    def test_equal_titles_can_conflict_with_expected_version(self):
        notice = self.archive(b'Spring Data JPA 2.7 M2 (2021.2.0)\n', version='3.5.13-egov.2')['notice'][0]
        self.assertEqual((notice['title_version'], notice['version_check']), ('2.7 M2', 'conflict'))
        base = self.archive(b'Library 1.2.3 (2020.1.2)\n')['notice'][0]
        self.assertEqual(base['version_check'], 'base')
        no_version = self.archive(b'Library\nComponent 1.2.3-egov.1\n')['notice'][0]
        self.assertEqual(no_version['version_check'], 'unparsed')

    def test_only_the_expected_title_suffix_can_be_set_aside(self):
        public = self.scan({'NOTICE': 'Library 1.2.3\nCopyright 2023 X\n'})
        center = self.archive(b'Library 1.2.3-egov.1\nCopyright 2023 X\n')
        self.assertEqual(audit.compare_public(public, center)['notice'], 'title-version-only')
        for changed in (b'Library 1.2.3-egov.2\nCopyright 2023 X\n',
                        b'Other 1.2.3-egov.1\nCopyright 2023 X\n',
                        b'Library 1.2.3-egov.1\nCopyright 2023 X\n1.2.3-egov.1\n'):
            with self.subTest(changed=changed):
                self.assertEqual(audit.compare_public(public, self.archive(changed))['notice'], 'conflict')
        changed = self.archive(b'Library 1.2.3-egov.1\nCopyright 2026 X\n')
        result = audit.compare_public(public, changed)
        self.assertEqual((result['notice'], result['notice_copyright']), ('conflict', 'conflict'))

    def test_license_lines_cannot_cover_missing_notice_attribution(self):
        public = self.scan({'NOTICE': 'Copyright 2020 X\n'})
        center = self.scan({'JSCH_LICENSE.txt': 'Copyright 2020 X\n'})
        result = audit.compare_public(public, center)
        self.assertEqual(result['copyright'], 'equal')
        self.assertEqual((result['notice'], result['notice_copyright']), ('missing', 'missing'))
        self.assertEqual(result['license'], 'additional')

    def test_missing_repetition_is_not_a_replacement(self):
        public = self.scan({'NOTICE': 'Copyright 2020 X\n' * 2})
        one = self.scan({'NOTICE': 'Copyright 2020 X\n'})
        changed = self.scan({'NOTICE': 'Copyright 2020 X\nCopyright 2021 Y\n'})
        self.assertEqual(audit.compare_public(public, one)['notice_copyright'], 'missing')
        self.assertEqual(audit.compare_public(one, public)['notice_copyright'], 'additional')
        self.assertEqual(audit.compare_public(public, changed)['notice_copyright'], 'conflict')

    def test_unreadable_public_notice_is_not_absent(self):
        with self.assertRaisesRegex(ValueError, '조사 불가'):
            self.scan({'META-INF/NOTICE.txt': b'\xff'})
