import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import jar_delta


class JarDeltaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def archive(self, stem, files, *, mode=0o100644, system=3, year=2024, comment=b''):
        path = self.root / f'{stem}.jar'
        with ZipFile(path, 'w') as archive:
            archive.comment = comment
            for name, payload in files:
                entry = ZipInfo(name, (year, 1, 1, 0, 0, 0))
                entry.create_system = system
                entry.external_attr = mode << 16
                archive.writestr(entry, payload)
        return path

    def test_raw_difference_is_preserved_when_only_modes_and_dates_differ(self):
        files = [('A.class', b'code')]
        a = self.archive('left', files)
        b = self.archive('right', files, mode=0o100600, year=2025)
        originals = (a.read_bytes(), b.read_bytes())
        pair = jar_delta.compare(a, b)
        self.assertEqual(pair['classification'], 'archive_only')
        self.assertFalse(pair['identical'])
        self.assertEqual(pair['bytes_delta'], {'different_positions': 3, 'aligned': {
            'local_dos': 1, 'central_dos': 1, 'unix_rwx': 1, 'other': 0}})
        self.assertEqual((a.read_bytes(), b.read_bytes()), originals)

    def test_comment_and_non_permission_bits_stay_in_residual(self):
        files = [('a', b'contents')]
        a = self.archive('left', files, mode=0o100000, comment=b'X')
        b = self.archive('right', files, mode=0o104400, comment=b'Y')
        pair = jar_delta.compare(a, b)
        self.assertEqual(pair['bytes_delta']['aligned']['unix_rwx'], 0)
        self.assertEqual(pair['bytes_delta']['aligned']['other'], 2)
        for system, expected in ((0, 0), (3, 1)):
            c = self.archive(f'mode{system}', files, mode=0o100400, system=system, comment=b'X')
            self.assertEqual(jar_delta.compare(a, c)['bytes_delta']['aligned']['unix_rwx'], expected)

    def test_equal_size_does_not_hide_signature_and_manifest_changes(self):
        a = self.archive('left', [('META-INF/S.SF', b'a'), ('META-INF/MANIFEST.MF', b'b')])
        b = self.archive('right', [('META-INF/S.SF', b'c'), ('META-INF/MANIFEST.MF', b'd')])
        pair = jar_delta.compare(a, b)
        self.assertEqual(pair['classification'], 'content')
        self.assertFalse(pair['signatures_equal'])
        self.assertFalse(pair['metadata_equal'])
        self.assertGreaterEqual(pair['bytes_delta']['aligned']['other'], 2)

    def test_shifted_paths_are_not_attributed_and_only_aligned_counts_are_summed(self):
        files = [('a', b'a'), ('b', b'b')]
        a = self.archive('left', files)
        b = self.archive('reordered', reversed(files))
        c = self.archive('extra', files + [('extra.xsd', b'xml')])
        d = self.archive('copy', files)
        pairs = [jar_delta.compare(a, p) for p in (b, c, d)]
        for pair in pairs[:2]:
            self.assertIsNone(pair['bytes_delta']['aligned'])
        self.assertGreaterEqual(pairs[1]['bytes_delta']['different_positions'], c.stat().st_size - a.stat().st_size)
        summary = jar_delta.summarize(pairs)
        self.assertEqual(summary['classification'], {'content': 1, 'archive_only': 1, 'identical': 1})
        self.assertEqual(summary['files']['rebuilt_only'], 1)
        self.assertEqual(summary['aligned_pairs'], 1)
        self.assertEqual(summary['aligned_bytes']['different_positions'], 0)

    def test_same_file_and_existing_report_are_rejected(self):
        a = self.archive('input', [('x', b'x')])
        with self.assertRaises(ValueError):
            jar_delta.compare(a, a)
        output = self.root / 'result.json'
        output.write_bytes(b'prior')
        stderr = io.StringIO()
        with self.assertRaises(SystemExit) as error, contextlib.redirect_stderr(stderr):
            jar_delta.main(['--line43', '43', '--line51', '51', '--repository', 'repo', '--output', str(output)])
        self.assertEqual(error.exception.code, 2)
        self.assertIn('기존 결과 파일', stderr.getvalue())
        self.assertEqual(output.read_bytes(), b'prior')
