import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import build_matrix, jar_compare


class BuildMatrixTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def jar(self, name, classes, manifest=b'Manifest-Version: 1.0\r\n'):
        path = self.base / name
        with ZipFile(path, 'w') as archive:
            archive.writestr(jar_compare.MANIFEST, manifest)
            for entry, data in classes.items():
                archive.writestr(entry + '.class', data)
        return jar_compare.inventory(path)

    def test_comment_changes_distinguish_bytes_not_dependencies(self):
        first = b'<project><version>5.1.0</version><!-- old --></project>'
        second = first.replace(b'old', b'new')
        self.assertEqual(build_matrix.pom_matches(first, second, second), 'Beta-2')
        self.assertEqual(build_matrix.pom_matches(first, second, second, declarations=True), 'both')

    def test_same_gav_does_not_hide_changed_dependency_inputs(self):
        first = (b'<project xmlns="http://maven.apache.org/POM/4.0.0"><version>5.1.0</version>'
                 b'<properties><spring.version>6.2.19</spring.version></properties></project>')
        second = first.replace(b'6.2.19', b'6.2.19-egov.2')
        self.assertEqual(build_matrix.pom_matches(first, second, first, declarations=True), 'Beta')
        unknown = first.replace(b'6.2.19', b'6.2.20')
        self.assertEqual(build_matrix.pom_matches(first, second, unknown, declarations=True), 'neither')
        changes = build_matrix.declaration_changes(first, second)
        self.assertEqual(changes['properties']['spring.version'], ['6.2.19', '6.2.19-egov.2'])

    def test_local_install_not_counted_as_center_parent_and_wrong_gav_rejected(self):
        gav = ('g', 'parent', '5.1.0')
        pom = self.base / 'g/parent/5.1.0/parent-5.1.0.pom'
        pom.parent.mkdir(parents=True)
        pom.write_bytes(b'<project xmlns="http://maven.apache.org/POM/4.0.0"><groupId>g</groupId>'
                        b'<artifactId>other</artifactId><version>5.1.0</version><packaging>pom</packaging></project>')
        marker = pom.with_name('_remote.repositories')
        marker.write_text(f'{pom.name}>=\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '게시 POM 누락'):
            build_matrix.published_poms(gav, 'pom', self.base, [self.base], {})
        marker.write_text(f'{pom.name}>egovframe=\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '게시 좌표'):
            build_matrix.published_poms(gav, 'pom', self.base, [self.base], {})

    def test_empty_module_and_missing_validation_are_not_class_matches(self):
        empty = self.jar('empty', {})
        full = self.jar('full', {'FieldChecks': b'one'})
        left = {'validation': full, 'jpa': empty, 'mvc': full}
        right = {'validation': empty, 'jpa': empty, 'mvc': full}
        counts, _ = build_matrix.compare(left, right)
        self.assertEqual((counts['modules'], counts['empty'], counts['removed']), (1, 1, 1))
        self.assertEqual(counts['equal'], 1)

    def test_class_paths_and_raw_manifest_are_distinct_from_main_attributes(self):
        before = self.jar('a', {'x': b'1', 'y': b'2', 'z': b'3'})
        after = self.jar('b', {'x': b'1', 'y': b'3', 'w': b'3'}, b'Manifest-Version: 1.0\n')
        counts, fields = build_matrix.compare({'m': before}, {'m': after})
        self.assertEqual([counts[key] for key in ('equal', 'changed', 'removed', 'added')], [1, 1, 1, 1])
        self.assertEqual((counts['manifest'], counts['whole'], fields), (0, 0, {}))

    def test_same_coordinates_from_wrong_run_or_wrong_plugin_are_rejected(self):
        build = build_matrix.Build('control', '4.3.2', '17', '3.9.16', '3.5.0')
        targets = {('g', 'a', '1'): Path('control/m/target/a-1.jar')}
        log = ('[INFO] --- jar:3.5.0:jar (default-jar) @ a ---\n'
               '[INFO] Building jar: /archive/control/m/target/a-1.jar\n'
               '[INFO] Building jar: /archive/control/m/target/a-1-sources.jar\n'
               '[INFO] BUILD SUCCESS\n')
        for edited in (log.replace('/control/', '/original/'), log.replace('3.5.0', '3.4.1'),
                       log.replace('SUCCESS', 'FAILURE'), log.replace('-sources.jar', '.jar')):
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                build_matrix.check_log(build, edited, targets)
