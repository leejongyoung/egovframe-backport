import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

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

    def test_zip_normalization_matches_independently_written_bytes_and_keeps_residuals(self):
        with tempfile.TemporaryDirectory() as tmp:
            def make(name, *, canonical=False, payload=b'body', level=6, comment=b'', signed=False, host=3):
                path = Path(tmp) / name
                entries = [('META-INF/', b''), (jar_compare.MANIFEST, b'Manifest-Version: 1.0\r\n\r\n'),
                           ('A', payload * 100), ('Z', b'z')]
                if signed:
                    entries.append(('meta-inf/sample.Sf', b'signature'))
                with ZipFile(path, 'w') as archive:
                    archive.comment = comment
                    for key, data in (entries if canonical else reversed(entries)):
                        entry = ZipInfo(key, (2026 if canonical else 2024, 1, 1, 0, 0, 0))
                        entry.create_system = host
                        mode = 0o40755 if entry.is_dir() else 0o100644
                        entry.external_attr = (mode if canonical else mode ^ 0o4177) << 16
                        archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=level)
                return path

            paths = {'center': make('center', canonical=True), 'a': make('a'), 'b': make('b', payload=b'Body')}
            original = {label: path.read_bytes() for label, path in paths.items()}
            jars = {key: jar_compare.inventory(path) for key, path in paths.items()}
            result = repro_profile.normalized_pair(paths, jars)
            expected = jars['center'].summary['sha256']
            self.assertEqual(result['normalized_sha256']['a'], expected)
            self.assertEqual(result['center_a'], {'raw_identical': False, 'normalized_identical': True})
            self.assertFalse(result['center_b']['normalized_identical'])
            self.assertFalse(result['a_b']['normalized_identical'])
            self.assertEqual({label: path.read_bytes() for label, path in paths.items()}, original)
            for options in ({'level': 0}, {'comment': b'untouched'}):
                changed = make('changed', **options)
                self.assertNotEqual(repro_profile.normalized_sha256(changed, jar_compare.inventory(changed)), expected)
            missing = repro_profile.normalized_pair(paths, {**jars, 'a': None, 'b': None})
            summary = repro_profile.normalized_summary({'x': {'normalized': result}, 'y': {'normalized': missing}})
            self.assertEqual(summary['center_a'], {'compared': 1, 'raw_identical': 0, 'normalized_identical': 1})
            self.assertIsNone(missing['a_b'])
            for options, reason in (({'signed': True}, '서명'), ({'host': 0}, 'UNIX')):
                path = make('unsupported', **options)
                before = path.read_bytes()
                with self.assertRaisesRegex(ValueError, reason):
                    repro_profile.normalized_sha256(path, jar_compare.inventory(path))
                self.assertEqual(path.read_bytes(), before)

    def test_independent_local_and_central_orders_do_not_turn_a_raw_difference_into_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = {label: Path(tmp) / label for label in ('center', 'a', 'b')}
            for path in paths.values():
                with ZipFile(path, 'w') as archive:
                    for name in ('A', 'Z'):
                        entry = ZipInfo(name, repro_profile.CENTRAL_TIME)
                        entry.create_system = 3
                        entry.external_attr = 0o100644 << 16
                        archive.writestr(entry, name.encode())
            with ZipFile(paths['b']) as archive:
                start = archive.start_dir
            raw = bytearray(paths['b'].read_bytes())
            raw[10] ^= 1  # 로컬 시각만 다르다.
            middle = start + 47  # 중앙 헤더 46바이트와 파일명 한 글자
            raw[start:middle + 47] = raw[middle:middle + 47] + raw[start:middle]
            paths['b'].write_bytes(raw)
            summary = repro_profile.comparison_profile('linux-compile', {self.gav: paths})['summary']
            self.assertEqual(summary['normalized']['a_b'],
                             {'compared': 1, 'raw_identical': 0, 'normalized_identical': 1})
            self.assertFalse(summary['local_pass'])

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
