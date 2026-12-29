import tempfile
import unittest
from pathlib import Path

from tools import phase9_report, reactor43


class Phase9ReportTests(unittest.TestCase):
    def test_same_totals_can_hide_changed_failures_and_lost_passes(self):
        def run(mvc_passes, other_passes, failed):
            passed = mvc_passes + other_passes
            return {'exit_code': 1, 'totals': {'xml': 2, 'tests': passed + 2, 'passed': passed,
                                              'failures': 2, 'errors': 0, 'skipped': 0, 'missing_methods': 0},
                    'projects': {reactor43.MVC: {'tests': mvc_passes, 'passed': mvc_passes, 'exceptions': []},
                                 'other': {'tests': other_passes + 2, 'passed': other_passes,
                                           'exceptions': [{'case': name, 'outcome': 'failure'}
                                                          for name in ('common', failed)]}}}

        text = '\n'.join(phase9_report.test_comparison(run(0, 4, 'before'), run(3, 1, 'after')))
        self.assertIn('MVC +3건, 나머지 -3건', text)
        self.assertIn('공통 1건, 원본에만 1건, 파생본에만 1건', text)

    def test_matching_fieldchecks_does_not_cover_other_class_or_stale_file(self):
        expected = {'FieldChecks.class': b'first', 'Helper.class': b'second'}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'FieldChecks.class').write_bytes(expected['FieldChecks.class'])
            (root / 'Helper.class').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                phase9_report.check_tree(root, expected)
            (root / 'Helper.class').write_bytes(expected['Helper.class'])
            (root / 'Old.class').write_bytes(b'stale')
            with self.assertRaises(ValueError):
                phase9_report.check_tree(root, expected)
