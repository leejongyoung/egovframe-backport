import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import manifest_build


class ManifestBuildTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_binding_uses_jar_lifecycle_and_its_own_archiver_dependency(self):
        def component(role, version):
            return (f'<component><role-hint>{role}</role-hint><configuration><lifecycles><lifecycle>'
                    '<id>default</id><phases><package>org.apache.maven.plugins:maven-jar-plugin:'
                    f'{version}:jar</package></phases></lifecycle></lifecycles></configuration></component>')

        lib = self.root / 'lib'
        lib.mkdir()
        with ZipFile(lib / 'maven-core-3.9.12.jar', 'w') as archive:
            archive.writestr('META-INF/maven/org.apache.maven/maven-core/pom.properties', 'version=3.9.12\n')
            archive.writestr('META-INF/plexus/default-bindings.xml', '<component-set><components>'
                             + component('maven-plugin', '3.5.0') + component('jar', '3.4.1')
                             + '</components></component-set>')
        base = self.root / 'org/apache/maven/plugins/maven-jar-plugin/3.4.1'
        base.mkdir(parents=True)
        with ZipFile(base / 'maven-jar-plugin-3.4.1.jar', 'w') as archive:
            archive.writestr('META-INF/maven/plugin.xml', '<plugin><artifactId>maven-jar-plugin</artifactId>'
                             '<version>3.4.1</version><dependencies><dependency><groupId>org.apache.maven</groupId>'
                             '<artifactId>maven-archiver</artifactId><version>3.6.2</version>'
                             '</dependency></dependencies></plugin>')
        self.assertEqual(manifest_build.bindings(self.root, self.root), ('3.9.12', '3.4.1', '3.6.2'))

    def test_does_not_credit_another_build_or_count_sources_as_an_output(self):
        target = self.root / 'module/target/lib-1.jar'
        executions = ['[INFO] --- compiler:3.14.0:compile (default-compile) @ lib ---',
                      '[INFO] --- jar:3.5.0:jar (default-jar) @ lib ---']
        for output in (self.root / 'other/target/lib-1.jar', target.with_name('lib-1-sources.jar')):
            with self.subTest(output=output), self.assertRaises(ValueError):
                manifest_build.executions([*executions, f'[INFO] Building jar: {output}'], '3.5.0', {'lib': target})
        with self.assertRaises(ValueError):
            manifest_build.executions([*executions, f'[INFO] Building jar: {target}'], '3.4.1', {'lib': target})

    def test_absent_release_and_multiple_manifest_paths(self):
        jar = self.root / 'validation.jar'
        raw = b'Manifest-Version: 1.0\r\nBuild-Jdk-Spec: 1.8\r\nCreated-By: Maven JAR Plugin 3.5.0\r\n\r\n'
        with ZipFile(jar, 'w') as archive:
            archive.writestr('META-INF/MANIFEST.MF', raw)
        self.assertEqual(manifest_build.manifest(jar)[1:], ('3.5.0', '1.8', None))
        with ZipFile(jar, 'a') as archive:
            archive.writestr('meta-inf/manifest.mf', raw)
        with self.assertRaises(ValueError):
            manifest_build.manifest(jar)
