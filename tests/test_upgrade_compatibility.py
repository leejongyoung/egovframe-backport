import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import upgrade_compatibility as upgrade


class UpgradeCompatibilityTests(unittest.TestCase):
    def test_property_without_an_active_import_is_not_a_managed_release(self):
        pom = '''<project xmlns="http://maven.apache.org/POM/4.0.0">
          <groupId>org.springframework.boot</groupId><artifactId>spring-boot-dependencies</artifactId>
          <version>4.1.3</version><packaging>pom</packaging>
          <properties><spring-framework.version>7.0.11</spring-framework.version></properties>
          <dependencyManagement><dependencies><dependency>
            <groupId>org.springframework</groupId><artifactId>spring-framework-bom</artifactId>
            <version>${spring-framework.version}</version><type>pom</type><scope>test</scope>
          </dependency></dependencies></dependencyManagement></project>'''
        with self.assertRaisesRegex(ValueError, 'BOM 참조'):
            upgrade.managed(pom, (upgrade.BOOT, 'spring-boot-dependencies', '4.1.3'))

    def test_wrong_module_version_duplicate_and_import_are_not_direct_jars(self):
        wrapper = '''<project xmlns="http://maven.apache.org/POM/4.0.0">
          <groupId>org.springframework</groupId><artifactId>spring-framework-bom</artifactId>
          <version>7.0.11</version><packaging>pom</packaging>
          <dependencyManagement><dependencies>{}</dependencies></dependencyManagement></project>'''
        entry = '''<dependency><groupId>org.springframework</groupId><artifactId>spring-core</artifactId>
          <version>7.0.11</version></dependency>'''
        gav = ('org.springframework', 'spring-framework-bom', '7.0.11')
        for content in (entry.replace('7.0.11', '7.0.12'), entry * 2,
                        entry.replace('spring-core', 'spring-framework-bom').replace(
                            '</dependency>', '<type>pom</type><scope>import</scope></dependency>')):
            with self.subTest(content=content), self.assertRaisesRegex(ValueError, '좌표'):
                upgrade.managed(wrapper.format(content), gav)

    def test_class_lookup_distinguishes_packages_and_rejects_shadowing(self):
        stream = BytesIO()
        with ZipFile(stream, 'w') as jar:
            jar.writestr('org/springframework/boot/jdbc/autoconfigure/DataSourceAutoConfiguration.class',
                         bytes.fromhex('cafebabe 0000 003d'))
        classes = {}
        upgrade.inspect_jar(stream.getvalue(), 'spring-boot-jdbc', classes)
        self.assertEqual(classes, {'boot.jdbc.autoconfigure.DataSourceAutoConfiguration': ('spring-boot-jdbc', 61)})
        with self.assertRaisesRegex(ValueError, '중복'):
            upgrade.inspect_jar(stream.getvalue(), 'other', classes)

    def test_unpinned_version_and_changed_files_do_not_select_other_releases(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            read = upgrade.reader([repo], False)
            gav = (upgrade.BOOT, 'spring-boot-dependencies', '4.1.4')
            path = repo / 'org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'<project/>')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                read(gav, '.pom')
            with self.assertRaisesRegex(ValueError, '고정한 공개 자료 없음'):
                read((*gav[:2], '4.1.4-SNAPSHOT'), '.pom')
            with self.assertRaisesRegex(ValueError, '캐시 누락'):
                read((*gav[:2], '4.1.3'), '.pom')
