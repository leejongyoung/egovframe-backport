from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verification.runtime.services.repeat import compare, compare_runs


def run_record(label):
    summary = {'finished': label, 'log_sha256': label, 'complete': False, 'exit_code': 0,
               'build': 'SUCCESS', 'totals': {'passed': 1, 'skipped': 1}, 'missing': {}}
    return (summary, {'commit': 'same'}, {'m': ['SUCCESS', 'partial']},
            {'m:C#test[0]': 'passed', 'm:C#test[1]': 'skipped'})


class ServiceRepeatTest(unittest.TestCase):
    def test_repeated_skip_is_not_a_pass(self):
        result = compare_runs(run_record('a'), run_record('b'))
        self.assertTrue(result['reproducible'])
        self.assertFalse(result['both_complete'])

    def test_same_counts_different_skipped_parameter(self):
        second = run_record('b')
        second[3].update({'m:C#test[0]': 'skipped', 'm:C#test[1]': 'passed'})
        result = compare_runs(run_record('a'), second)
        self.assertFalse(result['reproducible'])
        self.assertEqual(['passed', 'skipped'], result['case_changes']['m:C#test[0]'])

    def test_replaced_case_not_counted_as_another_skip(self):
        second = run_record('b')
        second[3]['m:C#test[2]'] = second[3].pop('m:C#test[1]')
        result = compare_runs(run_record('a'), second)
        self.assertEqual(['skipped', None], result['case_changes']['m:C#test[1]'])
        self.assertEqual([None, 'skipped'], result['case_changes']['m:C#test[2]'])

    def test_missing_or_assembly_drift_breaks_reproducibility(self):
        first, second = run_record('a'), run_record('b')
        first[0]['missing'] = {'m': {'C': ['one']}}
        second[0]['missing'] = {'m': {'C': ['two']}}
        self.assertFalse(compare_runs(first, second)['reproducible'])
        second[0]['missing'] = first[0]['missing']
        second[1]['commit'] = 'different'
        self.assertFalse(compare_runs(first, second)['reproducible'])

    def test_rejects_reused_log_or_timestamp(self):
        for field in ('finished', 'log_sha256'):
            second = run_record('b')
            second[0][field] = 'a'
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare_runs(run_record('a'), second)

    def test_rejects_same_source_by_alias(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'input/source43').mkdir(parents=True)
            alias = root / 'alias'
            alias.symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, '실행 사본'):
                compare(root, alias)
