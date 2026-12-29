import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tools import tomcat_compare as tomcat


class TomcatComparisonTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name)
        self.row = dict(line='4.3.2', profile='line43', test_jdk='8', target='8',
                        servlet_api='javax.servlet:javax.servlet-api:4.0.1', scope='baseline')
        self.spring, self.baseline, self.previous = tomcat.PINS['line43']
        for version in (self.baseline, self.previous):
            folder = self.output / f'line43-{version}/surefire-reports'
            folder.mkdir(parents=True)
            name = 'org.egovframe.backport.TomcatTest'
            suite = ET.Element('testsuite', name=name, tests='3', failures='0', errors='0', skipped='0')
            props = ET.SubElement(suite, 'properties')
            for key, value in [('egov.line', self.row['line']), ('java.version', '1.8.0_514'),
                               ('egov.framework', self.spring), ('tomcat.version', version)]:
                ET.SubElement(props, 'property', name=key, value=value)
            for method in ('containerAndSpringUseTheSelectedServletApi', 'koreanPathAndQueryReachSpringAndReturnUtf8Text',
                           'unmappedPathReturnsNotFound'):
                ET.SubElement(suite, 'testcase', classname=name, name=method)
            ET.SubElement(suite.find('testcase'), 'system-out').text = (
                f'privateLog\nEGOV_TOMCAT_RUNTIME Apache Tomcat/{version} {self.spring}\n')
            path = folder / f'TEST-{name}.xml'
            ET.ElementTree(suite).write(path)
            if version == self.previous:
                self.path = path

    def test_maven_failure_overrides_green_reports(self):
        lines, ok = tomcat.compare(self.output, self.row, set())
        self.assertTrue(ok)
        self.assertNotIn('privateLog', '\n'.join(lines))
        lines, ok = tomcat.compare(self.output, self.row, {self.previous})
        self.assertFalse(ok)
        self.assertIn('비교 불가', '\n'.join(lines))

    def test_requested_version_cannot_substitute_for_loaded_server(self):
        tree = ET.parse(self.path)
        marker = tree.find('testcase/system-out')
        marker.text = marker.text.replace(self.previous, self.baseline)
        tree.write(self.path)
        lines, ok = tomcat.compare(self.output, self.row, set())
        self.assertFalse(ok)
        self.assertIn('실제 Tomcat', '\n'.join(lines))

    def test_jvm_patch_drift_prevents_comparison(self):
        tree = ET.parse(self.path)
        tree.find("properties/property[@name='java.version']").set('value', '1.8.0_512')
        tree.write(self.path)
        lines, ok = tomcat.compare(self.output, self.row, set())
        self.assertFalse(ok)
        self.assertIn('JVM 버전 불일치', '\n'.join(lines))

    def test_three_cases_are_not_enough_if_a_request_is_missing_or_skipped(self):
        tree = ET.parse(self.path)
        case = tree.findall('testcase')[-1]
        case.set('name', 'differentRequest')
        tree.write(self.path)
        self.assertFalse(tomcat.compare(self.output, self.row, set())[1])
        case.set('name', 'unmappedPathReturnsNotFound')
        ET.SubElement(case, 'skipped')
        tree.getroot().set('skipped', '1')
        tree.write(self.path)
        self.assertFalse(tomcat.compare(self.output, self.row, set())[1])
