import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_BZIP2, ZipFile, ZipInfo

from tools import artifact_pairs, cache, jar_compare, rebuild_report, repeat_build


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

    def test_original_extraction_ignores_only_reactor_outputs(self):
        source = self.work / 'source'
        module = source / 'validation'
        target = module / 'target/classes'
        target.mkdir(parents=True)
        (target / 'a.class').write_bytes(b'output')
        pom = module / 'pom.xml'
        pom.write_bytes(b'original')
        files = {'validation/pom.xml': (False, repeat_build.sha256(pom))}
        rows = [rebuild_report.Row('validation')]
        self.assertEqual(artifact_pairs.extraction(source, files, rows), 1)
        for name in ('src/main/resources/a.class', 'src/target/a.class'):
            extra = module / name
            extra.parent.mkdir(parents=True)
            extra.write_bytes(b'overlay')
            with self.assertRaisesRegex(ValueError, '추가 파일'):
                artifact_pairs.extraction(source, files, rows)
            extra.unlink()
        pom.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, '내용'):
            artifact_pairs.extraction(source, files, rows)

    def test_matching_seed_requires_distinct_repository_files(self):
        original = self.work / 'seed'
        original.mkdir()
        (original / 'dependency.jar').write_bytes(b'dependency')
        first, second = self.work / 'a', self.work / 'b'
        seed = repeat_build.copy_seed(original, first)
        repeat_build.copy_seed(original, second)
        artifact_pairs.repository_copy(first, seed)
        artifact_pairs.repository_copy(second, seed)
        shared = second / 'dependency.jar'
        shared.write_bytes(b'substitute')
        with self.assertRaisesRegex(ValueError, '지문'):
            artifact_pairs.repository_copy(second, seed)
        shared.unlink()
        shared.hardlink_to(first / 'dependency.jar')
        with self.assertRaisesRegex(ValueError, '독립'):
            artifact_pairs.repository_copy(second, seed)

    def test_build_log_needs_clean_and_full_target_not_just_matching_basename(self):
        rows = [rebuild_report.Row('module', 'g:a:1', 'jar', target={'path': 'target/a-1.jar'})]
        log = ('[INFO] --- clean:3.2.0:clean (default-clean) @ a ---\n'
               '[INFO] --- compiler:3.16.0:compile (default-compile) @ a ---\n'
               '[INFO] --- jar:3.5.0:jar (default-jar) @ a ---\n'
               '[INFO] Building jar: /tmp/source/module/target/a-1.jar\n')
        root = Path('/tmp/source')
        self.assertEqual(artifact_pairs.executions('line51', log, rows, root)['target_paths'], 1)
        for changed in (log.replace('/module/', '/other/'), log.replace('3.16.0', '3.15.0'),
                        log.partition('\n')[2]):
            with self.assertRaises(ValueError):
                artifact_pairs.executions('line51', changed, rows, root)

    def test_linux_log_rejects_mixed_toolchains(self):
        log = ('Apache Maven 3.9.16 (2bdd9fddda4b155ebf8000e807eb73fd829a51d5)\n'
               'Maven home: /usr/share/maven\n'
               'Java version: 1.8.0_504, vendor: Temurin, runtime: /opt/java/openjdk/jre\n'
               'Default locale: en, platform encoding: UTF-8\n'
               'OS name: "linux", version: "7.3", arch: "aarch64", family: "unix"\n')
        self.assertEqual(artifact_pairs.linux_toolchain('line43', log)['java'], '1.8.0_504')
        for changed in (log.replace('aarch64', 'x86_64'), log.replace('Temurin', 'Other'),
                        log + 'Java version: 17.0.20.1\n'):
            with self.assertRaisesRegex(ValueError, '도구 로그'):
                artifact_pairs.linux_toolchain('line43', changed)

    def test_unsupported_jar_compression_is_not_an_output(self):
        path = self.work / 'unsupported.jar'
        with ZipFile(path, 'w', compression=ZIP_BZIP2) as archive:
            archive.writestr('a.class', b'not-supported')
        with self.assertRaisesRegex(ValueError, '압축 방식'):
            artifact_pairs.observe(path, None, set(), {})

    def test_packaging_success_does_not_make_compilation_a_repack(self):
        pins = {'g:a:1': cache.Pin(('g', 'a', '1'), '.jar', '0' * 64, 1)}
        log = ('[INFO] --- compiler:3.16.0:compile (default-compile) @ a ---\n'
               '[INFO] --- jar:3.4.1:jar (default-cli) @ a ---\n[INFO] BUILD SUCCESS\n')
        with self.assertRaisesRegex(ValueError, '재포장'):
            artifact_pairs.check_repack_log(log, pins)
