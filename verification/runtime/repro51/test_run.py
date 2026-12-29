import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo

from tools import jar_compare
from verification.runtime.repro51 import run


class Workspace(unittest.TestCase):
    def setUp(self):
        root = run.BUILD / 'phase13/34'
        root.mkdir(parents=True, exist_ok=True)
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory(dir=root)))
        self.path = self.work / 'sample.jar'


class CompilationTest(Workspace):
    def setUp(self):
        super().setUp()
        self.java = ['/tmp/tree/AI/core/src/main/java/Main.java']
        self.inputs = self.work / 'inputFiles.lst'
        self.inputs.write_text(self.java[0] + '\n')
        (self.work / 'createdFiles.lst').write_text('Main.class\nMETA-INF/generated.json\n')
        data = {'Main.class': b'class', 'META-INF/generated.json': b'{}', 'messages.xml': b'<messages/>'}
        (self.work / 'classes.sha256').write_text(''.join(
            f'{hashlib.sha256(value).hexdigest()}  ./{name}\n' for name, value in data.items()))
        with ZipFile(self.path, 'w') as jar:
            for name, value in data.items():
                jar.writestr(name, value)

    def check(self):
        return run.check_compilation(self.work, self.java, jar_compare.inventory(self.path))

    def test_annotation_processor_output_is_not_a_class(self):
        self.assertEqual(self.check(), {'java': 1, 'classes': 1, 'resources': 2})

    def test_wrong_source_tree_with_same_file_count(self):
        self.inputs.write_text(self.java[0].replace('/tree/', '/previous/') + '\n')
        with self.assertRaisesRegex(ValueError, '컴파일 입력'):
            self.check()

    def test_classes_from_previous_compile(self):
        with ZipFile(self.path, 'a') as jar:
            jar.writestr('Old.class', b'old')
        with self.assertRaisesRegex(ValueError, '생성 클래스'):
            self.check()

    def test_replaced_class_with_same_name(self):
        with ZipFile(self.path, 'w') as jar:
            jar.writestr('Main.class', b'stale')
            jar.writestr('META-INF/generated.json', b'{}')
            jar.writestr('messages.xml', b'<messages/>')
        with self.assertRaisesRegex(ValueError, 'target/classes'):
            self.check()

    def test_compiler_ran_twice_for_one_module_and_never_for_another(self):
        (self.work / 'a.cid').write_text('a' * 64)
        projects = {name: SimpleNamespace(gav=('group', name, '5.1.0')) for name in ('core', 'mvc')}
        lines = []
        for name in projects:
            lines.extend([f'[INFO] --- clean:3.2.0:clean (default-clean) @ {name} ---',
                          '[INFO] --- compiler:3.16.0:compile (default-compile) @ core ---',
                          f'[INFO] --- jar:3.4.1:jar (default-cli) @ {name} ---'])
        (self.work / 'a.log').write_text('\n'.join(lines))
        with self.assertRaisesRegex(ValueError, 'compile 실행 모듈'):
            run.check_build(self.work, 'a', projects)


class CopyTest(Workspace):
    def setUp(self):
        super().setUp()
        self.original = self.archive()

    def archive(self, *, data=b'payload', mode=0o755, skew=False):
        entry = ZipInfo('script.sh', (2026, 1, 1, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = (0o100000 | mode) << 16
        with ZipFile(self.path, 'w') as jar:
            jar.writestr(entry, data)
        if skew:
            # 같은 중앙 시각으로도 로컬 헤더만 2초 다를 수 있다.
            with self.path.open('r+b') as stream:
                stream.seek(10)
                stream.write(b'\x01')
        return jar_compare.inventory(self.path)

    def test_same_drift_in_both_copies_is_not_a_repeat(self):
        with self.assertRaisesRegex(ValueError, '파일 내용'):
            run.check_copy(self.original, self.archive(data=b'changed'), 1767225601)

    def test_dropped_execute_bit(self):
        with self.assertRaisesRegex(ValueError, '권한'):
            run.check_copy(self.original, self.archive(mode=0o644), 1767225601)

    def test_local_timestamp_skew(self):
        with self.assertRaisesRegex(ValueError, '시각'):
            run.check_copy(self.original, self.archive(skew=True), 1767225601)
