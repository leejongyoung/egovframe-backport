import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import jar_compare, jar_metadata


GAV = 'test.group:demo:1'
MANIFEST = jar_compare.MANIFEST
BASE = 'META-INF/maven/test.group/demo/'
POM = BASE + 'pom.xml'
PROPS = BASE + 'pom.properties'
FILES = {
    MANIFEST: b'Manifest-Version: 1.0\r\nCreated-By: Maven JAR Plugin 3.4.1\r\nBuild-Jdk-Spec: 17\r\n\r\n',
    POM: (b'<project><parent><groupId>test.group</groupId><artifactId>parent</artifactId>'
          b'<version>1</version></parent><artifactId>demo</artifactId></project>'),
    PROPS: b'artifactId=demo\ngroupId=test.group\nversion=1\n',
}


class JarMetadataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def jar(self, name, files):
        path = self.root / f'{name}.jar'
        with ZipFile(path, 'x') as jar:
            for key, data in files.items():
                jar.writestr(key, data)
        return path

    def test_center_and_both_rebuilds_are_compared_independently_without_rewriting(self):
        center = self.jar('center', FILES)
        a = self.jar('a', FILES | {MANIFEST: b'Manifest-Version: 1.0\r\nJava-Version: 8\r\nBuild-Jdk-Spec: 1.8\r\n'
                                             b'Created-By: Maven JAR Plugin 3.5.0\r\n\r\n'})
        b = self.jar('b', FILES | {POM: FILES[POM] + b'\n', PROPS: b'# timestamp\n' + FILES[PROPS]})
        paths = {'center': center, 'a': a, 'b': b}
        originals = {p: p.read_bytes() for p in paths.values()}
        report = jar_metadata.compare({GAV: paths})
        pairs = report['modules'][GAV]['pairs']
        self.assertEqual(pairs['center_a']['main_changes'], ['build-jdk-spec', 'created-by', 'java-version'])
        self.assertTrue(pairs['center_a']['common_order_changed'])
        self.assertEqual(pairs['center_a']['changed'], [MANIFEST])
        self.assertEqual(pairs['center_b']['changed'], [PROPS, POM])
        self.assertTrue(pairs['center_b']['gav_match'])
        self.assertFalse(pairs['center_b']['metadata_match'])
        self.assertEqual(pairs['a_b']['changed'], sorted(FILES))
        self.assertEqual({p: p.read_bytes() for p in paths.values()}, originals)

    def test_manifest_folding_sections_and_private_values(self):
        main = b'Manifest-Version: 1.0\r\nBuilt-By: private-builder\r\n\r\n'
        a = self.jar('a', FILES | {MANIFEST: main})
        b = self.jar('b', FILES | {MANIFEST: main.replace(b'private-', b'private-\r\n ')})
        c = self.jar('c', FILES | {MANIFEST: main + b'Name: X\r\nCreated-By: other\r\n\r\n'})
        report = jar_metadata.compare({GAV: {'center': c, 'a': a, 'b': b}})
        self.assertNotIn('private-builder', json.dumps(report))
        pairs = report['modules'][GAV]['pairs']
        self.assertEqual(pairs['a_b']['main_changes'], [])
        self.assertFalse(pairs['a_b']['manifest_equal'])
        self.assertFalse(pairs['a_b']['sections_changed'])
        self.assertTrue(pairs['center_a']['sections_changed'])
        self.assertEqual(pairs['center_a']['main_changes'], [])

    def test_missing_rebuild_and_foreign_maven_path_are_not_equal(self):
        center = self.jar('center', FILES)
        other = 'META-INF/maven/test.group/other/pom.properties'
        files = FILES.copy()
        files[other] = files.pop(PROPS)
        a = self.jar('a', files)
        report = jar_metadata.compare({GAV: {'center': center, 'a': a, 'b': None}})
        pairs = report['modules'][GAV]['pairs']
        self.assertIsNone(pairs['center_b'])
        self.assertIsNone(pairs['a_b'])
        self.assertEqual(report['summary']['a_b']['missing'], [GAV])
        self.assertEqual(pairs['center_a']['left_only'], [PROPS])
        self.assertEqual(pairs['center_a']['right_only'], [other])
        self.assertFalse(pairs['center_a']['gav_match'])
        self.assertFalse(pairs['center_a']['pom.properties'])

    def test_identical_but_incorrect_coordinates_or_missing_manifest_do_not_match(self):
        for i, changes in enumerate(({POM: FILES[POM].replace(b'demo', b'other')},
                                     {PROPS: FILES[PROPS] + b'version=1\n'}, {})):
            files = FILES | changes
            if not changes:
                del files[MANIFEST]
            item = jar_metadata.observe(self.jar(str(i), files), GAV)
            self.assertFalse(jar_metadata.delta(item, item, GAV)['metadata_match'])

    def test_duplicate_main_attribute_rejected(self):
        bad = FILES[MANIFEST].replace(b'Build-Jdk-Spec', b'created-BY')
        with self.assertRaisesRegex(ValueError, '중복'):
            jar_metadata.observe(self.jar('bad', FILES | {MANIFEST: bad}), GAV)

    def test_original_report_never_overwritten(self):
        path = self.root / 'report.json'
        path.write_bytes(b'old')
        with self.assertRaises(SystemExit) as error, contextlib.redirect_stderr(io.StringIO()):
            jar_metadata.main(['--line43', '43', '--linux51', '51', '--repository', 'center', '--output', str(path)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(path.read_bytes(), b'old')
