import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import build_matrix, jar_compare


class BuildMatrixTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def jar(self, name, classes, manifest=b'Manifest-Version: 1.0\r\n'):
        path = self.base / name
        with ZipFile(path, 'w') as archive:
            archive.writestr(jar_compare.MANIFEST, manifest)
            for entry, data in classes.items():
                archive.writestr(entry + '.class', data)
        return jar_compare.inventory(path)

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
