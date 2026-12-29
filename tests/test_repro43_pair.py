import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import jar_compare, reactor43, recovery43, repro_profile, validation_inputs as vi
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


class ValidationBytesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.original = {'rules.xml': b'git', vi.EMBEDDED: b'pom', 'META-INF/MANIFEST.MF': b'Manifest-Version: 1.0\n'}
        self.inner = 'Example$1.class'
        header = b'\xca\xfe\xba\xbe\x00\x00\x00\x31'
        self.files = self.original | {self.inner: header + b'inner', vi.FIELD + '.class': header + b'compiled'}
        self.center = self.jar('center', self.files | {self.inner: header + b'published'})
        self.retained = {'original': self.jar('source', self.original), 'overlay': self.jar('rebuilt', self.files)}
        self.evidence = {'center_sha256': self.center.summary['sha256'], 'identical_classes': 1,
                         'tree_sha256': vi.inventory(self.files, False)['tree_sha256'],
                         'receipt_sha256': 'a' * 64, 'sha256': 'b' * 64}

    def jar(self, name, files, stamp=(2025, 12, 31, 0, 0, 0)):
        path = self.work / (name + '.jar')
        with ZipFile(path, 'x') as jar:
            for entry, data in files.items():
                jar.writestr(ZipInfo(entry, stamp), data)
        return jar_compare.inventory(path)

    def compare(self, local):
        trace = {'reconstructed': local.summary, 'assembly': self.evidence}
        return pair.validation_bytes(self.center, local, self.retained, trace, 'overlay')

    def test_distinguishes_added_classes_from_supplier_matches_despite_packaging_difference(self):
        local = self.jar('local', self.files, repro_profile.CENTRAL_TIME)
        result = self.compare(local)
        self.assertEqual(result['center_identical'], {'classes': 1, 'resources': 1})
        self.assertEqual(result['source_only'], {'added_classes': 2, 'identical_resources': 1,
                                                 'sha256': self.retained['original'].summary['sha256']})
        self.assertNotEqual(result['retained_sha256'], local.summary['sha256'])

    def test_retained_archive_cannot_replace_fresh_output_even_with_identical_payloads(self):
        with self.assertRaisesRegex(ValueError, '고정 시각'):
            self.compare(self.retained['overlay'])

    def test_replacing_both_local_and_control_cannot_bypass_receipt_with_same_match_count(self):
        files = self.files | {self.inner: self.files[self.inner] + b'changed'}
        self.retained['overlay'] = self.jar('substitute', files)
        with self.assertRaisesRegex(ValueError, '조립 영수증'):
            self.compare(self.jar('local', files, repro_profile.CENTRAL_TIME))

    def test_rejects_relabelled_maven_metadata_even_if_payload_trees_match(self):
        files = self.files | {vi.EMBEDDED.replace('.xml', '.properties'): b'version=other'}
        with self.assertRaisesRegex(ValueError, '보관 대조군'):
            self.compare(self.jar('local', files, repro_profile.CENTRAL_TIME))

    def test_control_with_injected_class_is_not_source_only(self):
        self.retained['original'] = self.retained['overlay']
        with self.assertRaisesRegex(ValueError, '보관 대조군'):
            self.compare(self.jar('local', self.files, repro_profile.CENTRAL_TIME))
