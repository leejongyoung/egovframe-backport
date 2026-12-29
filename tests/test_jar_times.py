import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZipInfo

from tools import jar_times


POM = 'META-INF/maven/org.example/demo/pom.xml'
EVEN = (2026, 12, 31, 23, 59, 58)
NEXT = (2027, 1, 1, 0, 0, 0)


class JarTimesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.left = self.root / 'official.jar'
        self.right = self.root / 'target/demo.jar'
        self.right.parent.mkdir()

    def test_independent_local_clock_and_extra_do_not_hide_behind_identical_central_records(self):
        for path, local in ((self.left, EVEN), (self.right, NEXT)):
            with ZipFile(path, 'w') as jar:
                entry = ZipInfo('A.class', local)
                if path == self.left:
                    entry.extra = b'UT\x05\x00\x01\x00\x00\x00\x00'
                jar.writestr(entry, b'code')
                # ZipFile은 닫을 때 이 값으로 중앙 디렉터리를 쓴다.
                entry.date_time = NEXT
                entry.extra = b''
        result = jar_times.compare(self.left, self.right)
        self.assertEqual(result['counts']['date_time'], 0)
        self.assertEqual(result['counts']['local_date_time'], 1)
        self.assertEqual(result['official']['header_disagreements']['A.class'],
                         {'local': '2026-12-31T23:59:58', 'central': '2027-01-01T00:00:00'})
        self.assertEqual(result['official']['local_extra_ids'], {'0x5455': 1})
        self.assertEqual(result['official']['central_extra_ids'], {})
        self.assertEqual(result['counts']['local_extra'], 1)
        with self.assertRaisesRegex(ValueError, '중앙·로컬'):
            jar_times.clocks({'center': jar_times.jar_compare.inventory(self.left)})

    def test_fixed_time_bound_excludes_one_sided_entries_and_preserves_equal_extras(self):
        for path in (self.left, self.right):
            with ZipFile(path, 'w') as jar:
                jar.writestr(ZipInfo('p/', EVEN), b'')
                jar.writestr(ZipInfo('p/A.class', EVEN), b'code')
                entry = ZipInfo(POM, NEXT if path == self.left else EVEN)
                entry.extra = b'UT\x01\x00\x00'
                jar.writestr(entry, b'pom')
                if path == self.right:
                    jar.writestr(ZipInfo('only.xml', NEXT), b'x')
        result = jar_times.compare(self.left, self.right, module=self.root)
        self.assertEqual(result['counts']['official_best_fixed_matches'], 2)
        self.assertEqual(result['counts']['rebuilt_best_fixed_matches'], 3)
        self.assertEqual(result['counts']['rebuilt_only'], 1)
        self.assertEqual(result['counts']['extra'], 0)
        self.assertEqual(result['counts']['official_with_extra'], 1)
        self.assertEqual(result['official']['central_times']['2027-01-01T00:00:00'], {'pom.xml': 1})
        self.assertEqual(result['rebuilt_mtimes']['resources'], {'unavailable': 1})

    def test_kst_input_mtime_rounds_down_without_using_host_timezone(self):
        for path in (self.left, self.right):
            with ZipFile(path, 'w') as jar:
                jar.writestr(ZipInfo(POM, EVEN), b'pom')
                jar.writestr(ZipInfo('A.class', NEXT), b'code')
        pom = self.root / 'pom.xml'
        cls = self.right.parent / 'classes/A.class'
        cls.parent.mkdir()
        epoch = int(datetime(2026, 12, 31, 14, 59, 59, tzinfo=timezone.utc).timestamp())
        for path in (pom, cls):
            path.touch()
            os.utime(path, (epoch, epoch + 0.75))
        counts = jar_times.compare(self.left, self.right, module=self.root)['rebuilt_mtimes']
        self.assertEqual(counts['pom.xml'], {'matched': 1})
        self.assertEqual(counts['classes'], {'different': 1})

    def test_offset_is_signed_and_path_matched_across_midnight(self):
        before, after = datetime(*EVEN), datetime(*NEXT)
        left = {'a': after, 'b': before}
        right = {'b': after, 'a': before}
        self.assertEqual(jar_times.offsets(left, right), {-2: 1, 2: 1})
        with self.assertRaises(ValueError):
            jar_times.offsets(left, {'a': after, 'c': before})

    def test_clock_groups_preserve_paths_when_only_pom_breaks_fixed_shift(self):
        for path in (self.left, self.right):
            with ZipFile(path, 'w') as jar:
                jar.writestr(ZipInfo('A.class', NEXT), b'code')
                jar.writestr(ZipInfo(POM, EVEN if path == self.left else NEXT), b'pom')
        local = jar_times.jar_compare.inventory(self.right)
        result = jar_times.clocks({'center': jar_times.jar_compare.inventory(self.left),
                                   'mac': local, 'linux': local})
        self.assertEqual(result['profiles']['center']['spread_seconds'], 2)
        self.assertEqual(result['profiles']['linux']['spread_seconds'], 0)
        self.assertEqual(result['offset_seconds']['mac_to_linux'], {0: 2})
        self.assertEqual(result['offset_seconds']['linux_to_center'], {-2: 1, 0: 1})
        by_time = {group['times']['center']: group['paths'] for group in result['entries']}
        self.assertEqual(by_time, {'2026-12-31T23:59:58': [POM], '2027-01-01T00:00:00': ['A.class']})

    def test_truncated_extra_is_not_counted_as_absent(self):
        for raw in (b'UT\x01', b'UT\x05\x00\x01'):
            with self.subTest(raw=raw), self.assertRaises(BadZipFile):
                jar_times.extra_ids(raw)
