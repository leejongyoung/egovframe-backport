import hashlib
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from tools.notices import MAX_TEXT, audit, inspect_jar


def jar(entries):
    stream = BytesIO()
    with ZipFile(stream, 'w', ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    stream.seek(0)
    return stream


class NoticesTest(unittest.TestCase):
    def test_supplemental_terms_are_not_labeled_from_primary_license(self):
        primary = b'Apache License\r\nVersion 2.0\r\nmodified files to carry prominent notices'
        entries = {'META-INF/LICENSE': primary,
                   'JSCH_LICENSE.txt': b'Copyright (c) 2019\nRedistributions of source code must retain',
                   'SomeClass.java': b'Apache License, Version 2.0'}
        extra, main, notice = inspect_jar(jar(entries))
        self.assertEqual(extra[4:], ('unidentified', 1, 'retain-source-terms'))
        self.assertEqual(main[3:], (hashlib.sha256(primary).hexdigest(), 'Apache-2.0', 0, 'mark-changes'))
        self.assertEqual(notice[:2], ('notice', 'absent'))

    def test_unknown_is_not_absent(self):
        for raw in (b'', b'\xff', b' ' * (MAX_TEXT + 1)):
            with self.subTest(size=len(raw)):
                license_row, notice = inspect_jar(jar({'META-INF/notice.txt': raw}))
                self.assertEqual(license_row[:2], ('license', 'absent'))
                self.assertEqual(notice[:2], ('notice', 'unknown'))
        _, unsupported = inspect_jar(jar({'NOTICE.java': b'Apache License, Version 2.0'}))
        self.assertEqual(unsupported[1:5], ('unknown', 'NOTICE.java', '', ''))

    def test_missing_corrupt_and_mismatched_cache(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'module.jar'
            pin = {'status': 'found', 'sha256': hashlib.sha256(b'bad archive').hexdigest()}
            self.assertEqual([r[1] for r in audit(path, pin)], ['unknown', 'unknown'])
            path.write_bytes(b'bad archive')
            self.assertEqual([r[1] for r in audit(path, pin)], ['unknown', 'unknown'])
            path.write_bytes(jar({'LICENSE': b'Apache License, Version 2.0'}).getvalue())
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                list(audit(path, pin))
