import hashlib
import os
import tempfile
import unittest
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools import web_compatibility as compat, web_sample


class WebCompatibilityTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / web_sample.DEV.tag
        self.target = self.project / 'target'
        self.reports = self.target / 'surefire-reports'
        self.reports.mkdir(parents=True)
        (self.project / 'pom.xml').write_bytes(b'<project/>')

    def test_matching_embedded_pom_is_not_enough_for_pristine_checkout(self):
        dev = web_sample.DEV
        archive = self.root / f'{dev.commit}.zip'
        prefix = f'egovframe-web-sample-{dev.commit}/'
        with ZipFile(archive, 'w') as source:
            source.writestr(prefix + 'pom.xml', b'<project/>')
            source.writestr(prefix + 'src/MockMvcTest.java', b'original')
        pin = replace(dev, size=archive.stat().st_size, sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        source = self.project / 'src/MockMvcTest.java'
        source.parent.mkdir()
        with patch.object(web_sample, 'DEV', pin), patch.object(web_sample, 'DEV_WORK', self.root):
            source.write_bytes(b'modified')
            with self.assertRaisesRegex(ValueError, 'MockMvcTest.java'):
                compat.check_source(self.project)
            source.write_bytes(b'original')
            (self.project / 'pom-tests.xml').write_bytes(b'<project/>')
            with self.assertRaisesRegex(ValueError, 'pom-tests.xml'):
                compat.check_source(self.project)

    def reports_for(self, jars, **overrides):
        cp = os.pathsep.join([str(self.target / 'test-classes'), str(self.target / 'classes'),
                              *sorted(compat.RUNTIME), *jars])
        for name in web_sample.DEV_TESTS:
            suite = ET.Element('testsuite', name=name)
            properties = ET.SubElement(suite, 'properties')
            values = {'basedir': str(self.project), 'java.class.path': cp, 'surefire.test.class.path': cp}
            for key, value in (values | overrides).items():
                ET.SubElement(properties, 'property', name=key, value=value)
            path = self.reports / f'TEST-{name}.xml'
            ET.ElementTree(suite).write(path)
        return path

    def test_el_api_alone_and_old_test_workarounds_are_not_evidence(self):
        jars = list(compat.TEST_PATH)
        for wrong in ([jar for jar in jars if jar != 'jakarta.el-4.0.2.jar'],
                      jars + ['expressly-5.0.0.jar'], jars + ['jakarta.servlet-api-5.0.0.jar'],
                      jars + ['jakarta.servlet-api-6.0.0.jar']):
            with self.subTest(wrong=wrong):
                self.reports_for(wrong)
                with self.assertRaisesRegex(ValueError, '의존성'):
                    compat.check_classpath(self.project)
        for override in ({'jakarta.servlet-api.version': '6.0.0'}, {'skipTests': 'true'}):
            self.reports_for(jars, **override)
            with self.assertRaisesRegex(ValueError, '생략|강제'):
                compat.check_classpath(self.project)

    def test_one_different_jvm_or_report_from_another_build_fails(self):
        path = self.reports_for(compat.TEST_PATH)
        report = ET.parse(path)
        report.find("./properties/property[@name='java.class.path']").set('value', 'other.jar')
        report.write(path)
        with self.assertRaisesRegex(ValueError, '경로'):
            compat.check_classpath(self.project)
        self.reports_for(compat.TEST_PATH, basedir=str(self.root / 'previous'))
        with self.assertRaisesRegex(ValueError, '경로'):
            compat.check_classpath(self.project)

    def package(self, extra=None, marker=None, pom=b'<project/>'):
        with ZipFile(self.target / compat.WAR, 'w') as war:
            war.writestr(compat.POM, pom)
            war.writestr(compat.CONTROLLER, b'controller')
            for name in [*sorted(compat.RUNTIME), 'jakarta.servlet.jsp.jstl-api-2.0.0.jar', *([extra] if extra else [])]:
                data = BytesIO()
                with ZipFile(data, 'w') as jar:
                    jar.writestr(marker if name == extra else 'META-INF/MANIFEST.MF', b'content')
                war.writestr('WEB-INF/lib/' + name, data.getvalue())

    def test_war_allows_jstl_but_not_servlet_or_renamed_el(self):
        self.package()
        self.assertEqual(compat.check_war(self.project), len(compat.RUNTIME) + 1)
        for jar, marker in [('jakarta.servlet-api-5.0.0.jar', 'META-INF/MANIFEST.MF'),
                            ('combined.jar', 'jakarta/servlet/ServletConnection.class'),
                            ('renamed.jar', 'com/sun/el/ExpressionFactoryImpl.class')]:
            with self.subTest(jar=jar):
                self.package(jar, marker)
                with self.assertRaisesRegex(ValueError, jar):
                    compat.check_war(self.project)

    def test_center_run_rejects_a_different_runtime_jar_even_with_the_expected_filename(self):
        mvc = 'egovframe-rte-ptl-mvc-5.1.0.jar'
        self.package()
        with self.assertRaisesRegex(ValueError, mvc):
            compat.check_war(self.project, {mvc: (self.root / mvc, hashlib.sha256(b'other build').hexdigest())})

    def test_center_run_rejects_a_test_dependency_from_another_cache(self):
        mvc = 'egovframe-rte-ptl-mvc-5.1.0.jar'
        self.reports_for(compat.TEST_PATH)
        with self.assertRaisesRegex(ValueError, '캐시 경로'):
            compat.check_classpath(self.project, {mvc: (self.root / mvc, 'unused')})

    def test_wrong_pom_in_otherwise_matching_war_is_rejected(self):
        self.package(pom=b'<project><skipTests>true</skipTests></project>')
        with self.assertRaisesRegex(ValueError, 'POM'):
            compat.check_war(self.project)
