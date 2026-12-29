import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import validation_inputs as vi
from verification.runtime.validation.assembly import trace


class AssemblyPathTest(unittest.TestCase):
    field = vi.FIELD + '.class'
    nested = 'org/springmodules/validation/Example$1.class'
    classes = {field: b'compiled', nested: b'inner'}
    resources = {'META-INF/valang.tld': b'git'}

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name)
        self.module = self.source / vi.MODULE
        self.module.mkdir(parents=True)
        (self.module / 'pom.xml').write_bytes(b'pom')

    def prepare(self, classes):
        files = self.resources | classes
        for stage in ('src/main/resources', 'target/classes'):
            for name, data in files.items():
                path = self.module / stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        with ZipFile(self.module / 'target' / vi.BINARY.name, 'x') as jar:
            jar.writestr(vi.EMBEDDED, b'pom')
            for name, data in files.items():
                jar.writestr(name, data)

    def inspect(self, classes):
        return trace(self.source, b'pom', self.resources, classes, self.classes.keys())

    def test_original_reports_missing_paths_and_rejects_stale_class(self):
        self.prepare({})
        self.assertEqual(sorted(self.classes), self.inspect({})['missing'])
        (self.module / 'target/classes/Stale.class').write_bytes(b'stale')
        with self.assertRaisesRegex(ValueError, 'target/classes.*추가.*Stale.class'):
            self.inspect({})

    def test_correct_final_jar_cannot_hide_inner_class_rename_in_overlay(self):
        self.prepare(self.classes)
        path = self.module / 'src/main/resources' / self.nested
        path.rename(path.with_name('Other.class'))
        with self.assertRaisesRegex(ValueError, r'src/main/resources.*누락.*Example\$1.class.*추가.*Other.class'):
            self.inspect(self.classes)

    def test_correct_jar_paths_cannot_hide_changed_packaged_class(self):
        self.prepare(self.classes)
        (self.module / 'src/main/resources' / self.field).write_bytes(b'rebuilt')
        (self.module / 'target/classes' / self.field).write_bytes(b'rebuilt')
        with self.assertRaisesRegex(ValueError, 'jar.*바이트.*FieldChecks.class'):
            self.inspect({**self.classes, self.field: b'rebuilt'})
