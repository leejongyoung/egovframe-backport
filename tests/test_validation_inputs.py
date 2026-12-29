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
        files = {'META-INF/MANIFEST.MF': b'', vi.EMBEDDED: b'<project/>', 'META-INF/valang.tld': b'<taglib/>',
                 'empty.txt': b'', vi.FIELD + '.class': bytes.fromhex('cafebabe0000002f'),
                 'other/FieldChecks.java': b'', 'Other.class': bytes.fromhex('cafebabe00000031')}
        result = vi.inventory(files, True)
        self.assertEqual(2, result['resources'])
        self.assertEqual({47: 1, 49: 1}, result['class_major'])
        self.assertEqual({vi.FIELD + '.class'}, result['field_checks'].keys())
        self.assertEqual(hashlib.sha256(b'<taglib/>').hexdigest(), result['entries']['META-INF/valang.tld']['sha256'])

    def test_java_input_digest_includes_package_but_excludes_resources_and_metadata(self):
        java = {vi.FIELD + '.java': b'class FieldChecks {}', 'a/A.java': b'class A {}'}
        baseline = vi.inventory(java, False)['tree_sha256']
        mixed = {'a/A.java': java['a/A.java'], vi.EMBEDDED: b'pom', 'placeholder.txt': b'', **java}
        packaged = vi.inventory(mixed, True)['tree_sha256']
        self.assertEqual(baseline['java'], packaged['java'])
        moved = {'other/FieldChecks.java': java.pop(vi.FIELD + '.java'), **java}
        self.assertNotEqual(baseline['java'], vi.inventory(moved, False)['tree_sha256']['java'])

    def test_resource_build_requires_original_tag_declarations_and_no_java_or_bytecode(self):
        path = 'META-INF/valang.tld'
        valang = (b'<taglib><tag><name>codebase</name><body-content>empty</body-content></tag>'
                  b'<tag><name>validate</name><body-content>JSP</body-content></tag></taglib>')
        git = {path: valang, 'META-INF/spring-commons-validator.tld':
               b'<taglib><tag><name>javascript</name><bodycontent>empty</bodycontent></tag></taglib>'}
        jar = {**git, vi.EMBEDDED: b'pom', 'META-INF/MANIFEST.MF': b'manifest'}
        result = vi.archive_inventory(jar, git, b'pom', False)
        self.assertTrue(result['git_resources_only'])
        self.assertEqual({'codebase': 'empty', 'validate': 'JSP'}, result['tag_bodies'][path])
        self.assertEqual({'javascript': 'empty'}, result['tag_bodies']['META-INF/spring-commons-validator.tld'])
        changed = vi.archive_inventory({**jar, path: valang.replace(b'empty', b'None')}, git, b'pom', False)
        self.assertEqual('None', changed['tag_bodies'][path]['codebase'])
        self.assertFalse(changed['git_resources_only'])
        for delta in ({vi.FIELD + '.java': b'class FieldChecks {}'},
                      {vi.FIELD + '.class': bytes.fromhex('cafebabe0000002f')},
                      {path: valang + b'\n'}, {vi.EMBEDDED: b'other'}, {'extra': b''}):
            with self.subTest(delta=delta):
                self.assertFalse(vi.archive_inventory({**jar, **delta}, git, b'pom', False)['git_resources_only'])
        del jar[path]
        self.assertFalse(vi.archive_inventory(jar, git, b'pom', False)['git_resources_only'])

    def test_line_endings_are_not_silent_byte_matches(self):
        git = {'a.g': b'g\n', 'b.tld': b'empty\n', 'missing': b'', 'same': b''}
        source = {'a.g': b'g\r\n', 'b.tld': b'None\r\n', 'extra': b'', 'same': b''}
        self.assertEqual({'a.g': 'crlf-only', 'b.tld': 'different', 'missing': 'missing',
                          'extra': 'extra', 'same': 'identical'}, vi.compare_resources(git, source))

    def test_overlay_distinguishes_raw_ties_from_equal_counts_and_normalized_matches(self):
        target = {'g': b'g\n', 'tld': b'empty'}
        layers = {'git': target, 'sources': {'g': b'g\r\n', 'tld': b'empty'},
                  'archive': {'g': b'g\n', 'tld': b'None'}}
        report = vi.resource_overlays(target, layers)
        self.assertEqual([['binary', 'git', 'archive'], ['sources']], report['variants']['g']['bytes'])
        self.assertEqual([['binary', 'git', 'sources', 'archive']], report['variants']['g']['lf'])
        outcomes = report['outcomes']
        self.assertEqual([2, 1, 1], [row['identical'] for row in outcomes])
        self.assertEqual([{}, {'g': 'crlf-only'}, {'tld': 'different'}],
                         [row['differences'] for row in outcomes])
        self.assertEqual({('git',), ('sources', 'git'), ('archive', 'git'),
                          ('sources', 'archive', 'git'), ('archive', 'sources', 'git')},
                         set(outcomes[0]['orders']))

    def test_overlay_preserves_uncovered_paths_and_distinguishes_missing_from_empty(self):
        target = {'empty': b'', 'other': b'current'}
        result = vi.resource_overlays(target, {'base': {'empty': b'', 'other': b'old'},
                                               'patch': {'other': b'current'}, 'extra': {'extra': b''}})
        by_order = {order: row['differences'] for row in result['outcomes'] for order in row['orders']}
        self.assertEqual({'empty': 'missing'}, by_order['patch',])
        self.assertEqual({}, by_order['base', 'patch'])
        self.assertEqual({'other': 'different'}, by_order['patch', 'base'])
        self.assertEqual({'extra': 'extra'}, by_order['extra', 'base', 'patch'])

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
