import unittest
from struct import pack

from tests.test_validation_delta import attribute, fixture
from tools import mvc_delta as mvc, validation_delta as delta


def java8(**options):
    raw = fixture(**options)
    return raw[:6] + pack('>H', 52) + raw[8:]


class MvcDeltaTest(unittest.TestCase):
    def test_validation_versions_stay_separate_and_unknown_attributes_are_not_assumed_equal(self):
        with self.assertRaises(ValueError):
            delta.sections(java8())
        with self.assertRaises(ValueError):
            mvc.sections(fixture())
        unknown = java8(extra=attribute(9, b'opaque'))
        with self.assertRaises(ValueError):
            mvc.difference(unknown, unknown)

    def test_public_flags_body_and_debug_changes_cannot_mask_one_another(self):
        result = mvc.difference(java8(), java8(flags=10, constants=(9, 8), line=11))
        self.assertEqual([9, 10], result['declarations']['methods']['f()I'])
        self.assertEqual(0, result['members']['control']['public_protected_methods'])
        self.assertEqual(0, result['code']['operations']['f()I']['first_index'])
        self.assertEqual(['f()I'], result['debug']['LineNumberTable'])
        moved = mvc.difference(java8(), java8(constants=(8, 7), code=b'\x12\x0b\xac'))
        self.assertEqual({'pool_reindex': {'f()I': True}}, moved['code'])

    def test_switch_relocation_compares_keys_default_and_targets_after_ldc_w(self):
        def method(wide, op, key=-1, default=20, case=22):
            load = b'\x13\x00\x0a' if wide else b'\x12\x0a'
            pc = len(load)
            args = pack('>4i', default - pc, key, key, case - pc) if op == 0xaa else pack(
                '>4i', default - pc, 1, key, case - pc)
            code = load + bytes([op]) + bytes(3 - pc) + args + b'\x03\xac\x04\xac'
            return java8(code=code)

        for op in (0xaa, 0xab):
            old = method(False, op)
            widths = mvc.difference(old, method(True, op))['code']
            self.assertEqual({'ldc_width': {'f()I': {'12->13': 1}}}, widths)
            for change in ({'key': 0}, {'default': 22}, {'case': 20}):
                self.assertIn('operations', mvc.difference(old, method(True, op, **change))['code'])

    def test_resolved_invokedynamic_uses_handle_kind_descriptor_and_bootstrap_arguments(self):
        # #1 Utf8, #2 Class, #3 NameAndType, #4 Methodref, #5 MethodHandle,
        # #6 MethodType, #7 InvokeDynamic. BootstrapMethods 번호는 0부터 시작한다.
        raw = (pack('>HBH', 8, 1, 1) + b'C' + pack('>BH', 7, 1) + pack('>BHH', 12, 1, 1)
               + pack('>BHH', 10, 2, 3) + pack('>BBH', 15, 6, 4) + pack('>BH', 16, 1)
               + pack('>BHH', 18, 0, 3))
        with self.assertRaises(ValueError):
            delta.constant_pool(delta.Reader(raw))
        pool = delta.constant_pool(delta.Reader(raw), java8=True)
        code = b'\xba\x00\x07\x00\x00'
        with self.assertRaises(ValueError):
            tuple(delta.instructions(code, pool))
        row, = delta.instructions(code, pool, java8=True)
        body = delta.Reader(pack('>4H', 1, 5, 1, 6))
        bootstrap = mvc.extra_attribute('BootstrapMethods', body, pool)
        original = mvc.operation(*row, {}, bootstrap)
        self.assertEqual((0xba, (((15, 6, pool[4]), ((16, pool[1]),)), pool[3])), original)
        self.assertNotEqual(original, mvc.operation(*row, {}, [(pool[5], (pool[2],))]))

    def test_stack_map_compact_encoding_tracks_uninitialized_offsets(self):
        def decode(data, positions):
            rows = mvc.extra_attribute('StackMapTable', delta.Reader(data), [])
            return tuple(mvc.relocate('StackMapTable', rows, positions))

        narrow = decode(pack('>HBBH', 1, 69, 8, 2), {5: 2, 2: 1})
        wide = pack('>HBHBH', 1, 247, 6, 8, 3)
        self.assertEqual(narrow, decode(wide, {6: 2, 3: 1}))
        self.assertNotEqual(narrow, decode(wide, {6: 2, 3: 0}))

    def test_annotation_and_parameter_indices_do_not_hide_changed_values(self):
        def decode(name, data, pool):
            return mvc.extra_attribute(name, delta.Reader(data), [None, *pool])

        for name, body in [('RuntimeVisibleAnnotations', pack('>4HBH', 1, 1, 1, 2, ord('s'), 3)),
                           ('MethodParameters', pack('>BHH', 1, 3, 0x1000))]:
            old = decode(name, body, ['LType;', 'key', 'x'])
            self.assertNotEqual(old, decode(name, body, ['LType;', 'key', 'y']))
            self.assertEqual(old, decode(name, body.replace(b'\x00\x03', b'\x00\x04'), ['LType;', 'key', 'y', 'x']))

    def test_duplicate_cast_requires_same_type_and_unchanged_tail(self):
        cast = b'\xc0\x00\x02'
        old = java8(code=b'\x01' + cast + b'\x57\x03\xac')
        for extra, suffix, expected in [(cast, 3, 'C'), (cast, 4, None), (b'\xc0\x00\x04', 3, None)]:
            new = java8(code=b'\x01' + cast + extra + bytes([0x57, suffix, 0xac]))
            detail = mvc.difference(old, new)['code']['operations']['f()I']
            self.assertEqual(expected, detail.get('duplicate_checkcast'))
