from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import beta_coverage as beta


EXCEL = 'org.egovframe.rte.fdl.excel'
FILES = 'org.egovframe.rte.fdl.filehandling'


def row(tests, xml, kind='passed', status='SUCCESS', skipped=0, errors=0):
    return dict(tests=tests, xml=xml, reactor=status, classification=kind, skipped=skipped,
                failures=0, errors=errors, passed=tests - skipped - errors)


def report(excel, files):
    projects = {name: row(tests, xml) for name, (tests, xml) in beta.BASELINE.items()}
    projects[EXCEL] = excel
    projects[FILES] = files
    projects.update({f'other-{i}': row(1, 1) for i in range(29)})
    totals = Counter()
    for project in projects.values():
        totals.update({key: project[key] for key in beta.COUNTS})
    failed = any(project['reactor'] == 'FAILURE' for project in projects.values())
    return dict(projects=projects, totals=totals, build='FAILURE' if failed else 'SUCCESS',
                line='line51', stage='report', status='maven-failure' if failed else 'success',
                package_exit=0, provider_exit=0, exit_code=int(failed))


class BetaCoverageTest(unittest.TestCase):
    def test_case_skips_outside_targets_are_not_reactor_skips(self):
        result = beta.coverage(report(row(65, 15), row(191, 17, 'partial', skipped=5)))
        self.assertTrue(result['all_passed'])
        self.assertEqual(result['skipped_cases'], {FILES: 5})
        self.assertEqual(result['totals']['skipped'], 5)

    def test_unreached_project_cannot_borrow_a_success(self):
        data = report(row(0, 0, 'reactor-skipped', 'SKIPPED'), row(191, 17, 'test-issues', 'FAILURE', errors=1))
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'result.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            result = beta.coverage(beta.native_report(path))
            self.assertFalse(result['all_reached'])
            self.assertEqual(result['targets'][EXCEL]['passed'], 0)
            self.assertFalse(result['all_passed'])
            data['line'] = 'line43'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                beta.native_report(path)

    def test_xml_is_not_proof_of_execution_or_full_coverage(self):
        for excel, reached in [
            (row(65, 15, 'all-skipped', skipped=65), False),
            (row(65, 15, 'partial', skipped=1), True),
            (row(65, 15, 'test-issues', 'FAILURE', errors=1), True),
            (row(64, 15), True), (row(65, 14), True),
        ]:
            with self.subTest(excel=excel):
                result = beta.coverage(report(excel, row(191, 17)))
                self.assertEqual(result['all_reached'], reached)
                self.assertFalse(result['all_passed'])

    def test_stale_xml_and_inconsistent_totals_are_invalid(self):
        data = report(row(65, 15, 'reactor-skipped', 'SKIPPED'), row(191, 17, 'test-issues', 'FAILURE', errors=1))
        with self.assertRaises(ValueError):
            beta.coverage(data)
        data = report(row(65, 15), row(191, 17))
        data['totals']['xml'] -= 1
        with self.assertRaises(ValueError):
            beta.coverage(data)
