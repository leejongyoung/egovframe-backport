import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from verification.transition.access import owners


class AccessTransitionTest(unittest.TestCase):
    def test_management_optional_and_test_do_not_supply_compile_classes(self):
        def dependency(name, flags=''):
            return (f'<dependency><groupId>org.springframework.security</groupId>'
                    f'<artifactId>spring-security-{name}</artifactId><version>7.1.4</version>{flags}</dependency>')

        pom = owners.parse(f'''<project>
            <dependencyManagement><dependencies>{dependency('access')}</dependencies></dependencyManagement>
            <dependencies>{dependency('web')}{dependency('access', '<optional>true</optional>')}
            {dependency('test', '<scope>test</scope>')}</dependencies></project>''')
        self.assertEqual(list(owners.dependencies(pom)), [('org.springframework.security:spring-security-web', '7.1.4')])

    def test_duplicate_class_cannot_be_attributed_to_first_jar(self):
        with TemporaryDirectory() as root:
            jars = {key: Path(root) / f'{key}.jar' for key in ('web', 'access')}
            for path in jars.values():
                with ZipFile(path, 'w') as jar:
                    jar.writestr('example/Metadata.class', b'')
            with self.assertRaisesRegex(ValueError, 'example.Metadata'):
                owners.owners(['example.Metadata'], jars)

    def test_classpath_rejects_unexpected_module_and_same_name_different_bytes(self):
        with TemporaryDirectory() as root:
            cp = Path(root) / 'classpath.txt'
            core = Path(root) / 'spring-security-core-7.1.4.jar'
            access = Path(root) / 'spring-security-access-7.1.4.jar'
            core.write_bytes(b'core')
            access.write_bytes(b'access')
            expected = {core.name: owners.digest(core)}
            cp.write_text(os.pathsep.join(map(str, (core, access))), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '클래스 경로'):
                owners.check_classpath(cp, expected)
            cp.write_text(str(core), encoding='utf-8')
            core.write_bytes(b'different')
            with self.assertRaisesRegex(ValueError, '해시'):
                owners.check_classpath(cp, expected)
