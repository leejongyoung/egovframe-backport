from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


regression = import_module('verification.runtime.ai-integrations.regression')


class RegressionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.module = Path(directory.name).resolve() / 'original' / 'mvc'
        self.xml = self.module / 'target/surefire-reports/TEST-Upload.xml'
        self.xml.parent.mkdir(parents=True)
        self.ids = {'Upload$FileName#read', 'Upload$Resolver#read'}

    def write_suite(self, base, second='Resolver'):
        self.xml.write_text(f'''<testsuite name="Upload"><properties>
          <property name="basedir" value="{base}"/><property name="os.name" value="Linux"/>
          <property name="os.arch" value="aarch64"/></properties>
          <testcase classname="Upload$FileName" name="read"/>
          <testcase classname="Upload${second}" name="read"/></testsuite>''')

    def test_other_run_cannot_supply_missing_ids(self):
        row = dict(reactor='SKIPPED', xml=0, tests=0, passed=0)
        result = regression.identify(self.module, row, self.ids)
        self.assertEqual(result['missing'], sorted(self.ids))
        self.assertFalse(result['all_passed'])
        self.write_suite(self.module.parents[1] / 'control' / 'mvc')
        with self.assertRaisesRegex(ValueError, '실행 위치'):
            regression.identify(self.module, row, self.ids)

    def test_equal_counts_cannot_hide_duplicate_nested_owner(self):
        row = dict(reactor='SUCCESS', xml=1, tests=2, passed=2)
        self.write_suite(self.module)
        self.assertEqual(set(regression.identify(self.module, row, self.ids)['cases']), self.ids)
        self.write_suite(self.module, 'FileName')
        with self.assertRaisesRegex(ValueError, '중복'):
            regression.identify(self.module, row, self.ids)

    def test_published_port_rejected_even_when_both_receipts_match(self):
        root = self.module
        prefix = 'egov51-' + 'a' * 24
        image = 'sha256:' + 'b' * 64
        (root / 'inputs').write_text(f'revision\n{image}\n{prefix}\n')
        (root / 'cleaned').write_text(prefix + '\n')
        holder = '0' * 64
        receipt = f'{prefix}-holder {holder} true none false none {image}\n'
        for i, unit in enumerate(('mongodb', 'redis', 'cassandra'), 1):
            ports = '6379' if unit == 'redis' else 'none'
            receipt += f'{prefix}-{unit} {str(i) * 64} true container:{holder} false {ports} {image}\n'
        for phase in ('before', 'after'):
            (root / f'network.{phase}').write_text(receipt)
        with self.assertRaisesRegex(ValueError, 'redis'):
            regression.network(root, 'revision')
