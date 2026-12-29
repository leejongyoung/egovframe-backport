import tempfile
import unittest
from pathlib import Path

from tests.test_rebuild_report import jar
from tools import jar_compare, rebuild_report


class JarPayloadsTest(unittest.TestCase):
    def test_partial_class_match_and_empty_resource_set_are_not_matching_jars(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shared = {'A.class': b'a', jar_compare.MANIFEST: b'Manifest-Version: 1.0\n'}
            center = jar(root / 'center.jar', {**shared, 'B.class': b'b', 'C.class': b'c'})
            target = jar(root / 'local.jar', {**shared, 'B.class': b'new', 'D.class': b'd'})
            pair = jar_compare.compare(center, target)
        row = rebuild_report.Row('sample', 'g:sample:1', 'jar', official={'status': 'verified'},
                                 target={'path': target.name}, binary=pair)
        kinds = rebuild_report.payloads([row])['kinds']
        self.assertEqual(kinds['classes'], dict(matching_jars=0, different_jars=1, empty_jars=0,
                                                equal=1, changed=1, official_only=1, rebuilt_only=1))
        self.assertEqual(kinds['resources']['empty_jars'], 1)
        self.assertEqual(kinds['resources']['matching_jars'], 0)
        self.assertEqual(kinds['metadata']['matching_jars'], 1)
        self.assertEqual(rebuild_report.summary([row])['identical'], 0)

    def test_missing_jar_is_not_an_empty_pair_or_a_file_difference(self):
        rows = [rebuild_report.Row('.', 'g:root:1', 'pom'),
                rebuild_report.Row('mvc', 'g:mvc:1', 'jar', official={'status': 'verified'}),
                rebuild_report.Row('other', 'g:other:1', 'jar', official={'status': 'cache-missing'},
                                   target={'path': 'target/other-1.jar'}),
                rebuild_report.Row('both', 'g:both:1', 'jar', official={'status': 'unpinned'})]
        result = rebuild_report.payloads(rows)
        self.assertEqual(result['missing_targets'], ['g:mvc:1', 'g:both:1'])
        self.assertEqual(result['missing_references'], ['g:other:1', 'g:both:1'])
        for kind in jar_compare.KINDS:
            self.assertEqual(sum(result['kinds'][kind].values()), 0)
