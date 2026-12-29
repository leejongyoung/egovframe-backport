import hashlib
import io
import json
import stat
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from zipfile import BadZipFile, ZIP_BZIP2, ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from tools.jar_compare import MAX_MANIFEST, compare, main


MANIFEST = 'META-INF/MANIFEST.MF'
POM = 'META-INF/maven/org.example/demo/pom.'


def jar(path, entries, year=2020, method=ZIP_STORED, comment=b''):
    with ZipFile(path, 'w') as archive:
        archive.comment = comment
        for name, content in entries:
            entry = ZipInfo(name, (year, 1, 1, 0, 0, 0)) if isinstance(name, str) else name
            archive.writestr(entry, content, compress_type=method)


class JarCompareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.official = root / 'published.jar'
        self.rebuilt = root / 'rebuilt.jar'
        self.output = root / 'report' / 'pair.json'
        self.args = ['--official', str(self.official), '--rebuilt', str(self.rebuilt), '--output']

    def test_equal_metadata_only_archives_are_not_bytecode_evidence(self):
        entries = [(MANIFEST, 'Manifest-Version: 1.0\n'), (POM + 'xml', '<project/>'),
                   (POM + 'properties', 'version=4.3.2')]
        jar(self.official, entries)
        jar(self.rebuilt, entries)
        result = compare(self.official, self.rebuilt)
        self.assertTrue(result['identical'])
        self.assertEqual(result['official']['metadata'], 3)
        self.assertEqual(result['rebuilt']['classes'], 0)
        self.assertTrue(result['classes_equal'])
        self.assertFalse(result['bytecode_match'])

    def test_zip_representation_is_not_a_payload_change(self):
        entries = [('p/Example.class', b'class bytes'), ('META-INF/services/p.Service', b'p.Example')]
        jar(self.official, [('p/', b''), *entries])
        jar(self.rebuilt, reversed(entries), year=2026, method=ZIP_DEFLATED, comment=b'local')
        self.assertEqual(main([*self.args, str(self.output)]), 0)
        result = json.loads(self.output.read_text(encoding='utf-8'))
        self.assertFalse(result['identical'])
        self.assertTrue(result['bytecode_match'])
        self.assertTrue(result['resources_equal'])
        self.assertTrue(result['metadata_equal'])
        self.assertEqual(result['official']['sha256'], hashlib.sha256(self.official.read_bytes()).hexdigest())
        layout = result['zip']
        self.assertEqual(layout['official_only_dirs'], ['p/'])
        self.assertTrue(layout['comment_changed'])
        self.assertTrue(layout['local_order_changed'])
        self.assertTrue(layout['central_order_changed'])
        self.assertEqual(layout['changed_counts']['date_time'], 2)
        self.assertEqual(layout['changed_counts']['compress_type'], 2)
        self.assertEqual(layout['changed_counts']['compressed_bytes'], 2)
        self.assertEqual(layout['recompressed'], [])

    def test_local_header_and_central_attributes_are_independent_of_payload(self):
        for path, year, mode in ((self.official, 2020, 0o644), (self.rebuilt, 2026, 0o600)):
            with ZipFile(path, 'w') as archive:
                entry = ZipInfo('A.class', (year, 1, 1, 0, 0, 0))
                entry.external_attr = (stat.S_IFREG | mode) << 16
                entry.extra = b'\xfe\xca\x00\x00' if year == 2020 else b''
                archive.writestr(entry, b'code', compress_type=ZIP_DEFLATED)
                # 중앙 디렉터리만 같은 시각과 빈 추가 필드로 기록한다.
                entry.date_time = (2021, 1, 1, 0, 0, 0)
                entry.extra = b''
        layout = compare(self.official, self.rebuilt)['zip']
        self.assertEqual(layout['common_entries'], 1)
        self.assertCountEqual(layout['changed_entries']['A.class'],
                              ['external_attr', 'local_date_time', 'local_extra'])
        self.assertEqual(layout['changed_counts']['date_time'], 0)
        self.assertEqual(layout['changed_counts']['compressed_bytes'], 0)

    def test_same_method_and_size_do_not_imply_identical_deflate_streams(self):
        for path, level in ((self.official, 1), (self.rebuilt, 9)):
            with ZipFile(path, 'w') as archive:
                archive.writestr(ZipInfo('A.class'), b'abcd' * 99,
                                 compress_type=ZIP_DEFLATED, compresslevel=level)
        result = compare(self.official, self.rebuilt)
        self.assertTrue(result['bytecode_match'])
        self.assertEqual(result['zip']['changed_entries'], {'A.class': ['compressed_bytes']})
        self.assertEqual(result['zip']['recompressed'], ['A.class'])

    def test_manifest_digest_is_independent_of_maven_files_and_main_attributes(self):
        manifest = 'Manifest-Version: 1.0\r\n'
        jar(self.official, [(MANIFEST, manifest), (POM + 'xml', '<project/>')])
        jar(self.rebuilt, [(MANIFEST, manifest)])
        result = compare(self.official, self.rebuilt)
        self.assertTrue(result['manifest_equal'])
        self.assertFalse(result['metadata_equal'])
        jar(self.rebuilt, [(MANIFEST, 'Manifest-Version: 1.0\n')])
        result = compare(self.official, self.rebuilt)
        self.assertFalse(result['manifest_equal'])
        self.assertEqual(result['manifest_main_changes'], [])
        self.assertEqual(result['zip']['recompressed'], [])
        jar(self.rebuilt, [('A.class', b'code')])
        result = compare(self.official, self.rebuilt)
        self.assertFalse(result['manifest_equal'])
        self.assertIsNone(result['manifest_sha256']['rebuilt'])
        self.assertEqual(result['manifest_sha256']['official'], hashlib.sha256(manifest.encode()).hexdigest())

    def test_same_size_versioned_class_delta_and_directional_renames(self):
        versioned = 'META-INF/versions/17/p/Example.class'
        prefix = b'A' * 150000
        jar(self.official, [(versioned, prefix + b'1'), ('p/Old.class', b'unchanged')])
        jar(self.rebuilt, [(versioned, prefix + b'2'), ('p/New.class', b'unchanged')])
        result = compare(self.official, self.rebuilt)
        self.assertFalse(result['classes_equal'])
        self.assertFalse(result['bytecode_match'])
        self.assertTrue(result['resources_equal'])
        diff = result['differences']['classes']
        self.assertEqual(diff['official_only'], ['p/Old.class'])
        self.assertEqual(diff['rebuilt_only'], ['p/New.class'])
        self.assertEqual(diff['changed'][versioned]['rebuilt'], hashlib.sha256(prefix + b'2').hexdigest())

    def test_runtime_files_under_meta_inf_are_not_build_metadata(self):
        paths = ['META-INF/services/p.Service', 'META-INF/NOTICE', 'META-INF/maven/p/config.xml',
                 'META-INF/example/OTHER.SF', 'nested.jar']
        jar(self.official, [(name, b'a\r\n') for name in paths])
        jar(self.rebuilt, [(name, b'a\n') for name in paths])
        result = compare(self.official, self.rebuilt)
        self.assertFalse(result['resources_equal'])
        self.assertTrue(result['metadata_equal'])
        self.assertTrue(result['signatures_equal'])
        self.assertEqual(list(result['differences']['resources']['changed']), sorted(paths))

    def test_main_attribute_changes_exclude_fold_and_named_sections_without_leaking_values(self):
        left = 'Created-By: private-\r\n user\r\nBuild-Jdk: 17\r\n\r\nName: entry\r\nSealed: true\r\n'
        right = 'created-by: private-user\nBuild-Jdk: 21\n\nName: entry\nSealed: false\n'
        jar(self.official, [(MANIFEST, left), (POM + 'properties', 'version=1')])
        jar(self.rebuilt, [(MANIFEST, right), (POM + 'properties', 'version=2')])
        result = compare(self.official, self.rebuilt)
        self.assertEqual(result['manifest_main_changes'], ['build-jdk'])
        self.assertFalse(result['metadata_equal'])
        self.assertTrue(result['resources_equal'])
        self.assertEqual(set(result['differences']['metadata']['changed']), {MANIFEST, POM + 'properties'})
        self.assertNotIn('private', json.dumps(result))

    def test_signature_files_do_not_count_as_metadata_or_resources(self):
        files = [('A.class', b'code')]
        signatures = ['META-INF/x.sf', 'META-INF/X.RSA', 'meta-inf/x.dsa', 'META-INF/X.EC', 'META-INF/SIG-ABC']
        jar(self.official, files + [(path, b'signature') for path in signatures])
        jar(self.rebuilt, files)
        result = compare(self.official, self.rebuilt)
        self.assertFalse(result['signatures_equal'])
        self.assertEqual(result['differences']['signatures']['official_only'], sorted(signatures))
        self.assertTrue(result['resources_equal'])
        self.assertTrue(result['metadata_equal'])
        self.assertTrue(result['bytecode_match'])

    def test_duplicate_entries_cannot_hide_an_earlier_class_or_manifest(self):
        with self.assertWarns(UserWarning):
            jar(self.official, [('A.class', b'old'), ('A.class', b'new')])
        jar(self.rebuilt, [('A.class', b'new')])
        with self.assertRaisesRegex(ValueError, '중복'):
            compare(self.official, self.rebuilt)
        jar(self.official, [(MANIFEST, b''), (MANIFEST.lower(), b'')])
        with self.assertRaisesRegex(ValueError, '중복'):
            compare(self.official, self.rebuilt)

    def test_unsafe_names_and_symlink_entries_are_rejected(self):
        link = ZipInfo('linked')
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for name in ('../file', '/absolute', 'd\\file', 'C:/file', 'a//file', 'a/./file', 'file\n', link):
            with self.subTest(name=name):
                jar(self.official, [(name, b'content')])
                with self.assertRaises(ValueError):
                    compare(self.official, self.official)

    def test_empty_archive_and_zero_length_class_are_not_evidence(self):
        for entries in ([], [('p/', b'')], [('p/A.class', b'')]):
            with self.subTest(entries=entries):
                jar(self.official, entries)
                with self.assertRaises(ValueError):
                    compare(self.official, self.official)

    def test_oversized_manifest_and_unsupported_compression_fail_before_comparison(self):
        jar(self.official, [(MANIFEST, b'x' * (MAX_MANIFEST + 1))], method=ZIP_DEFLATED)
        with self.assertRaisesRegex(ValueError, '크기'):
            compare(self.official, self.official)
        jar(self.official, [('data', b'data')], method=ZIP_BZIP2)
        with self.assertRaisesRegex(ValueError, '압축'):
            compare(self.official, self.official)

    def test_corrupt_payload_does_not_overwrite_previous_report(self):
        jar(self.official, [('A.class', b'payload')])
        self.rebuilt.write_bytes(self.official.read_bytes().replace(b'payload', b'PAYLOAD'))
        with self.assertRaises(BadZipFile):
            compare(self.official, self.rebuilt)
        self.output.parent.mkdir()
        self.output.write_text('{}', encoding='utf-8')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exit_status:
            main([*self.args, str(self.output)])
        self.assertEqual(exit_status.exception.code, 2)
        self.assertEqual(self.output.read_text(encoding='utf-8'), '{}')

    def test_output_link_cannot_replace_an_input(self):
        jar(self.official, [('A.class', b'payload')])
        original = self.official.read_bytes()
        self.rebuilt.write_bytes(original)
        self.output.parent.mkdir()
        self.output.symlink_to(self.official)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main([*self.args, str(self.output)])
        self.assertEqual(self.official.read_bytes(), original)
        self.assertTrue(self.output.is_symlink())
