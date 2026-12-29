import hashlib
import json
import tempfile
import unittest
import warnings
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from tools import validation_inputs as vi
from tools.phase2 import MAVEN


class ValidationInputsTest(unittest.TestCase):
    def test_javadoc_pin_cannot_substitute_for_sources(self):
        javadoc = vi.BINARY.with_name(vi.BINARY.stem + '-javadoc.jar')
        rows = [{'url': MAVEN + p.as_posix(), 'bytes': 10, 'sha256': 'a' * 64}
                for p in (vi.POM, vi.BINARY, javadoc, *vi.GIT_POMS.values())]
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'artifacts').mkdir()
            (root / 'artifacts/build-inputs.json').write_text(json.dumps({'runtime_comparisons': rows}),
                                                             encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '-sources.jar'):
                vi.pins(root)

    def test_size_and_digest_are_both_mandatory(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'example.jar'
            path.write_bytes(b'abcd')
            digest = hashlib.sha256(b'abcd').hexdigest()
            for pin in ({'bytes': 3, 'sha256': digest},
                        {'bytes': 4, 'sha256': hashlib.sha256(b'abce').hexdigest()}):
                with self.subTest(pin=pin), self.assertRaisesRegex(ValueError, 'SHA-256'):
                    vi.checked(path, pin)

    def test_same_name_in_another_package_is_not_a_match(self):
        binary = {name: b'' for name in ('a/FieldChecks.class', 'b/A.class', 'b/A$1.class', 'c/A$1.class')}
        sources = {'b/FieldChecks.java': b'', 'b/A.java': b''}
        result = vi.counterparts(binary, sources)
        self.assertEqual(['b/FieldChecks'], result['java_without_class'])
        self.assertEqual(['a/FieldChecks', 'c/A$1'], result['class_without_java'])
        self.assertEqual(1, result['dollar_suffix'])
        self.assertEqual(1, result['same_path_stems'])

    def test_metadata_is_not_a_resource_but_taglibs_and_empty_files_are(self):
        files = {'META-INF/MANIFEST.MF': b'', vi.EMBEDDED: b'<project/>', 'META-INF/valang.tld': b'empty',
                 'empty.txt': b'', vi.FIELD + '.class': bytes.fromhex('cafebabe0000002f'),
                 'other/FieldChecks.java': b'', 'Other.class': bytes.fromhex('cafebabe00000031')}
        result = vi.inventory(files, True)
        self.assertEqual(2, result['resources'])
        self.assertEqual({47: 1, 49: 1}, result['class_major'])
        self.assertEqual({vi.FIELD + '.class'}, result['field_checks'].keys())
        self.assertEqual(hashlib.sha256(b'empty').hexdigest(), result['entries']['META-INF/valang.tld']['sha256'])

    def test_line_endings_are_not_silent_byte_matches(self):
        git = {'a.g': b'g\n', 'b.tld': b'empty\n', 'missing': b'', 'same': b''}
        source = {'a.g': b'g\r\n', 'b.tld': b'None\r\n', 'extra': b'', 'same': b''}
        self.assertEqual({'a.g': 'crlf-only', 'b.tld': 'different', 'missing': 'missing',
                          'extra': 'extra', 'same': 'identical'}, vi.compare_resources(git, source))

    def test_duplicate_zip_paths_cannot_hide_a_resource(self):
        data = BytesIO()
        with ZipFile(data, 'w') as archive, warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='Duplicate name:', category=UserWarning)
            archive.writestr('META-INF/valang.tld', b'None')
            archive.writestr('META-INF/valang.tld', b'empty')
        with self.assertRaisesRegex(ValueError, '중복'):
            vi.unpack(data.getvalue())

    def test_non_class_payload_does_not_count_as_bytecode(self):
        with self.assertRaisesRegex(ValueError, '헤더'):
            vi.inventory({vi.FIELD + '.class': b'not-a-class'}, False)

    def test_module_pom_is_not_implied_by_the_aggregator(self):
        data = (b'<project><groupId>g</groupId><artifactId>m</artifactId><version>1</version>'
                b'<build><plugins><plugin/></plugins></build><dependencies><dependency/></dependencies>'
                b'<profiles><profile/></profiles></project>')
        result = vi.pom_inputs(data)
        self.assertFalse(result['parent'])
        self.assertEqual((1, 1, 1), (result['plugins'], result['dependencies'], result['profiles']))
