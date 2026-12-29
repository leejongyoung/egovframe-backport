import hashlib
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import phase2, repeat_build


class RepeatBuildTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.left, self.right = self.root / 'a', self.root / 'b'
        names = ('base', 'mvc', 'boot', 'empty')
        modules = ''.join(f'<module>{name}</module>' for name in names)
        for source in (self.left, self.right):
            self.pom(source, 'root', f'<packaging>pom</packaging><modules>{modules}</modules>')
            for name in names:
                self.pom(source / name, name, '')
        digest = hashlib.sha256((self.left / 'pom.xml').read_bytes()).hexdigest()
        releases = self.root / 'artifacts/releases.csv'
        releases.parent.mkdir()
        rows = ['tag,commit,sha256']
        for tag in ('v4.3.1-Final', 'v5.1.0-Beta', *phase2.CURRENT.values()):
            rows.append(f'{tag},{"0" * 40},{digest}')
        releases.write_text('\n'.join(rows), encoding='ascii')

    def pom(self, module, name, body):
        module.mkdir(parents=True)
        (module / 'pom.xml').write_text(
            f'<project xmlns="{phase2.NS[""]}"><groupId>org.sample</groupId>'
            f'<artifactId>{name}</artifactId><version>1</version>{body}</project>', encoding='ascii')

    def jar(self, source, name, *, classifier='', year=2026, payload=b'x', pom=None):
        module = source / name
        target = module / 'target' / f'{name}-1{classifier}.jar'
        target.parent.mkdir(exist_ok=True)
        with ZipFile(target, 'w') as output:
            date = (year, 1, 1, 0, 0, 0)
            output.writestr(ZipInfo(f'META-INF/maven/org.sample/{name}/pom.xml', date),
                            (module / 'pom.xml').read_bytes() if pom is None else pom)
            output.writestr(ZipInfo('sample.class', date), payload)
        return target

    def compare(self, module=None):
        return repeat_build.compare('line51', self.left, self.right, module, root=self.root)

    def test_missing_in_either_or_both_is_not_an_identical_pair(self):
        for source in (self.left, self.right):
            self.jar(source, 'base')
            self.jar(source, 'empty', classifier='-sources')
        self.jar(self.left, 'mvc')
        self.jar(self.right, 'boot')
        result = self.compare()
        self.assertEqual((result['expected'], result['compared'], result['identical'], result['missing']),
                         (4, 1, 1, 3))
        self.assertEqual([r['status'] for r in result['jars']],
                         ['identical', 'missing-right', 'missing-left', 'missing-both'])
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_changed_zip_time_is_distinct_from_changed_bytecode(self):
        self.jar(self.left, 'base')
        self.jar(self.right, 'base', year=2025)
        self.jar(self.left, 'mvc')
        self.jar(self.right, 'mvc', payload=b'y')
        result = self.compare('base')
        self.assertEqual((result['expected'], result['different'], result['identical']), (1, 1, 0))
        row, = result['jars']
        self.assertEqual(row['changed_payloads'], [])
        self.assertEqual(row['zip_changes']['changed_counts']['date_time'], 2)
        self.assertEqual(self.compare('mvc')['jars'][0]['changed_payloads'], ['classes'])

    def test_reused_inode_is_not_independent(self):
        original = self.jar(self.left, 'base')
        other = self.right / 'base/target' / original.name
        other.parent.mkdir()
        other.hardlink_to(original)
        with self.assertRaisesRegex(ValueError, '재사용'):
            self.compare()

    def compilation(self, source):
        jar = self.jar(source, 'base')
        module = jar.parent.parent
        java = module / 'src/main/java/sample.java'
        java.parent.mkdir(parents=True)
        java.write_text('class sample {}')
        classes = jar.parent / 'classes'
        classes.mkdir()
        (classes / 'sample.class').write_bytes(b'x')
        status = jar.parent / 'maven-status/maven-compiler-plugin/compile/default-compile'
        status.mkdir(parents=True)
        (status / 'inputFiles.lst').write_text(f'{java}\n')
        (status / 'createdFiles.lst').write_text('sample.class\n')
        row, = repeat_build.selected(repeat_build.projects(source, repeat_build.sha256(source / 'pom.xml')), 'base')
        return row, repeat_build.observe(source, row, set()), status

    def test_copied_compiler_record_detected_even_for_byte_identical_jars(self):
        _, _, first = self.compilation(self.left)
        row, jar, second = self.compilation(self.right)
        (second / 'inputFiles.lst').write_bytes((first / 'inputFiles.lst').read_bytes())
        with self.assertRaisesRegex(ValueError, '컴파일 입력'):
            repeat_build._compiler_outputs(self.right, row, jar)

    def test_detects_shared_or_stale_classes_behind_distinct_jars(self):
        self.compilation(self.left)
        row, jar, _ = self.compilation(self.right)
        name = 'base/target/classes/sample.class'
        output = self.right / name
        output.write_bytes(b'stale')
        with self.assertRaisesRegex(ValueError, '기본 JAR 내용'):
            repeat_build._compiler_outputs(self.right, row, jar)
        output.unlink()
        output.hardlink_to(self.left / name)
        with self.assertRaisesRegex(ValueError, '독립 사본'):
            repeat_build._compiler_outputs(self.right, row, jar)

    def test_reactor_dependency_must_belong_to_same_run(self):
        self.compilation(self.left)
        row, _, status = self.compilation(self.right)
        other = self.left / 'base/target/base-1.jar'
        (status / 'dependencies.lst').write_text(f'classpath:{other}\t{other.stat().st_size}:1\n')
        with self.assertRaisesRegex(ValueError, '다른 빌드'):
            repeat_build._dependencies(self.right, [row])

    def test_mismatched_module_or_embedded_pom_is_not_comparable(self):
        self.jar(self.left, 'mvc', pom=b'<project/>')
        with self.assertRaisesRegex(ValueError, '내장 POM'):
            self.compare()
        with (self.right / 'boot/pom.xml').open('ab') as stream:
            stream.write(b'<!-- different -->')
        with self.assertRaisesRegex(ValueError, 'POM 해시'):
            self.compare('base')

    def test_extraction_rejects_changed_non_pom_source(self):
        source = self.root / 'Example.java'
        source.write_bytes(b'class B {}')
        archive = self.root / 'source.tar'
        with tarfile.open(archive, 'w') as output:
            output.add(source, arcname=source.name)
        original = hashlib.sha1(b'blob 10\0class A {}').hexdigest()
        with self.assertRaisesRegex(ValueError, '추출 파일 불일치'):
            repeat_build.extract(archive, self.root / 'source', {source.name: (False, original)})

    def test_executable_mode_loss_is_rejected_even_with_matching_blob(self):
        archive = self.root / 'source.tar'
        with tarfile.open(archive, 'w') as output:
            entry = tarfile.TarInfo('run.sh')
            entry.mode = 0o644
            output.addfile(entry)
        empty = hashlib.sha1(b'blob 0\0').hexdigest()
        with self.assertRaisesRegex(ValueError, '아카이브 실행 권한 불일치'):
            repeat_build.extract(archive, self.root / 'source', {'run.sh': (True, empty)})

    def test_cache_writes_are_private_and_seed_changes_are_visible(self):
        seed = self.root / 'seed'
        seed.mkdir()
        (seed / 'a.jar').write_bytes(b'a')
        left, right = self.left / 'cache', self.right / 'cache'
        before = repeat_build.copy_seed(seed, left)
        (left / 'a.jar').write_bytes(b'local')
        self.assertEqual((seed / 'a.jar').read_bytes(), b'a')
        (seed / 'a.jar').write_bytes(b'b')
        self.assertNotEqual(before, repeat_build.copy_seed(seed, right))
        self.assertEqual((left / 'a.jar').read_bytes(), b'local')
