from importlib import import_module
import os
import unittest


batch = import_module('verification.runtime.controls.batch-path.run')


class BatchPathTest(unittest.TestCase):
    methods = ['writerDelimitedFileGuidance', 'writerResourceTypeGuidance']
    success = 'PASS writerDelimitedFileGuidance\nPASS writerResourceTypeGuidance\n'

    def test_junit_success_without_file_or_with_wrong_target_is_not_success(self):
        for output in ('', 'WRITE uri\n', 'WRITE plain\nWRITE backslash\n'):
            with self.subTest(output=output), self.assertRaises(AssertionError):
                batch.outcomes(self.success + output + 'MATRIX OK\n', self.methods, batch.PLAIN, False)

    def test_windows_expected_failure_is_limited_to_original_uri_and_line(self):
        failure = 'PASS writerResourceTypeGuidance\nFAIL writerDelimitedFileGuidance:105\n'
        result = batch.outcomes(failure, self.methods, batch.URI, True)
        self.assertNotIn(batch.METHOD, result['passed'])
        for output, example, native in ((failure, batch.PLAIN, True), (failure, batch.URI, False),
                                        (failure.replace('105', '41'), batch.URI, True),
                                        (failure + 'WRITE uri\n', batch.URI, True)):
            with self.subTest(output=output, example=example, native=native), self.assertRaises(AssertionError):
                batch.outcomes(output, self.methods, example, native)

    @unittest.skipIf(os.name == 'nt', 'Windows 이외의 호스트에서만 확인')
    def test_native_mode_rejects_other_hosts(self):
        with self.assertRaisesRegex(ValueError, 'Windows x64'):
            batch.require_windows()
