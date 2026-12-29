from importlib import import_module
import unittest
import xml.etree.ElementTree as ET


control = import_module('verification.runtime.controls.offline-io.run')


class OfflineInputTest(unittest.TestCase):
    def setUp(self):
        self.suite = ET.Element('testsuite', name=control.SUITE, tests='6', failures='0', skipped='0', errors='0')
        properties = ET.SubElement(self.suite, 'properties')
        self.props = {}
        for key, value in {'test': control.SELECTOR, 'os.name': 'Linux', 'os.arch': 'aarch64',
                           'java.specification.version': '17', 'basedir': '/tmp/control/' + control.MODULE.as_posix(),
                           'egov.offline.control': control.PATCH_SHA}.items():
            self.props[key] = ET.SubElement(properties, 'property', name=key, value=value)
        self.stream = ET.SubElement(self.suite, 'testcase', classname=control.SUITE, name='testIOUtils')
        for key in ('testCaching', 'testCaching1', 'testCaching3', 'testUserAuthentication', 'testLineIterator'):
            ET.SubElement(self.suite, 'testcase', classname=control.SUITE, name=key)

    def read(self):
        return control.outcomes(ET.tostring(self.suite))

    def test_matching_cases_without_control_provenance_are_not_evidence(self):
        self.suite.find('properties').remove(self.props['egov.offline.control'])
        with self.assertRaises(ValueError):
            self.read()

    def test_another_patch_or_selector_cannot_be_substituted(self):
        for key, value in [('egov.offline.control', '0' * 64), ('test', 'FilehandlingServiceTest')]:
            prop = self.props[key]
            previous = prop.get('value')
            prop.set('value', value)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.read()
            prop.set('value', previous)

    def test_duplicate_local_case_cannot_replace_the_stream_case(self):
        self.stream.set('name', 'testLineIterator')
        with self.assertRaises(ValueError):
            self.read()

    def test_skip_is_not_a_pass_even_if_totals_are_green(self):
        ET.SubElement(self.stream, 'system-out').text = 'log'
        self.assertEqual(self.read()['testIOUtils'], 'passed')
        ET.SubElement(self.stream, 'skipped')
        with self.assertRaises(ValueError):
            self.read()
        self.suite.set('skipped', '1')
        self.assertEqual(self.read()['testIOUtils'], 'skipped')

    def test_successful_retry_is_not_first_attempt_evidence(self):
        ET.SubElement(self.stream, 'flakyError')
        with self.assertRaises(ValueError):
            self.read()
