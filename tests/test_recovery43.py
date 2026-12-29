import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from tools import recovery43, validation_inputs as vi


FIELD = vi.FIELD + '.class'
GIT = {'placeholder.txt': b'', 'META-INF/spring.handlers': b'handler\n'}
CENTER = {FIELD: bytes.fromhex('cafebabe0000002f')}
COMPILED = {FIELD: bytes.fromhex('cafebabe0000002f') + b'changed'}
PINS = {vi.SOURCES: {'sha256': 'a' * 64}, vi.BINARY: {'sha256': 'c' * 64}}


def jar(files):
    data = BytesIO()
    with ZipFile(data, 'w') as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
    return data.getvalue()


def supplied(files, center=CENTER, **changes):
    data = jar(files)
    inventory = vi.inventory(files, False)
    receipt = {'kind': 'javac', 'javac': '1.8.0_514', **vi.fingerprint(data),
               'source_sha256': 'a' * 64, 'module_sha256': vi.MODULE_SHA256, 'center_sha256': 'c' * 64,
               'dependencies': {gav: sha for gav, _, sha in recovery43.assembly_build.DEPENDENCIES},
               'source_java': 1, 'class_major': {'47': inventory['classes']},
               'field_checks_identical': files.get(FIELD) == center[FIELD],
               'identical_classes': sum(files.get(k) == v for k, v in center.items()),
               **{key: inventory[key] for key in ('classes', 'resources', 'tree_sha256', 'field_checks')}, **changes}
    return recovery43.check_assembly(data, receipt, GIT, center, PINS)


class Recovery43Test(unittest.TestCase):
    def test_matching_receipt_cannot_relabel_center_or_change_resources_and_paths(self):
        files = {**GIT, **COMPILED}
        for delta in (CENTER, {'META-INF/spring.handlers': b'handler\r\n'}, {vi.EMBEDDED: b'pom'},
                      {'../FieldChecks.class': COMPILED[FIELD]}, {vi.FIELD + '$/../B.class': COMPILED[FIELD]},
                      {'extra.java': b'source'}, {FIELD: bytes.fromhex('cafebabe0000003d')}):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                supplied({**files, **delta})
        with self.assertRaisesRegex(ValueError, '누락'):
            supplied({**GIT, vi.FIELD + '$1.class': COMPILED[FIELD]})

    def test_individual_identical_classes_do_not_turn_a_rebuild_into_the_center_control(self):
        nested = {vi.FIELD + '$1.class': CENTER[FIELD]}
        classes, evidence = supplied({**GIT, **COMPILED, **nested}, center={**CENTER, **nested})
        self.assertEqual({**COMPILED, **nested}, classes)
        self.assertEqual('javac', evidence['kind'])
        self.assertEqual(1, evidence['identical_classes'])

    def test_receipt_must_bind_inputs_and_output_not_just_counts(self):
        for key in ('sha256', 'source_sha256', 'module_sha256', 'tree_sha256', 'dependencies', 'center_sha256'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, '영수증'):
                supplied({**GIT, **COMPILED}, **{key: 'b' * 64})

    def test_packaged_output_must_match_selected_classes_pom_and_resources(self):
        files = {**GIT, **COMPILED, vi.EMBEDDED: b'pom'}
        for delta in (CENTER, {vi.EMBEDDED: b'other'}, {'placeholder.txt': b'changed'},
                      {'extra.class': COMPILED[FIELD]}, {'extra.java': b'source'}):
            with self.subTest(delta=delta), self.assertRaisesRegex(ValueError, '최종'):
                recovery43.check_validation(jar({**files, **delta}), b'pom', GIT, COMPILED)
        del files[FIELD]
        with self.assertRaisesRegex(ValueError, '최종'):
            recovery43.check_validation(jar(files), b'pom', GIT, COMPILED)

    def test_seed_repository_cannot_resolve_validation_even_with_just_pom(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / vi.POM.parent).mkdir(parents=True)
            (cache / vi.POM).write_bytes(b'pom')
            with self.assertRaisesRegex(ValueError, 'validation 0.9'):
                recovery43.clean_cache(cache)
