from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verification.transition.starters.inventory import TRACING, artifact, declarations, managed, parse


class StarterInventoryTest(unittest.TestCase):
    def test_direct_version_wins_on_either_side_of_import(self):
        dep = '<groupId>io.micrometer</groupId><artifactId>micrometer-tracing</artifactId>'
        override = f'<dependency>{dep}<version>${{center}}</version></dependency>'
        imported = '''<dependency><groupId>io.micrometer</groupId><artifactId>micrometer-tracing-bom</artifactId>
            <version>1</version><type>pom</type><scope>import</scope></dependency>'''
        template = '''<project><properties><center>1-egov</center></properties>
            <dependencyManagement><dependencies>{}</dependencies></dependencyManagement></project>'''
        with TemporaryDirectory() as folder:
            repo = Path(folder)
            bom = artifact(repo, TRACING, '1', 'pom')
            bom.parent.mkdir(parents=True)
            bom.write_text(template.format(f'<dependency>{dep}<version>1</version></dependency>'))
            for deps in (override + imported, imported + override):
                entry = managed(parse(template.format(deps)), 'root', repo)['io.micrometer:micrometer-tracing']
                self.assertEqual((entry['version'], entry['origin']), ('1-egov', 'root'))

    def test_unmanaged_test_dependency_is_not_a_runtime_default(self):
        pom = parse('''<project><parent><groupId>org.egovframe.rte</groupId>
            <artifactId>egovframe-rte-root</artifactId></parent><dependencies>
            <dependency><groupId>a</groupId><artifactId>test</artifactId><scope>test</scope></dependency>
            <dependency><groupId>a</groupId><artifactId>processor</artifactId><optional>true</optional></dependency>
            </dependencies></project>''')
        test, processor = declarations(pom, {'beta': {'a:test': {'version': '1'}, 'a:processor': {'version': '2'}}, 'public': {}})
        self.assertEqual(test['scope'], 'test')
        self.assertIsNone(test['management']['public'])
        self.assertEqual((processor['scope'], processor['optional']), ('compile', True))
