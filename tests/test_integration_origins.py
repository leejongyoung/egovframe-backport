import hashlib
import os
import unittest
import warnings
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools import integration_origins as origins


class IntegrationOriginsTests(unittest.TestCase):
    def test_surefire_must_use_selected_run_and_exported_jars(self):
        run = next(r for r in origins.classpath_parity.plan() if r.tool == 'Maven')
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'selected'
            folder = source / run.directory
            folder.mkdir(parents=True)
            jar = str(Path(tmp) / 'core.jar')
            (folder / origins.classpath_parity.CLASSPATH).write_text(jar, encoding='utf-8')
            suite = ET.Element('testsuite', name=origins.matrix.PACKAGE + 'IntegrationTest')
            props = ET.SubElement(suite, 'properties')
            for key in ('java.class.path', 'surefire.test.class.path'):
                ET.SubElement(props, 'property', name=key)

            def check(root, dependency):
                target = root / 'work' / 'target'
                for prop in props:
                    prop.set('value', os.pathsep.join([str(target / 'test-classes'), str(target / 'classes'),
                                                       dependency, '']))
                ET.ElementTree(suite).write(folder / f"TEST-{suite.get('name')}.xml")
                origins.check_paths(folder, run, {})

            check(source, jar)
            with self.assertRaisesRegex(ValueError, '시험 경로 불일치'):
                check(Path(tmp) / 'other', jar)
            with self.assertRaisesRegex(ValueError, '시험 경로 불일치'):
                check(source, str(Path(tmp) / 'trial.jar'))

    def test_selected_run_rejects_receipt_instead_of_classpath_and_hidden_trial(self):
        run = origins.classpath_parity.plan()[0]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / run.directory
            folder.mkdir()
            (folder / origins.classpath_parity.RECEIPT).touch()
            with self.assertRaisesRegex(ValueError, '시험 입력'):
                origins.selected_files(root, [run], {})
            (root / 'trial').mkdir()
            with self.assertRaisesRegex(ValueError, '실행 루트'):
                origins.selected_files(root, [run], {})

    def test_dependency_count_cannot_hide_repeated_or_wrong_version(self):
        def bom(second, version):
            return ET.fromstring(f'''<project xmlns="http://maven.apache.org/POM/4.0.0">
              <groupId>{origins.GROUP}</groupId><artifactId>{origins.BOM}</artifactId>
              <version>1</version><packaging>pom</packaging><dependencyManagement><dependencies>
              <dependency><groupId>{origins.GROUP}</groupId><artifactId>a</artifactId><version>1</version></dependency>
              <dependency><groupId>{origins.GROUP}</groupId><artifactId>{second}</artifactId>
                <version>{version}</version></dependency>
              </dependencies></dependencyManagement></project>''')

        for name, version in [('a', '1'), ('b', '2')]:
            with self.subTest(name=name, version=version), self.assertRaisesRegex(ValueError, 'BOM 관리'):
                origins.check_bom(bom(name, version), '1', ['a', 'b'])

    def test_only_code_is_counted_and_renames_are_not_matches(self):
        def sources(path, moved, eol):
            with ZipFile(path, 'w') as jar:
                jar.writestr('a/file.kt', b'fun f() {}')
                jar.writestr('a/file.groovy', b'class Example {}' + eol)
                jar.writestr(moved, b'class Moved {}')
                jar.writestr('a/messages.properties', eol)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            return origins.contents(path, digest, '1', 'sources', {})

        with TemporaryDirectory() as tmp:
            left = sources(Path(tmp) / 'left.jar', 'a/Moved.java', b'\n')
            right = sources(Path(tmp) / 'right.jar', 'b/Moved.java', b'\r\n')
        self.assertEqual(origins.compare(left, right),
                         {'equal': 1, 'changed': 1, 'reference_only': 1, 'center_only': 1, 'equal_module': 0})

    def test_created_by_is_not_used_for_class_major(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.jar'
            with ZipFile(path, 'w') as jar:
                jar.writestr('META-INF/MANIFEST.MF', 'Implementation-Version: 1\nCreated-By: JDK 17\n')
                jar.writestr('Test.class', b'\xca\xfe\xba\xbe\x00\x00\x004abc')
            summary = {'created_by': Counter(), 'class_major': Counter()}
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            origins.contents(path, digest, '1', 'classes', summary)
            self.assertEqual(summary['class_major'], {'52': 1})
            with self.assertRaisesRegex(ValueError, '버전 불일치'):
                origins.contents(path, digest, '2', 'classes', summary)

    def test_duplicate_source_path_cannot_mask_changes(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'duplicate.jar'
            with ZipFile(path, 'w') as jar, warnings.catch_warnings():
                warnings.filterwarnings('ignore', 'Duplicate name:')
                jar.writestr('Test.java', b'a')
                jar.writestr('Test.java', b'b')
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, '중복 항목'):
                origins.contents(path, digest, '1', 'sources', {})

    def test_public_file_presence_alone_is_not_a_match(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = [origins.relative(name, '5.5.20', suffix) for name, suffix in
                     [(origins.BOM, '.pom'), ('a', '.jar'), ('a', '-sources.jar')]]
            for path in paths:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(b'unpinned')
            with self.assertRaisesRegex(ValueError, '공개판 파일 목록 SHA-256 불일치'):
                origins.public_files(root, '5.5.20', ['a'], None)
