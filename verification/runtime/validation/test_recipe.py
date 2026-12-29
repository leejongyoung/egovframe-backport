import unittest
from xml.etree import ElementTree as ET

from tools import validation_inputs as vi
from verification.runtime.validation.recipe import center_inputs, ivy_inputs


class RecipeTest(unittest.TestCase):
    pom = (b'<project><groupId>org.egovframe.rte</groupId><artifactId>spring-modules-validation</artifactId>'
           b'<version>0.9</version></project>')
    module = {'pom.xml': pom, 'src/main/resources/META-INF/valang.tld': b'empty'}
    props = vi.EMBEDDED.replace('.xml', '.properties')
    field = vi.FIELD + '.class'
    binary = {vi.EMBEDDED: pom, props: b'artifactId=spring-modules-validation\ngroupId=org.egovframe.rte\nversion=0.9',
              field: b'original', 'META-INF/valang.tld': b'empty'}

    def test_matching_pom_does_not_excuse_stale_embedded_coordinates(self):
        stale = self.binary[self.props].replace(b'org.egovframe.rte', b'org.springmodules')
        with self.assertRaisesRegex(ValueError, 'pom.properties'):
            center_inputs(self.module, self.pom, {**self.binary, self.props: stale}, {self.field: b'original'})

    def test_resource_divergence_allowed_only_for_the_archived_binary(self):
        archived = {self.field: b'original', 'META-INF/valang.tld': b'None'}
        result = center_inputs(self.module, self.pom, self.binary, archived)
        self.assertEqual('different', result['pavlab_vs_git']['META-INF/valang.tld'])
        with self.assertRaisesRegex(ValueError, '리소스'):
            center_inputs(self.module, self.pom, {**self.binary, **archived}, archived)

    def test_same_class_paths_do_not_prove_byte_identity(self):
        with self.assertRaisesRegex(ValueError, '클래스'):
            center_inputs(self.module, self.pom, self.binary, {self.field: b'modified'})

    def test_artifact_configuration_is_not_the_dependency_or_eclipse_configuration(self):
        ivy = ET.fromstring('''<ivy-module><dependencies defaultconf="global->default">
            <dependency org="javax.servlet" name="servlet-api" rev="2.3">
                <artifact name="servlet-api" conf="test"/>
            </dependency>
            <dependency org="springframework" name="springframework" rev="2.0.3">
                <artifact name="spring" conf="global"/>
            </dependency></dependencies></ivy-module>''')
        eclipse = ET.fromstring('''<classpath>
            <classpathentry kind="lib" path="lib/global/servlet-api.jar"/>
            <classpathentry kind="lib" path="lib/global/spring.jar"/>
            </classpath>''')
        inputs = ivy_inputs(ivy, eclipse)
        self.assertEqual('springframework:springframework:2.0.3', inputs['spring']['ivy'])
        self.assertEqual('global->default', inputs['servlet-api']['dependency_conf'])
        self.assertEqual('test', inputs['servlet-api']['artifact_conf'])
        self.assertEqual('lib/global/servlet-api.jar', inputs['servlet-api']['eclipse_path'])
