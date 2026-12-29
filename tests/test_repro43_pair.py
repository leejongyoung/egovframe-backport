import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools import jar_compare, reactor43, recovery43
from verification.runtime.repro43 import pair, whole


def archive(path, files):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, 'x') as jar:
        for name, data in files.items():
            jar.writestr(name, data)
    return jar_compare.inventory(path).summary


class OverlayTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.module = Path('Presentation') / reactor43.MVC
        name = reactor43.MVC + '-4.3.2.jar'
        self.center = self.work / 'center'
        pin = archive(self.center / 'org/egovframe/rte' / reactor43.MVC / '4.3.2' / name,
                      {recovery43.CONSUMER_CLASS: b'center', 'Old.class': b'only in center'})
        self.original = {'a': None, 'b': None, 'status': 'missing-both', 'diagnostic': 'FieldChecks',
                         'center_sha256': pin['sha256']}
        self.paths = [self.work / 'overlay' / arm / 'source' / self.module / 'target' / name for arm in whole.ARMS]

    def compare(self, files):
        a, b = [archive(p, files) for p in self.paths]
        return pair.compare_module(self.work, self.center, self.module, self.original,
                                   {'gav': whole.MVC, 'status': 'identical', 'left': a, 'right': b})

    def test_matching_overlay_never_counts_as_original_or_center(self):
        result = self.compare({recovery43.CONSUMER_CLASS: b'local', 'New.class': b'only in overlay'})
        self.assertEqual(result['original']['status'], 'missing-both')
        self.assertIsNone(result['original']['a'])
        self.assertIsNone(result['original']['b'])
        for arm in whole.ARMS:
            self.assertFalse(result['overlay'][arm]['center_match'])
        sha = result['overlay']['a']['sha256']
        self.assertEqual(result['center_delta_by_sha256'][sha]['classes'],
                         {'center_only': 1, 'local_only': 1, 'changed': 1})

    def test_same_class_count_cannot_replace_consumer(self):
        with self.assertRaisesRegex(ValueError, 'RteFieldChecks'):
            self.compare({'Unrelated.class': b'local', 'Old.class': b'only in center'})

    def test_reusing_one_assembly_under_two_names_is_not_an_independent_build(self):
        a, b = self.work / 'a.jar', self.work / 'b.jar'
        archive(a, {'FieldChecks.class': b'local'})
        b.hardlink_to(a)
        with self.assertRaisesRegex(ValueError, '별도 생성'):
            pair.independent((a, b))
