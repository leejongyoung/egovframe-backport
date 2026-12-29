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
    for name in beta.DEFAULT_TESTS:
        projects.setdefault(name, row(1, 1))
    for name, kind in beta.native.WITHOUT_XML['line51'].items():
        projects[name] = row(0, 0, kind)
    totals = Counter()
    for project in projects.values():
        totals.update({key: project[key] for key in beta.COUNTS})
    failed = any(project['reactor'] == 'FAILURE' for project in projects.values())
    return dict(projects=projects, totals=totals, build='FAILURE' if failed else 'SUCCESS',
                line='line51', stage='report', status='maven-failure' if failed else 'success',
                package_exit=0, provider_exit=0, exit_code=int(failed), diagnostics=[])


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

    def test_missing_project_is_not_a_case_skip_or_an_error(self):
        data = report(row(0, 0, 'reactor-skipped', 'SKIPPED'),
                      row(191, 17, 'test-issues', 'FAILURE', skipped=5, errors=1))
        expected = {name: data['projects'][name]['tests'] for name in beta.DEFAULT_TESTS}
        expected[EXCEL] = 65
        result = beta.coverage(data, expected)
        self.assertEqual(result['expected_tests'] - result['totals']['tests'], 65)
        self.assertEqual(result['missing_projects'], {EXCEL: 'reactor-skipped'})
        self.assertEqual(result['executed'], result['totals']['tests'] - 5)
        self.assertEqual(result['failed_projects'], {
            FILES: dict(classification='test-issues', failures=0, errors=1)})
        self.assertEqual(set(result['tests_skipped_projects']), beta.SERVICES)

    def test_offsetting_count_changes_are_not_full_coverage(self):
        data = report(row(64, 15), row(192, 17))
        expected = {name: data['projects'][name]['tests'] for name in beta.DEFAULT_TESTS}
        expected.update({EXCEL: 65, FILES: 191})
        result = beta.coverage(data, expected)
        self.assertEqual(result['expected_tests'], result['totals']['tests'])
        self.assertEqual(result['count_differences'], {
            EXCEL: dict(expected=65, reported=64), FILES: dict(expected=191, reported=192)})
        data['projects']['unrelated'] = data['projects'].pop(FILES)
        with self.assertRaises(ValueError):
            beta.coverage(data, expected)

    def test_services_exclude_prerequisites_and_report_case_substitution(self):
        projects = {name: row(1, 1) for name in beta.SERVICES}
        projects[FILES] = row(8, 2)
        cases = {name: [f'{name}#original'] for name in beta.SERVICES}
        observed = {name: Counter(ids) for name, ids in cases.items()}
        service = min(beta.SERVICES)
        observed[service] = Counter(['unexpected'])
        result = beta.service_coverage(dict(build='SUCCESS', projects=projects), cases, observed)
        self.assertEqual(result['totals']['passed'], len(cases))
        self.assertEqual(result['excluded_prerequisites'], {FILES: 8})
        self.assertEqual(result['case_differences'], {
            service: dict(missing=cases[service], unexpected=['unexpected'])})

    def test_stale_xml_and_inconsistent_totals_are_invalid(self):
        data = report(row(65, 15, 'reactor-skipped', 'SKIPPED'), row(191, 17, 'test-issues', 'FAILURE', errors=1))
        with self.assertRaises(ValueError):
            beta.coverage(data)
        data = report(row(65, 15), row(191, 17))
        data['totals']['xml'] -= 1
        with self.assertRaises(ValueError):
            beta.coverage(data)
