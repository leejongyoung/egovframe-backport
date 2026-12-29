import contextlib
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools import jar_compare, jar_repro


MANIFEST = jar_compare.MANIFEST
BASE = b'Manifest-Version: 1.0\r\nCreated-By: tool\r\nBuild-Jdk-Spec: 17\r\n'


class JarReproTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def jar(self, stem, files, *, year=2024, mode=0o100644, system=3, comment=b'', extra=b'', level=6):
        path = self.root / f'{stem}.jar'
        with ZipFile(path, 'w') as archive:
            archive.comment = comment
            for name, data in files:
                entry = ZipInfo(name, (year, 1, 2, 3, 4, 6))
                entry.external_attr = mode << 16
                entry.create_system = system
                entry.extra = extra
                archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=level)
        return path

    def test_cumulative_stages_leave_both_inputs_and_raw_hashes_untouched(self):
        files = [('A.class', b'class'), (MANIFEST, BASE + b'\r\n')]
        left = self.jar('left', files)
        reordered = list(reversed(files))
        changed = [(MANIFEST, b'Manifest-Version: 1.0\r\nBuild-Jdk-Spec: 1.8\r\nCreated-By: new\r\n tool\r\n\r\n'), files[0]]
        modules = {}
        for i, (data, mode) in enumerate(((files, 0o100644), (files, 0o100600),
                                          (reordered, 0o100600), (changed, 0o100600))):
            right = self.jar(f'right{i}', data, year=2026, mode=mode)
            inputs = (left.read_bytes(), right.read_bytes())
            pair = jar_repro.compare(left, right)
            self.assertEqual((left.read_bytes(), right.read_bytes()), inputs)
            self.assertFalse(pair['identical'])
            for side, original in zip(('official', 'rebuilt'), inputs):
                self.assertEqual(pair[side]['sha256'], hashlib.sha256(original).hexdigest())
            self.assertEqual(pair['different_after'], {s: n < i for n, s in enumerate(jar_repro.STAGES)})
            modules[i] = pair
        self.assertEqual(modules[3]['changes']['order'], ['central', 'local'])
        self.assertEqual(modules[3]['manifest_main_changes'], ['build-jdk-spec', 'created-by'])
        self.assertEqual(jar_repro.compare(left, right), modules[3])
        summary = jar_repro.summarize(modules, ['missing'])
        self.assertEqual((summary['targets'], summary['pairs'], summary['raw_identical']), (5, 4, 0))
        self.assertEqual(summary['different_after'], {'dos_time': 3, 'unix_rwx': 2, 'order': 1, 'manifest_builder': 0})

    def test_runtime_metadata_named_sections_and_manifest_presence_survive(self):
        left = self.jar('left', [(MANIFEST, BASE + b'\r\n'), ('X', b'x')])
        for header in (b'Main-Class: test.Main', b'Class-Path: lib.jar', b'Multi-Release: true',
                       b'Java-Version: 17', b'Implementation-Version: 2', b'\r\nName: X\r\nCreated-By: tool'):
            with self.subTest(header=header):
                right = self.jar('right', [(MANIFEST, BASE + header + b'\r\n\r\n'), ('X', b'x')])
                pair = jar_repro.compare(left, right)
                self.assertEqual(pair['residual']['payload'], [MANIFEST])
                self.assertTrue(pair['different_after']['manifest_builder'])
        missing = self.jar('missing', [('X', b'x')])
        self.assertEqual(jar_repro.compare(left, missing)['residual']['official_only'], [MANIFEST])
        duplicate = self.jar('duplicate', [(MANIFEST, BASE + b'created-BY: duplicate\r\n\r\n')])
        with self.assertRaisesRegex(ValueError, '중복'):
            jar_repro.compare(left, duplicate)

    def test_original_payload_compression_headers_and_added_files_remain_distinct(self):
        files = [('A.class', b'abcd' * 200), ('pom.xml', b'pom')]
        a = self.jar('left', files)
        b = self.jar('right', [files[0], ('pom.xml', b'new'), ('legacy.xsd', b'xml')],
                     level=0, mode=0o104600, extra=b'\xfe\xca\x00\x00', comment=b'comment')
        pair = jar_repro.compare(a, b)
        self.assertEqual(pair['residual'], {'official_only': [], 'rebuilt_only': ['legacy.xsd'],
                                             'payload': ['pom.xml'], 'header': ['A.class', 'pom.xml'],
                                             'recompressed': ['A.class'], 'archive_comment': True})
        self.assertTrue(all(pair['different_after'].values()))
        for system, mode in ((0, 0o100600), (3, 0o104644)):
            x = self.jar('x', files, system=system)
            y = self.jar('y', files, system=system, mode=mode)
            self.assertTrue(jar_repro.compare(x, y)['different_after']['manifest_builder'])

    def test_local_only_time_and_central_only_order_are_visible(self):
        files = [('X', b'x'), ('Y', b'y')]
        a = self.jar('left', files)
        b = self.jar('right', files)
        self.assertTrue(jar_repro.compare(a, b)['identical'])
        with ZipFile(b) as archive:
            start = archive.start_dir
        data = bytearray(b.read_bytes())
        data[10] ^= 1
        middle = start + 47  # 46-byte central record + one-byte filename
        data[start:middle + 47] = data[middle:middle + 47] + data[start:middle]
        b.write_bytes(data)
        pair = jar_repro.compare(a, b)
        self.assertEqual(pair['changes']['dos_time'], ['X'])
        self.assertEqual(pair['changes']['order'], ['central'])
        self.assertFalse(pair['different_after']['order'])

    def test_signed_and_ambiguous_inputs_are_refused_not_rewritten(self):
        a = self.jar('left', [('A', b'a')])
        for suffix in ('key.Sf', 'key.RSA', 'Key.EC', 'SIG-tool', 'key.DSA'):
            b = self.jar('signed', [('A', b'a'), ('meta-inf/' + suffix, b'signature')])
            original = b.read_bytes()
            for paths in ((a, b), (b, a)):
                with self.assertRaisesRegex(ValueError, '서명'):
                    jar_repro.compare(*paths)
            self.assertEqual(b.read_bytes(), original)
        with self.assertRaises(ValueError):
            jar_repro.compare(a, a)
        b.write_bytes(b'prefix' + a.read_bytes())
        with self.assertRaises(ValueError):
            jar_repro.compare(a, b)

    def test_existing_reports_are_never_overwritten(self):
        output = self.root / 'prior.json'
        output.write_bytes(b'prior')
        with self.assertRaises(SystemExit) as error, contextlib.redirect_stderr(io.StringIO()):
            jar_repro.main(['--line43', '43', '--line51', '51', '--repository', 'center', '--output', str(output)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(output.read_bytes(), b'prior')
