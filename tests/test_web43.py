import hashlib
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools import checksums, web43, web_sample


ORIGINAL = (b'<project>\r\n<version>1.0.0</version><properties>'
            b'<org.egovframe.rte.version>4.3.0</org.egovframe.rte.version>'
            b'<spring.maven.artifact.version>5.3.37</spring.maven.artifact.version>'
            b'</properties><!-- 4.3.0 5.3.37 --></project>\r\n')
MVC = checksums.jar_path('org.egovframe.rte', 'org.egovframe.rte.ptl.mvc', '4.3.2')
TEST = checksums.jar_path('org.springframework', 'spring-test', '5.3.39-egov.2')


def jar_with(path):
    data = BytesIO()
    with ZipFile(data, 'w') as jar:
        jar.writestr(path, b'content')
    return data.getvalue()


class Web43Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name).resolve()
        self.repository = self.run / 'maven'
        self.project = self.run / web43.SAMPLE.tag
        self.target = self.project / 'target'
        self.derived = web43.derive(ORIGINAL)

    def test_derived_pom_cannot_hide_an_edited_original_or_test(self):
        data = BytesIO()
        sample = web43.SAMPLE
        prefix = f'egovframe-web-sample-{sample.commit}/'
        with ZipFile(data, 'w') as archive:
            archive.comment = sample.commit.encode()
            archive.writestr(prefix + 'pom.xml', ORIGINAL)
            archive.writestr(prefix + 'src/test/MapperTest.java', b'original')
        with ZipFile(data) as archive:
            web_sample.extract(archive, sample, self.project)
            (self.project / web43.DERIVED).write_bytes(self.derived)
            self.assertEqual(web43.check_source(self.project, archive),
                             ORIGINAL.replace(b'4.3.0', b'4.3.2', 1).replace(b'5.3.37', b'5.3.39-egov.2', 1))
            for name, changed in [('pom.xml', self.derived), ('src/test/MapperTest.java', b'changed'),
                                  (web43.DERIVED, self.derived + b'<skipTests>true</skipTests>')]:
                path = self.project / name
                original = path.read_bytes()
                path.write_bytes(changed)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    web43.check_source(self.project, archive)
                path.write_bytes(original)

    def reports(self, jars):
        reports = self.target / 'surefire-reports'
        reports.mkdir(parents=True, exist_ok=True)
        cp = os.pathsep.join(map(str, [self.target / 'test-classes', self.target / 'classes',
                                      *(self.repository / path for path in jars)]))
        for name in web_sample.TESTS:
            suite = ET.Element('testsuite', name=name)
            props = ET.SubElement(suite, 'properties')
            for key, value in {'basedir': str(self.project), 'maven.repo.local': str(self.repository),
                               'java.class.path': cp, 'surefire.test.class.path': cp, 'reuseForks': 'false'}.items():
                ET.SubElement(props, 'property', name=key, value=value)
            ET.ElementTree(suite).write(reports / f'TEST-{name}.xml')

    def test_rejects_mixed_spring_and_relabelled_runtime_in_surefire(self):
        jars = [MVC, TEST, web43.SERVLET]
        expected = {path: hashlib.sha256(path.name.encode()).hexdigest() for path in (MVC, TEST)}
        for path in jars:
            file = self.repository / path
            file.parent.mkdir(parents=True)
            file.write_bytes(path.name.encode())
        self.reports([*jars, checksums.jar_path('org.springframework', 'spring-core', '5.3.37')])
        with self.assertRaisesRegex(ValueError, '좌표'):
            web43.check_classpath(self.project, self.repository, expected)
        self.reports(jars)
        (self.repository / MVC).write_bytes(b'4.3.0')
        with self.assertRaisesRegex(ValueError, '센터 JAR'):
            web43.check_classpath(self.project, self.repository, expected)

    def test_war_must_match_derived_pom_and_center_jars_not_just_names(self):
        controller = self.target / 'classes' / web43.CONTROLLER
        controller.parent.mkdir(parents=True)
        controller.write_bytes(b'controller')
        for name in web43.WEB_FILES:
            path = self.project / 'src/main/webapp' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'page')
        mvc = jar_with('Controller.class')
        api = jar_with('javax/servlet/Servlet.class')
        (self.run / 'javaee-api.jar').write_bytes(api)
        expected = {MVC: hashlib.sha256(mvc).hexdigest()}
        classpath = {name: self.run / name for name in [MVC.name, TEST.name, 'javaee-api.jar']}

        def check(pom, libs):
            with ZipFile(self.target / web43.WAR, 'w') as war:
                war.writestr(web43.POM, pom)
                war.writestr('WEB-INF/classes/' + web43.CONTROLLER, b'controller')
                for name in web43.WEB_FILES:
                    war.writestr(name, b'page')
                for name, data in libs.items():
                    war.writestr('WEB-INF/lib/' + name, data)
            return web43.check_war(self.project, self.derived, expected, classpath)

        self.assertEqual(check(self.derived, {MVC.name: mvc, 'javaee-api.jar': api}), (2, ['javaee-api.jar']))
        for pom, libs, error in [(ORIGINAL, {MVC.name: mvc}, 'POM'), (self.derived, {}, '누락'),
                                 (self.derived, {MVC.name: api}, 'JAR 불일치'),
                                 (self.derived, {MVC.name: mvc, TEST.name: api}, '시험 전용')]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                check(pom, libs)
