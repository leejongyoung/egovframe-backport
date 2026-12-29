from importlib import import_module
import unittest


control = import_module('verification.runtime.controls.batch-close.run')


class BatchCloseHistoryTest(unittest.TestCase):
    def setUp(self):
        self.batch = dict(xml=48, tests=171, passed=169, skipped=0)
        self.retry = dict(module=control.MODULE, classname=control.PACKAGE + '.' + control.TEST,
                          name=control.METHOD, status='error', type='org.junit.platform.commons.JUnitException',
                          cause='java.io.IOException')

    def test_same_pass_count_does_not_identify_the_remaining_error(self):
        self.batch['passed'] = 170
        with self.assertRaises(ValueError):
            control.retry_issue(self.batch, [self.retry], diagnostic=True)
        other = dict(self.retry, classname='org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest',
                     name='writerDelimitedFileGuidance', type='java.nio.file.InvalidPathException', cause='')
        self.assertIsNone(control.retry_issue(self.batch, [other], diagnostic=True))

    def test_missing_or_unrelated_cleanup_error_cannot_be_the_baseline(self):
        for change in [{'cause': ''}, {'name': 'other'}, {'module': 'other'}, {'status': 'skipped'}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                control.retry_issue(self.batch, [dict(self.retry, **change)], diagnostic=False)

    def test_skipped_case_is_not_evidence_for_cleanup(self):
        with self.assertRaises(ValueError):
            control.retry_issue(dict(self.batch, passed=170, skipped=1), [], diagnostic=True)
