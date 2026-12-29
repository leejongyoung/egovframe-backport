import stat
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools.jar_compare import inventory
from tools.jar_modes import byte_delta, classify, compare_variants, counterfactuals, partition, summarize


class JarModeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'sample.jar'

    def archive(self, *entries, reverse_central=False):
        with ZipFile(self.path, 'w') as archive:
            for name, data, mode, low, system in entries:
                entry = ZipInfo(name)
                entry.create_system = system
                entry.external_attr = mode << 16 | low
                archive.writestr(entry, data)
            if reverse_central:
                archive.filelist.reverse()
        return inventory(self.path)

    def test_independent_changes_reproduce_only_the_corresponding_raw_bytes(self):
        a = ('A.class', b'code', 0o100644, 0, 3)
        b = ('b/', b'', 0o40755, 16, 3)
        private = ('A.class', b'code', 0o100600, 0, 3)
        target = self.archive(a, b).summary['sha256']
        for entries, reverse, expected in (
                ((a, b), True, {'order_only', 'order_and_mode'}),
                ((b, a), True, {'order_only', 'order_and_mode'}),
                ((private, b), False, {'mode_only', 'order_and_mode'}),
                ((b, private), False, {'order_and_mode'}),
                ((a, ('b/', b'', 0o40755, 17, 3)), False, set()),
                ((('A.class', b'other', 0o100600, 0, 3), b), False, set())):
            with self.subTest(entries=entries, reverse=reverse):
                jar = self.archive(*entries, reverse_central=reverse)
                before = self.path.read_bytes()
                result = counterfactuals(self.path, jar)
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual({k for k, digest in result.items() if digest == target}, expected)

    def test_independent_changes_keep_timestamps_and_refuse_unknown_modes(self):
        a = ('A.class', b'code', 0o100644, 0, 3)
        target = self.archive(a).summary['sha256']
        with ZipFile(self.path, 'w') as archive:
            info = ZipInfo('A.class', (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, b'code')
        changed = inventory(self.path)
        self.assertNotIn(target, counterfactuals(self.path, changed).values())
        unknown = self.archive(('A.class', b'code', 0o100644, 0, 0))
        with self.assertRaises(ValueError):
            counterfactuals(self.path, unknown)
        with self.assertRaises(ValueError):
            counterfactuals(self.path, changed)

    def test_raw_partition_keeps_normalized_match_separate_and_missing_out(self):
        entry = ('A.class', b'code', 0o100644, 0, 3)
        left = self.archive(entry)
        original = self.path.rename(self.path.with_name('original.jar'))
        a = counterfactuals(original, left)

        def compare(*entries):
            right = self.archive(*entries)
            return compare_variants(original, self.path, left, right, a, counterfactuals(self.path, right))

        same = compare(entry)
        mode = compare(('A.class', b'code', 0o100600, 0, 3))
        added = compare(entry, ('extra.xsd', b'xml', 0o100644, 0, 3))
        self.assertTrue(mode['equal']['mode_only'])
        self.assertFalse(mode['identical'])
        self.assertEqual(mode['bytes_delta']['first_difference'], {
            'offset': 30 + len('A.class') + len(b'code') + 40,
            'left': {'region': 'central_header', 'entry': 'A.class'},
            'right': {'region': 'central_header', 'entry': 'A.class'}})
        self.assertEqual(added['bytes_delta']['payload_example'],
                         {'kind': 'resources', 'change': 'right_only', 'entry': 'extra.xsd'})
        first = added['bytes_delta']['first_difference']
        self.assertEqual(first['left'], {'region': 'central_header', 'entry': 'A.class'})
        self.assertEqual(first['right'], {'region': 'local_header', 'entry': 'extra.xsd'})
        self.assertIsNone(same['bytes_delta']['first_difference'])
        totals = partition([None, same, mode, added])
        self.assertEqual(totals['identical'], {'pairs': 1, 'different_positions': 0})
        self.assertEqual(totals['archive_only'], {'pairs': 1, 'different_positions': 1})
        self.assertEqual(totals['content']['pairs'], 1)
        self.assertGreater(totals['content']['different_positions'],
                           self.path.stat().st_size - original.stat().st_size)

    def test_archive_tail_counts_every_extra_byte_without_inventing_an_entry(self):
        left = self.archive(('x', b'x', 0o100644, 0, 3))
        original = self.path.rename(self.path.with_name('original.jar'))
        self.path.write_bytes(original.read_bytes() + b'xyz')
        right = inventory(self.path)
        delta = byte_delta(original, self.path, left, right, classify(left, right)['content'])
        self.assertEqual(delta['different_positions'], 3)
        self.assertEqual(delta['first_difference'], {'offset': original.stat().st_size,
                                                    'left': {'region': 'eof'}, 'right': {'region': 'other'}})
        self.assertIsNone(delta['payload_example'])

    def test_non_unix_upper_word_is_not_a_permission_and_low_word_is_independent(self):
        left = self.archive(('A.class', b'code', 0o100644, 0, 3), ('x', b'x', 0o100644, 0, 3))
        right = self.archive(('A.class', b'code', 0o100644, 0, 0), ('x', b'x', 0o100644, 1, 3))
        result = classify(left, right)
        self.assertEqual(result['classification'], 'archive_only')
        self.assertEqual(result['changed_counts']['create_system'], 1)
        self.assertEqual(result['changed_counts']['external_attr'], 1)
        code, resource = result['attributes']
        self.assertNotIn('permissions', code['rebuilt'])
        self.assertEqual(resource['rebuilt']['permissions'], '0644')
        self.assertEqual(resource['rebuilt']['low_word'], '0001')
        self.assertEqual(resource['rebuilt']['external_attr'], '81a40001')

    def test_directory_only_delta_breaks_full_order_but_not_common_order(self):
        files = [('A.class', b'code', 0o100644, 0, 3), ('x', b'x', 0o100644, 0, 3)]
        left = self.archive(*files)
        right = self.archive(('empty/', b'', stat.S_IFDIR | 0o1755, 16, 3), *files)
        result = classify(left, right)
        self.assertEqual(result['classification'], 'archive_only')
        self.assertEqual(result['rebuilt_only']['empty/']['permissions'], '1755')
        self.assertFalse(result['same_paths'])
        for order in ('central_order', 'local_order'):
            self.assertEqual(result[order], {'common_equal': True, 'full_equal': False})
        reversed_pair = classify(left, self.archive(*files, reverse_central=True))
        self.assertTrue(reversed_pair['same_paths'])
        self.assertFalse(reversed_pair['central_order']['common_equal'])
        self.assertTrue(reversed_pair['local_order']['full_equal'])

    def test_content_takes_priority_over_mode_and_missing_paths_do_not_count_as_transitions(self):
        left = self.archive(('META-INF/MANIFEST.MF', b'v1', 0o100644, 0, 3))
        right = self.archive(('META-INF/MANIFEST.MF', b'v2', 0o100600, 0, 3),
                             ('extra.xsd', b'xml', 0o100644, 0, 3))
        pair = classify(left, right)
        self.assertIn('META-INF/MANIFEST.MF', pair['content']['metadata']['changed'])
        self.assertEqual(pair['content']['resources']['rebuilt_only'], ['extra.xsd'])
        summary = summarize([pair, classify(left, left)])
        self.assertEqual(summary['classification'], {'content': 1, 'identical': 1})
        self.assertEqual(summary['changed_counts']['external_attr'], 1)
        self.assertEqual(sum(row['count'] for row in summary['permissions']), 2)
