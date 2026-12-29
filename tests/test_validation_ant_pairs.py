import unittest

from verification.runtime.validation.ant import pairs


class CompilerPairs(unittest.TestCase):
    def test_equal_center_counts_hide_lost_gained_and_two_different_misses(self):
        field = pairs.options.FIELD
        center = {'A.class': b'a', 'B.class': b'b', field: b'c', 'D.class': b'd'}
        left = {'A.class': b'a', 'B.class': b'old', field: b'old', 'D.class': b'shared'}
        right = {'A.class': b'new', 'B.class': b'b', field: b'new', 'D.class': b'shared'}
        delta = pairs.difference(left, right, center)
        self.assertEqual(delta['lost_vs_center'], ['A.class'])
        self.assertEqual(delta['gained_vs_center'], ['B.class'])
        self.assertEqual(delta['changed_both_unmatched'], 1)
        self.assertEqual(delta['changed_paths'], ['A.class', 'B.class', field])
        self.assertTrue(delta['field_checks_changed'])

    def test_same_count_does_not_cover_replaced_inner_class(self):
        with self.assertRaisesRegex(ValueError, '클래스 경로'):
            pairs.difference({'Outer$1.class': b'x'}, {'Outer$2.class': b'x'}, {})

    def test_alternate_compiler_can_replace_a_synthetic_class(self):
        center = {'Outer$1.class': b'old', 'Outer$2.class': b'new'}
        left = {'Outer$1.class': b'old'}
        right = {'Outer$2.class': b'new', 'Outer$3.class': b'extra'}
        delta = pairs.difference(left, right, center, allow_path_changes=True)
        self.assertEqual(delta['lost_vs_center'], ['Outer$1.class'])
        self.assertEqual(delta['gained_vs_center'], ['Outer$2.class'])
        self.assertEqual(delta['changed_both_unmatched'], 1)
        self.assertEqual(delta['changed_paths'], sorted(center) + ['Outer$3.class'])

    def test_ant_echo_must_agree_with_image_probe(self):
        log = '''    java.home = /image/jre
    java.version = 1.8.0_504
    java.runtime.version = 1.8.0_504-b01
    java.vendor = Eclipse Adoptium
    java.vm.vendor = Eclipse Adoptium
    java.vm.name = OpenJDK 64-Bit Server VM
    java.vm.version = 25.504-b01
javac 1.8.0_504
    [echo] Apache Ant version 1.7.0 compiled on December 13 2006; Eclipse Adoptium 1.8.0_504-b01; aarch64
'''
        self.assertEqual(pairs.image_jdk(log, True)['java.runtime.version'], '1.8.0_504-b01')
        for old, new in [('javac 1.8.0_504', 'javac 1.8.0_514'), ('1.7.0', '1.7.1'),
                         ('; Eclipse Adoptium', '; Other'), ('504-b01;', '514-b01;')]:
            with self.subTest(value=new), self.assertRaises(ValueError):
                pairs.image_jdk(log.replace(old, new), True)
