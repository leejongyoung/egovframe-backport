import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import notice_audit as audit


class NoticeAuditTest(unittest.TestCase):
    def archive(self, raw, name='NOTICE', expected=None):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'module.jar'
            with ZipFile(path, 'w') as jar:
                jar.writestr(name, raw)
            pin = expected or hashlib.sha256(raw).hexdigest()
            return audit.entries(path, f'notice:{name}:{pin}:unidentified')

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
