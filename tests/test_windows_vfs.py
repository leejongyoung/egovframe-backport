from io import BytesIO
import unittest
import xml.etree.ElementTree as ET

from verification.runtime.controls import windows_vfs as vfs


def trace(arm, steps):
    return '\r\n'.join(f'EGOV_VFS {arm} {step}' for step in steps.split())


def report(log, *, arm='uri', failed=False, system='Windows Server 2025', method=vfs.METHOD):
    suite = ET.Element('testsuite', name=vfs.FILES, tests='1', skipped='0', failures='0', errors=str(int(failed)))
    props = ET.SubElement(suite, 'properties')
    for key, value in [('os.name', system), ('os.arch', 'amd64'), ('java.version', '1.8.0_504'),
                       ('vfs.arm', arm), ('test', vfs.CASE)]:
        ET.SubElement(props, 'property', name=key, value=value)
    case = ET.SubElement(suite, 'testcase', name=method, classname=vfs.FILES)
    if failed:
        ET.SubElement(case, 'error').text = 'private diagnostics'
    ET.SubElement(case, 'system-err').text = 'private path\n' + log
    return BytesIO(ET.tostring(suite))


class WindowsVfsTest(unittest.TestCase):
    def test_resolution_and_file_identity_failures_are_not_option_failures(self):
        for steps in ['resolve', 'resolve name create', 'resolve name create identity']:
            with self.subTest(steps=steps):
                xml = report(trace('absolute', steps), arm='absolute', failed=True)
                row = vfs.windows_case(xml, 'absolute', 1)
                self.assertEqual(steps.split()[-1], row['stage'])
                self.assertFalse(row['same_file_verified'])
                self.assertEqual('failed', row['status'])
                self.assertNotIn('private', str(row))

    def test_missing_and_replaced_authenticator_are_distinct_after_identity(self):
        for end, status in [('missing', 'created-without-authenticator'), ('different', 'different-authenticator')]:
            log = trace('path', 'resolve name create identity authenticator ' + end)
            row = vfs.terminal('path', log, 1)
            self.assertTrue(row['same_file_verified'])
            self.assertEqual(status, row['status'])

    def test_success_requires_complete_single_arm_and_consistent_junit_exit(self):
        passed = trace('uri', 'resolve name create identity authenticator passed')
        self.assertEqual('passed', vfs.windows_case(report(passed), 'uri', 0)['status'])
        for xml, code in [(report(passed, system='Linux'), 0), (report(passed, method='testCaching1'), 0),
                          (report(passed, arm='path'), 0), (report(passed, failed=True), 1), (report(passed), 1),
                          (report(passed.replace('uri identity', 'absolute identity')), 0),
                          (report(passed + '\n' + passed), 0), (report(passed.replace('uri passed', 'uri missing')), 0),
                          (report(trace('uri', 'resolve name create authenticator passed')), 0),
                          (report(trace('uri', 'resolve name create identity')), 0), (report(''), 0)]:
            with self.subTest(xml=xml.getvalue(), code=code), self.assertRaises(ValueError):
                vfs.windows_case(xml, 'uri', code)
