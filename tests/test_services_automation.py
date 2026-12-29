from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verification.runtime.services.automation import OUTPUT, class_hashes, lifecycle
from verification.runtime.services.repeat import WINDOWS, case_inventory, changes


class ServicesAutomationTest(unittest.TestCase):
    def setUp(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(TemporaryDirectory(dir=OUTPUT)))

    def snapshots(self, *, mode=None, binding='none', omit=None, replacement=False):
        prefix = 'egov43-' + 'a' * 24
        rows = [f'{prefix}-holder {"0" * 64} true none false none']
        for index, name in enumerate(('mysql', 'mongodb', 'redis', 'cassandra'), 1):
            if name != omit:
                network = mode or 'container:' + '0' * 64
                rows.append(f'{prefix}-{name} {str(index) * 64} true {network} false {binding}')
        before = '\n'.join(rows) + '\n'
        after = before.replace('2' * 64, 'e' * 64) if replacement else before
        (self.root / 'network.before').write_text(before)
        (self.root / 'network.after').write_text(after)
        (self.root / 'cleaned').write_text(prefix + '\n')
        removed = [' '.join(row.split()[:2]) for row in reversed(rows)]
        (self.root / 'cleanup.removed').write_text('\n'.join(removed) + '\n')

    def test_archived_run_does_not_supply_fresh_cleanup_evidence(self):
        with TemporaryDirectory() as tmp:
            legacy = Path(tmp)
            self.assertIsNone(lifecycle(legacy))
            with self.assertRaises(FileNotFoundError):
                lifecycle(legacy, required=True)
        with self.assertRaises(FileNotFoundError):
            lifecycle(self.root)
        self.snapshots()
        check = lifecycle(self.root)
        self.assertEqual('2' * 64, check['containers']['mongodb'])
        self.assertEqual(['cassandra', 'redis', 'mongodb', 'mysql', 'holder'], check['removal_order'])
        (self.root / 'cleaned').write_text('egov43-' + 'b' * 24 + '\n')
        with self.assertRaises(ValueError):
            lifecycle(self.root)

    def test_cleanup_must_match_exact_ids_once_in_reverse_order(self):
        self.snapshots()
        receipt = self.root / 'cleanup.removed'
        rows = receipt.read_text().splitlines(keepends=True)
        for changed in (rows[1:], rows[::-1], rows + rows[:1], [rows[0].replace('4' * 64, 'f' * 64), *rows[1:]]):
            receipt.write_text(''.join(changed))
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, '정리 순서'):
                lifecycle(self.root)

    def test_windows_skips_require_exact_ids_linux_and_assumption_evidence(self):
        cases = dict.fromkeys(WINDOWS, 'skipped')
        linux = {'os.name': 'Linux'}
        self.assertTrue(case_inventory(cases, linux, WINDOWS)['windows_only_skips'])
        self.assertFalse(case_inventory(cases, linux, set())['windows_only_skips'])
        self.assertFalse(case_inventory(cases, {'os.name': 'Windows'}, WINDOWS)['windows_only_skips'])
        cases.pop(next(iter(WINDOWS)))
        cases['other:Test#skipped'] = 'skipped'
        self.assertFalse(case_inventory(cases, linux, cases.keys())['windows_only_skips'])

    def test_case_count_cannot_substitute_for_the_default_inventory(self):
        cases = {f'm:Test#case[{i}]': 'passed' for i in range(1957)}
        data = case_inventory(cases, {'os.name': 'Linux'}, set())
        self.assertFalse(data['full_inventory'])

    def test_rejects_isolation_drift_even_if_maven_passed(self):
        for options in ({'mode': 'container:' + 'f' * 64}, {'binding': 'bound'},
                        {'omit': 'redis'}, {'replacement': True}):
            self.snapshots(**options)
            with self.subTest(options=options), self.assertRaises(ValueError):
                lifecycle(self.root)

    def test_equal_sized_class_swap_is_visible_and_not_merged_by_name(self):
        (self.root / 'pom.xml').write_text('<project xmlns="http://maven.apache.org/POM/4.0.0">'
                                           '<modules><module>m</module></modules></project>')
        main, test = (self.root / 'm/target' / folder / 'A.class' for folder in ('classes', 'test-classes'))
        for path, value in ((main, b'foo'), (test, b'bar')):
            path.parent.mkdir(parents=True)
            path.write_bytes(value)
        before = class_hashes(self.root)
        main.write_bytes(b'bar')
        test.write_bytes(b'foo')
        self.assertEqual({'m/target/classes/A.class', 'm/target/test-classes/A.class'},
                         set(changes(before, class_hashes(self.root))))

    def test_rejects_link_to_other_build_classes(self):
        (self.root / 'pom.xml').write_text('<project xmlns="http://maven.apache.org/POM/4.0.0">'
                                           '<modules><module>m</module></modules></project>')
        target = self.root / 'm/target'
        target.mkdir(parents=True)
        other = self.root / 'other'
        other.mkdir()
        (other / 'A.class').write_bytes(b'foo')
        (target / 'classes').symlink_to(other, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '경로 변경'):
            class_hashes(self.root)
