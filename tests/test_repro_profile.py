import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import cache, jar_compare, rebuild_report, repro_profile


class RepeatProfileTest(unittest.TestCase):
    gav = 'org.example:sample:5.1.0'

    def inventory(self, *, release=17, local_drift=False, directory_drift=False, mode=0o644, host=3, extra=False):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.jar'
            with ZipFile(path, 'w') as archive:
                fixed = repro_profile.CENTRAL_TIME
                directory = ZipInfo('META-INF/', (2021, 1, 1, 0, 0, 0) if directory_drift else fixed)
                directory.create_system = 3
                directory.external_attr = (0o40755 << 16) | 0x10
                archive.writestr(directory, b'')
                if extra:
                    archive.writestr(ZipInfo('extra', fixed), b'extra')
                manifest = ZipInfo('META-INF/MANIFEST.MF', fixed)
                manifest.create_system = host
                manifest.external_attr = (0o100000 | mode) << 16
                archive.writestr(manifest,
                                 'Manifest-Version: 1.0\nCreated-By: Maven JAR Plugin 3.5.0\n'
                                 f'Build-Jdk-Spec: 17\nJava-Version: {release}\n')
            if local_drift:
                with path.open('r+b') as stream:
                    stream.seek(10)  # 첫 로컬 헤더에서만 초를 바꾼다.
                    stream.write(b'\x01')
            return jar_compare.inventory(path)

    def observation(self, **kwargs):
        jar = self.inventory(**kwargs)
        pin = cache.Pin(tuple(self.gav.split(':')), '.jar', '0' * 64, jar.summary['bytes'])
        return repro_profile.observation('line51', self.gav, jar, pin)

    def summary(self, first, second, second_exit=0):
        builds = [{'exit': 0}, {'exit': second_exit}]
        return repro_profile.summarize(builds, {self.gav: {'a': first, 'b': second}})

    def test_local_match_neither_implies_center_match_nor_overrides_failure(self):
        first, second = self.observation(), self.observation()
        result = self.summary(first, second)
        self.assertTrue(result['local_pass'])
        self.assertTrue(result['standard_pass'])
        self.assertEqual(result['a']['center_match'], 0)
        self.assertFalse(self.summary(first, second, second_exit=1)['local_pass'])
        for pair in ((None, None), (None, second), (first, None)):
            result = self.summary(*pair)
            self.assertEqual(result['identical'], 0)
            self.assertFalse(result['local_pass'])

    def test_same_bytes_do_not_mask_bad_timestamps_or_manifest(self):
        for change in ({'local_drift': True}, {'directory_drift': True}, {'release': 8}):
            with self.subTest(change=change):
                row = self.observation(**change)
                result = self.summary(row, row)
                self.assertEqual(result['identical'], 1)
                self.assertFalse(result['local_pass'])
                if 'local_drift' in change:
                    self.assertEqual((row['central_time_mismatch'], row['local_time_mismatch']), (0, 1))

    def test_repeatable_nonstandard_permissions_and_order_are_not_standard(self):
        for change, field, expected in (({'mode': 0o4644}, 'permission_mismatch', 1),
                                        ({'host': 0}, 'permission_unknown', 1),
                                        ({'extra': True}, 'order_match', False)):
            with self.subTest(change=change):
                row = self.observation(**change)
                self.assertEqual(row[field], expected)
                summary = self.summary(row, row)
                self.assertTrue(summary['local_pass'])
                self.assertFalse(summary['standard_pass'])

    def test_zip_delta_separates_extra_paths_from_relative_order_and_unknown_modes(self):
        first = self.inventory()
        second = self.inventory(extra=True, host=0, local_drift=True)
        delta = repro_profile.zip_delta(first, second)
        self.assertEqual((delta['common'], delta['left_only'], delta['right_only']), (2, 0, 1))
        self.assertEqual((delta['permission_changed'], delta['permission_unknown']), (0, 1))
        self.assertEqual((delta['central_time_changed'], delta['local_time_changed']), (0, 1))
        self.assertFalse(delta['central_order_changed'])
        self.assertFalse(delta['local_order_changed'])
        second.entries['META-INF/'] = second.entries.pop('META-INF/')
        delta = repro_profile.zip_delta(first, second)
        self.assertTrue(delta['central_order_changed'])
        self.assertFalse(delta['local_order_changed'])
        self.assertEqual(repro_profile.zip_delta(first, self.inventory(mode=0o755))['permission_changed'], 1)
        self.assertIsNone(repro_profile.zip_delta(None, second))

    def test_second_log_cannot_substitute_another_jdk_or_plugin(self):
        row = rebuild_report.Row('sample', gav=self.gav, target={'path': 'target/sample-5.1.0.jar'})
        build = {'exit': 0, 'maven': '3.9.16', 'java': '17.0.21.1'}
        log = ('Apache Maven 3.9.16 (' + 'a' * 40 + ')\n'
               'Java version: 17.0.21.1, vendor: Eclipse Adoptium, runtime: private-path\n'
               'Default locale: ko_KR, platform encoding: UTF-8\n'
               'OS name: "mac os x", version: "27.3", arch: "aarch64", family: "mac"\n'
               '[INFO] --- compiler:3.16.0:compile (default-compile) @ sample ---\n'
               '[INFO] --- jar:3.5.0:jar (default-jar) @ sample ---\n[INFO] BUILD SUCCESS\n')
        self.assertNotIn('private-path', str(repro_profile.toolchain('line51', log, build, [row])))
        for old, new in (('17.0.21.1', '17.0.20.1'), ('3.5.0', '3.4.1'), ('SUCCESS', 'FAILURE'),
                         ('@ sample', '@ other'), ('UTF-8', 'US-ASCII')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                repro_profile.toolchain('line51', log.replace(old, new), build, [row])
