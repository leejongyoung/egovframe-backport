import hashlib
from importlib import import_module
import os
import unittest


batch = import_module('verification.runtime.controls.batch-path.run')


class BatchPathTest(unittest.TestCase):
    methods = ['writerDelimitedFileGuidance', 'writerResourceTypeGuidance']
    success = 'PASS writerDelimitedFileGuidance\nPASS writerResourceTypeGuidance\n'

    @staticmethod
    def readback(case, target, line=b'sample,17\r\n', source='local'):
        digest = hashlib.sha256(line).hexdigest()
        renamed = (target + '.renamed').encode().hex()
        return (f'READ {case} {source} {target.encode().hex()} {line.hex()} {digest} '
                f'{renamed} {digest} removed\n')

    def windows_plain(self, unc=''):
        return (self.success + 'PATH absolute-uri invalid-colon:4\nPATH drive absolute\n'
                'PATH drive-relative relative\nPATH unc unc\nPATH parent relative\n'
                'PATH drive-uri invalid-colon:4\nPATH extra-colon invalid-colon:11\n'
                + self.readback('plain', 'inputs/csvData.csv') + self.readback('backslash', 'inputs/other.csv')
                + self.readback('korean', '입력/자료.csv') + self.readback('space', 'input files/data file.csv')
                + self.readback('mixed', '한 글/data file.csv') + unc
                + self.readback('decoded-uri', 'URI 경로/a+b %20.csv'))

    def test_junit_success_without_file_or_with_wrong_target_is_not_success(self):
        plain = self.windows_plain()
        batch.outcomes(plain, self.methods, batch.PLAIN, True)
        for case, expected, wrong in (('mixed', '한 글/data file.csv', '한 글/data'),
                                      ('korean', '입력/자료.csv', '입력/??.csv'),
                                      ('space', 'input files/data file.csv', 'input%20files/data%20file.csv'),
                                      ('decoded-uri', 'URI 경로/a+b %20.csv', 'URI 경로/a b  .csv')):
            row = self.readback(case, expected)
            for replacement in ('', row * 2, self.readback(case, wrong), self.readback(case, expected, b'sample,17\n')):
                with self.subTest(case=case, replacement=replacement), self.assertRaises(AssertionError):
                    batch.outcomes(plain.replace(row, replacement), self.methods, batch.PLAIN, True)

    def test_rename_must_preserve_exact_file_hash_and_remove_both_names(self):
        result = batch.outcomes(self.windows_plain(), self.methods, batch.PLAIN, True)
        for row in result['readback']:
            if row['case'] not in ('korean', 'space', 'mixed', 'decoded-uri'):
                continue
            for field, wrong in (('sha256', '0' * 64), ('renamed_sha256', '0' * 64),
                                 ('renamed', row['target']), ('cleanup', 'pending')):
                with self.subTest(case=row['case'], field=field), self.assertRaises(AssertionError):
                    altered = [dict(item, **{field: wrong}) if item is row else item for item in result['readback']]
                    batch.check_run(dict(result, readback=altered), self.methods, batch.PLAIN, True, False)

    def test_unc_parsing_or_relabelling_a_local_read_is_not_loopback_evidence(self):
        unc = self.readback('unc-loopback', '한 글/data file.csv', source=batch.SHARE)
        full = self.windows_plain(unc)
        batch.outcomes(full, self.methods, batch.PLAIN, True, True)
        for output in (self.windows_plain(), full.replace('unc unc', 'unc relative'),
                       full.replace(batch.SHARE, 'local'), full.replace(batch.SHARE, 'C:\\\\'),
                       self.windows_plain(self.readback('unc-loopback', 'data file.csv', source=batch.SHARE)),
                       self.windows_plain(unc.replace('removed', 'pending'))):
            with self.subTest(output=output), self.assertRaises(AssertionError):
                batch.outcomes(output, self.methods, batch.PLAIN, True, True)
        with self.assertRaises(AssertionError):
            batch.outcomes(full, self.methods, batch.PLAIN, True)
        with self.assertRaisesRegex(ValueError, 'UNC'):
            batch.outcomes(full, self.methods, batch.PLAIN, False, True)

    def test_literal_linux_uri_must_not_be_recorded_as_intended_file(self):
        output = self.success + 'PATH guidance-uri relative\n'
        batch.outcomes(output + self.readback('uri', batch.URI, b'sample,17\n'), self.methods, batch.URI, False)
        with self.assertRaises(AssertionError):
            batch.outcomes(output + self.readback('uri', 'inputs/csvData.csv', b'sample,17\n'),
                           self.methods, batch.URI, False)

    windows_failure = ('PASS writerResourceTypeGuidance\nFAIL writerDelimitedFileGuidance:105\n'
                       'PATH guidance-uri invalid-colon:4\n')

    def test_portable_comparison_rechecks_both_arms_and_requires_unc_when_requested(self):
        original = batch.outcomes(self.windows_failure, self.methods, batch.URI, True)
        plain = batch.outcomes(self.windows_plain(), self.methods, batch.PLAIN, True)
        local = dict(platform='windows/x64', image=None, runs=[original, plain], unc_readback='not-run')
        report = dict(previous_windows={}, decision='HOLD', local=local)
        with self.assertRaisesRegex(AssertionError, '미실행'):
            batch.check_report(report, {}, self.methods, True)
        local['unc_readback'] = 'loopback'
        with self.assertRaisesRegex(AssertionError, '파일 대상'):
            batch.check_report(report, {}, self.methods, True)
        output = self.windows_plain(self.readback('unc-loopback', '한 글/data file.csv', source=batch.SHARE))
        local['runs'][1] = batch.outcomes(output, self.methods, batch.PLAIN, True, True)
        checked = batch.check_report(report, {}, self.methods, True)
        self.assertEqual(checked['readbacks'], 7)
        with self.assertRaisesRegex(ValueError, '근거'):
            batch.check_report(report, {'diagnostic': {}}, self.methods, True)
        local['runs'].reverse()
        with self.assertRaisesRegex(AssertionError, '안내문'):
            batch.check_report(report, {}, self.methods, True)

    def test_windows_expected_failure_is_limited_to_original_uri_and_line(self):
        failure = self.windows_failure
        result = batch.outcomes(failure, self.methods, batch.URI, True)
        self.assertNotIn(batch.METHOD, result['passed'])
        for output, example, native in ((failure, batch.PLAIN, True), (failure, batch.URI, False),
                                        (failure.replace('105', '41'), batch.URI, True),
                                        (failure.replace('colon:4', 'colon:2'), batch.URI, True),
                                        (failure + self.readback('uri', batch.URI), batch.URI, True)):
            with self.subTest(output=output, example=example, native=native), self.assertRaises(AssertionError):
                batch.outcomes(output, self.methods, example, native)

    @unittest.skipIf(os.name == 'nt', 'Windows 이외의 호스트에서만 확인')
    def test_native_mode_rejects_other_hosts(self):
        with self.assertRaisesRegex(ValueError, 'Windows x64'):
            batch.require_windows()
