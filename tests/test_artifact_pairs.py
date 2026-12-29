import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import artifact_pairs, cache, jar_compare


class ArtifactPairsTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name).resolve()

    def jar(self, name, *, mode=0o644, bytecode=b'class', manifest=b'Created-By: A\n'):
        path = self.work / name
        with ZipFile(path, 'w') as archive:
            entry = ZipInfo(jar_compare.MANIFEST)
            entry.create_system = 3
            entry.external_attr = (0o100000 | mode) << 16
            archive.writestr(entry, manifest)
            if bytecode:
                archive.writestr(ZipInfo('A.class'), bytecode)
        return path

    def test_four_way_match_needs_all_outputs_and_success_not_matching_controls(self):
        first = jar_compare.inventory(self.jar('first'))
        changed = jar_compare.inventory(self.jar('last', bytecode=b'different'))
        pairs = [('mac_a', 'linux_a'), ('mac_b', 'linux_b'), ('compile_a', 'repack_a')]
        jars = dict.fromkeys(('mac_a', 'mac_b', 'linux_a', 'linux_b', 'compile_a', 'repack_a'), first)
        for last, success, passed in ((first, True, True), (first, False, False),
                                      (changed, True, False), (None, True, False)):
            with self.subTest(last=last is None, success=success, passed=passed):
                jars['linux_b'] = last
                row = artifact_pairs.module_result(jars, pairs)
                summary = artifact_pairs.summarize({'g:a:1': row}, success)
                self.assertEqual(summary['full_pass'], passed)
                self.assertEqual(summary['comparisons']['mac_b_vs_linux_b']['compared'], int(last is not None))
                self.assertEqual(summary['comparisons']['compile_a_vs_repack_a']['identical'], 1)
        for side in ('mac_a', 'mac_b', 'linux_a', 'linux_b'):
            jars[side] = None
        absent = artifact_pairs.module_result(jars, pairs)
        self.assertFalse(absent['full_identical'])
        self.assertIsNone(absent['comparisons']['mac_a_vs_linux_a'])

    def test_distinguish_permission_metadata_and_absent_bytecode(self):
        first = jar_compare.inventory(self.jar('first'))
        permissions = artifact_pairs.compare(first, jar_compare.inventory(self.jar('other', mode=0o600)))
        self.assertFalse(permissions['identical'])
        self.assertEqual(permissions['changed_payloads'], [])
        self.assertEqual(permissions['zip']['permission_changed'], 1)
        plugin = jar_compare.inventory(self.jar('plugin', manifest=b'Created-By: B\n'))
        result = artifact_pairs.compare(first, plugin)
        self.assertTrue(result['bytecode_match'])
        self.assertEqual(result['changed_payloads'], ['metadata'])
        empty = jar_compare.inventory(self.jar('empty', bytecode=None))
        self.assertFalse(artifact_pairs.compare(empty, empty)['bytecode_match'])

    def test_shared_inode_or_stale_receipt_is_not_a_second_build(self):
        path = self.jar('first')
        seen, known = set(), {}
        first = artifact_pairs.observe(path, None, seen, known)
        link = self.work / 'second'
        link.hardlink_to(path)
        with self.assertRaisesRegex(ValueError, '재사용'):
            artifact_pairs.observe(link, first.summary, seen, known)
        with self.assertRaisesRegex(ValueError, '기록 불일치'):
            artifact_pairs.observe(self.jar('third', mode=0o600), first.summary, seen, known)

    def test_packaging_success_does_not_make_compilation_a_repack(self):
        pins = {'g:a:1': cache.Pin(('g', 'a', '1'), '.jar', '0' * 64, 1)}
        log = ('[INFO] --- compiler:3.16.0:compile (default-compile) @ a ---\n'
               '[INFO] --- jar:3.4.1:jar (default-cli) @ a ---\n[INFO] BUILD SUCCESS\n')
        with self.assertRaisesRegex(ValueError, '재포장'):
            artifact_pairs.check_repack_log(log, pins)
