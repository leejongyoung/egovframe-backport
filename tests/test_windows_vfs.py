import base64
import hashlib
from io import BytesIO
import os
from pathlib import PureWindowsPath
import unittest
import xml.etree.ElementTree as ET

from verification.runtime.controls import windows_vfs as vfs


MODULE = PureWindowsPath('D:/rt-tests/work dir/Foundation') / vfs.MODULE
REPO = PureWindowsPath('D:/rt-tests/repo')
URI = 'roundtrip/%ED%95%9C%EA%B8%80%20%EC%9E%90%EB%A3%8C/%EC%9B%90%EB%B3%B8%20%2350%25.txt'
DATA = '한글 원본\nnative-file\nabsolute-name\nvfs-uri\nescaped-uri\n'.encode('utf-8')


def trace(arm, steps, *, local=False):
    base = 'file:/tmp/work%20dir' if local else f'file:/D:/rt-tests/work%20dir/Foundation/{vfs.MODULE}'
    markers = [f'case={vfs.CASE}'] if local else []
    if steps.startswith('resolve'):
        markers.extend(['seed', 'native-file', 'absolute-name', 'vfs-uri', 'escaped-uri',
                        f'file={base}/{URI},{base64.b64encode(DATA).decode("ascii")}'])
    for step in steps.split():
        if step == 'authenticator':
            markers.append(f'file={base}/testfolder/file1.txt,')
        markers.append(step)
    return '\r\n'.join(f'EGOV_VFS {arm} {step}' for step in markers)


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
            log = trace('path', 'resolve name create identity authenticator ' + end, local=True)
            row = vfs.terminal('path', log, 1)
            self.assertTrue(row['same_file_verified'])
            self.assertEqual(status, row['status'])

    def test_roundtrip_survives_a_later_resolution_error_but_not_an_incomplete_read(self):
        xml = report(trace('uri', 'resolve'), failed=True)
        row = vfs.windows_case(xml, 'uri', 1, MODULE, REPO)
        self.assertEqual(vfs.CASE, row['case'])
        self.assertEqual({'roundtrip': {'path': 'roundtrip/한글 자료/원본 #50%.txt', 'uri_path': URI,
                                        'bytes': len(DATA), 'sha256': hashlib.sha256(DATA).hexdigest(),
                                        'forms': ['native-file', 'absolute-name', 'vfs-uri', 'escaped-uri']}},
                         row['files'])
        xml = report(trace('uri', 'seed native-file absolute-name vfs-uri escaped-uri'), failed=True)
        failed = vfs.windows_case(xml, 'uri', 1, MODULE, REPO)
        self.assertEqual('escaped-uri', failed['stage'])
        self.assertEqual({}, failed['files'])

    def test_uri_escaping_drive_and_payload_must_identify_both_files(self):
        passed = trace('uri', 'resolve name create identity authenticator passed')
        for before, after in [('%23', '#'), ('%25', '%2525'), ('%20', '+'), ('%ED%95%9C', '%ED%95%9D'),
                              ('file:/D:', 'file:/C:'), (base64.b64encode(DATA).decode('ascii'), 'AA=='),
                              ('uri escaped-uri', 'uri vfs-uri'), ('file1.txt,', 'file2.txt,'),
                              ('file1.txt,', 'file1.txt,AA==')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                vfs.windows_case(report(passed.replace(before, after)), 'uri', 0, MODULE, REPO)

    def test_local_success_needs_the_selected_junit_id_and_local_uri(self):
        passed = trace('uri', 'resolve name create identity authenticator passed', local=True)
        row = vfs.terminal('uri', passed, 0)
        self.assertEqual('testfolder/file1.txt', row['files']['created']['path'])
        self.assertEqual(hashlib.sha256(b'').hexdigest(), row['files']['created']['sha256'])
        for changed in [passed.replace(vfs.METHOD, 'testCaching1'), passed.replace('case=' + vfs.CASE, 'windows'),
                        passed.replace('file:/tmp/', 'file:/D:/tmp/')]:
            with self.assertRaises(ValueError):
                vfs.terminal('uri', changed, 0)

    @unittest.skipIf(os.name == 'nt', 'Windows가 아닌 실행기에서만 확인')
    def test_native_comparison_rejects_a_non_windows_host_before_reading_inputs(self):
        with self.assertRaisesRegex(ValueError, 'Windows 전용'):
            vfs.compare_windows(477, MODULE / 'mvn.cmd', REPO)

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
