from io import BytesIO
from pathlib import PureWindowsPath
import unittest
import xml.etree.ElementTree as ET

from verification.runtime.controls import windows_vfs as vfs


MODULE = PureWindowsPath('D:/rt-tests/work dir/Foundation') / vfs.MODULE
REPO = PureWindowsPath('D:/rt-tests/repo')


def trace(arm, steps):
    return '\r\n'.join(f'EGOV_VFS {arm} {step}' for step in steps.split())


def report(log, *, arm='uri', failed=False, system='Windows Server 2025', method=vfs.METHOD,
           extra=(), native=True, assertion=False, frame=vfs.METHOD):
    suite = ET.Element('testsuite', name=vfs.FILES, tests='1', skipped='0',
                       failures=str(int(assertion)), errors=str(int(failed)))
    props = ET.SubElement(suite, 'properties')
    for key, value in [('os.name', system), ('os.arch', 'amd64'), ('java.version', '1.8.0_504'),
                       ('java.vendor', 'Temurin'), ('user.dir', str(MODULE)), ('maven.repo.local', str(REPO)),
                       ('java.class.path', f'{MODULE}\\target\\classes;{REPO / vfs.VFS_JAR}'),
                       ('vfs.arm', arm), ('test', vfs.CASE), *extra]:
        ET.SubElement(props, 'property', name=key, value=value)
    case = ET.SubElement(suite, 'testcase', name=method, classname=vfs.FILES)
    if failed or assertion:
        if assertion:
            issue = ET.SubElement(case, 'failure', type='java.lang.AssertionError', message='authenticator not retained')
        else:
            issue = ET.SubElement(case, 'error', type='org.apache.commons.vfs2.FileSystemException')
        issue.text = f'private diagnostics\n\tat {vfs.FILES}.{frame}(FilehandlingServiceTest.java:478)'
    prefix = trace(arm, 'windows') + '\r\n' if native else ''
    ET.SubElement(case, 'system-err').text = 'private path\n' + prefix + log
    return BytesIO(ET.tostring(suite))


class WindowsVfsTest(unittest.TestCase):
    def test_resolution_and_file_identity_failures_are_not_option_failures(self):
        for steps in ['resolve', 'resolve name create', 'resolve name create identity']:
            with self.subTest(steps=steps):
                xml = report(trace('absolute', steps), arm='absolute', failed=True)
                row = vfs.windows_case(xml, 'absolute', 1, MODULE, REPO)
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
        row = vfs.windows_case(report(passed), 'uri', 0, MODULE, REPO)
        self.assertEqual('passed', row['status'])
        self.assertTrue(row['same_file_verified'] and row['drive_uri_verified'])
        for xml, code in [(report(passed, system='Linux'), 0), (report(passed, method='testCaching1'), 0),
                          (report(passed, arm='path'), 0), (report(passed, failed=True), 1), (report(passed), 1),
                          (report(passed.replace('uri identity', 'absolute identity')), 0),
                          (report(passed + '\n' + passed), 0), (report(passed.replace('uri passed', 'uri missing')), 0),
                          (report(trace('uri', 'resolve name create authenticator passed')), 0),
                          (report(trace('uri', 'resolve name create identity')), 0), (report(''), 0)]:
            with self.subTest(xml=xml.getvalue(), code=code), self.assertRaises(ValueError):
                vfs.windows_case(xml, 'uri', code, MODULE, REPO)

    def test_windows_result_rejects_other_copies_and_non_native_markers(self):
        passed = trace('uri', 'resolve name create identity authenticator passed')
        for xml, module, repo in [
                (report(passed), PureWindowsPath('C:/rt-tests/work dir/Foundation') / vfs.MODULE, REPO),
                (report(passed), MODULE, REPO.parent / 'another'),
                (report(passed, extra=[('os.name', 'Windows Server 2025')]), MODULE, REPO),
                (report(passed, native=False), MODULE, REPO),
                (report(passed.replace('uri name', 'uri windows')), MODULE, REPO),
                (report(passed.replace('uri', 'other'), arm='other'), MODULE, REPO)]:
            arm = ET.fromstring(xml.getvalue()).find("properties/property[@name='vfs.arm']").get('value')
            with self.subTest(xml=xml.getvalue()), self.assertRaises(ValueError):
                vfs.windows_case(xml, arm, 0, module, repo)

    def test_authenticator_marker_requires_the_corresponding_junit_assertion(self):
        missing = trace('absolute', 'resolve name create identity authenticator missing')
        xml = report(missing, arm='absolute', assertion=True)
        row = vfs.windows_case(xml, 'absolute', 1, MODULE, REPO)
        self.assertEqual('created-without-authenticator', row['status'])
        self.assertEqual('java.lang.AssertionError', row['type'])
        for invalid in [report(missing, arm='absolute', failed=True),
                        report(missing, arm='absolute', assertion=True, frame='testCaching1')]:
            with self.assertRaises(ValueError):
                vfs.windows_case(invalid, 'absolute', 1, MODULE, REPO)

    def test_maven_status_rejects_another_build_or_incomplete_log(self):
        failure = f'Apache Maven {vfs.MAVEN} (revision)\n[INFO] BUILD FAILURE\n'
        for log, exit_code in [(failure, 0), (failure, 125), (failure * 2, 1),
                               (failure.replace(vfs.MAVEN, '3.8.8'), 1),
                               ('[INFO] BUILD SUCCESS\n', 0), (failure.splitlines()[0], 1)]:
            with self.subTest(log=log), self.assertRaises(ValueError):
                vfs.windows_log(log, exit_code)
