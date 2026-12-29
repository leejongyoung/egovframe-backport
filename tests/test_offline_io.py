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

    def test_full_suite_rejects_other_run_or_input(self):
        props = self.suite.find('properties')
        props.remove(self.props['test'])
        props.remove(self.props['egov.offline.control'])
        required = {'egov.offline.pair': 'run-a', 'egov.offline.input': 'a' * 64}
        for name, value in required.items():
            ET.SubElement(props, 'property', name=name, value=value)
        self.suite.set('skipped', '1')
        ET.SubElement(self.stream, 'skipped', message='another reason')
        reasons = {}
        control.suite_cases(self.suite, control.SUITE, required, reasons)
        self.assertEqual(reasons, {control.STREAM: 'another reason'})
        for name in required:
            with self.subTest(name=name), self.assertRaises(ValueError):
                control.suite_cases(self.suite, control.SUITE, {**required, name: 'other'})

    def test_successful_retry_is_not_first_attempt_evidence(self):
        ET.SubElement(self.stream, 'flakyError')
        with self.assertRaises(ValueError):
            self.read()

    def test_external_error_requires_the_original_host_and_stream_call(self):
        error = ET.SubElement(self.stream, 'error', type='java.net.UnknownHostException', message='commons.apache.org')
        error.text = f'\tat {control.SUITE}.testIOUtils(FilehandlingServiceTest.java:503)\n'
        with self.assertRaises(ValueError):
            control.external_failure(self.suite, 502)
        error.set('message', 'another.example')
        with self.assertRaises(ValueError):
            control.external_failure(self.suite, 503)

    def test_nested_class_cannot_supply_selected_case(self):
        self.stream.set('classname', control.SUITE + '$Nested')
        with self.assertRaises(ValueError):
            self.read()


class OfflineComparisonTest(unittest.TestCase):
    def setUp(self):
        self.local = control.SUITE + '#testLineIterator'
        self.windows = {'Files#onlyOnWindows'}
        self.original = {control.STREAM: 'error', self.local: 'passed', 'Files#onlyOnWindows': 'skipped'}
        self.control = {**self.original, control.STREAM: 'passed'}

    def compare(self):
        return control.comparison(self.original, self.control, self.windows)

    def test_only_external_input_changes_result(self):
        result = self.compare()
        self.assertTrue(result['matches'])
        self.assertEqual(result['changed'], {control.STREAM: ('error', 'passed')})
        self.assertEqual(result['unchanged'], 2)

    def test_equal_totals_cannot_mask_renamed_method(self):
        self.control['Other#testLineIterator'] = self.control.pop(self.local)
        with self.assertRaises(ValueError):
            self.compare()

    def test_skip_moving_to_local_input_invalidates_delta(self):
        self.control.update({self.local: 'skipped', 'Files#onlyOnWindows': 'passed'})
        result = self.compare()
        self.assertFalse(result['matches'])
        self.assertEqual(result['unexpected'].keys(), {self.local, 'Files#onlyOnWindows'})

    def test_same_skips_with_wrong_reason_are_not_windows_evidence(self):
        reasons = {'Files#onlyOnWindows': 'Disabled on operating system: Linux'}
        before = dict(cases=self.original, skip_reasons=reasons, maven_exit=1)
        after = dict(cases=self.control, skip_reasons=reasons, maven_exit=0)
        self.assertTrue(control.pair_result(before, after, self.windows)['comparison']['matches'])
        for message in (None, 'file system unavailable'):
            reasons['Files#onlyOnWindows'] = message
            with self.subTest(message=message):
                self.assertFalse(control.pair_result(before, after, self.windows)['comparison']['matches'])

    def test_passing_control_cases_do_not_override_maven_failure(self):
        reasons = {'Files#onlyOnWindows': control.SKIP_REASON}
        before = dict(cases=self.original, skip_reasons=reasons, maven_exit=1)
        after = dict(cases=self.control, skip_reasons=reasons, maven_exit=1)
        self.assertFalse(control.pair_result(before, after, self.windows)['comparison']['matches'])

    def test_matching_local_failures_do_not_count_as_success(self):
        self.control[self.local] = self.original[self.local] = 'failure'
        self.assertFalse(self.compare()['matches'])
