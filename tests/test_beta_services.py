from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


report = import_module('verification.runtime.beta-services.report')
OUTPUT = Path(__file__).resolve().parents[1] / 'build/phase15/29'


class BetaServicesTest(unittest.TestCase):
    def setUp(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(TemporaryDirectory(dir=OUTPUT)))
        self.modules = {name: root / name for name in report.BETA_SKIPS}
        self.inventory = {name: ['DbTest#save', 'DbTest#read'] for name in self.modules}
        self.rows = {}
        self.issues = []
        self.target = min(self.modules)
        for name in self.modules:
            self.suite(name)

    def suite(self, name, second='read', skipped=False):
        folder = self.modules[name] / 'target/surefire-reports'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'TEST-DbTest.xml'
        outcome = '<skipped/>' if skipped else ''
        path.write_text(f'<testsuite name="DbTest" tests="2" failures="0" errors="0" skipped="{int(skipped)}">'
                        '<properties><property name="java.version" value="17"/></properties>'
                        '<testcase classname="DbTest" name="save"/>'
                        f'<testcase classname="DbTest" name="{second}">{outcome}</testcase></testsuite>')
        counts = report.reactor51.suite_counts(path, [])
        counts.update(xml=1, passed=counts['tests'] - counts['skipped'])
        self.rows[name] = counts

    def coverage(self):
        return report.service_coverage(self.modules, self.rows, self.inventory, self.issues)

    def test_equal_totals_hide_a_repeated_method(self):
        self.suite(self.target, second='save')
        self.coverage()
        self.assertTrue(self.issues)
        self.assertEqual(self.rows[self.target]['missing'], ['DbTest#read'])
        self.assertEqual(self.rows[self.target]['unexpected'], ['DbTest#save'])

    def test_matching_names_do_not_turn_a_skip_into_a_pass(self):
        self.suite(self.target, skipped=True)
        totals = self.coverage()
        self.assertTrue(self.issues)
        self.assertEqual(totals['passed'], totals['tests'] - 1)

    def test_prerequisites_do_not_inflate_service_totals(self):
        self.rows[report.reactor51.ROOT] = {'passed': 99}
        self.assertEqual(self.coverage()['passed'], sum(map(len, self.inventory.values())))
        self.assertFalse(self.issues)

    def test_service_only_rejects_leftover_default_xml(self):
        root = self.modules[self.target].parent
        modules = self.modules | {name: root / name for name in report.PREREQUISITES}
        modules[report.FILES] = root / report.FILES
        reports = modules[report.FILES] / 'target/surefire-reports'
        reports.mkdir(parents=True)
        (reports / 'TEST-DbTest.xml').write_text('<testsuite name="DbTest"/>')
        with self.assertRaisesRegex(ValueError, '서비스 범위 밖'):
            report.service_modules(modules)

    def test_missing_module_in_inventory(self):
        del self.inventory[self.target]
        with self.assertRaises(ValueError):
            self.coverage()
