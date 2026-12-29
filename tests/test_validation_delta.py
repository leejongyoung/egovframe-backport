import unittest
from struct import pack

from tools import validation_delta as delta


def attribute(index, body):
    return pack('>HI', index, len(body)) + body


def fixture(*, constants=(7, 8), code=b'\x12\x0a\xac', line=10, flags=9, class_flags=0x21, handlers=(), extra=b''):
    # major 49. public static int f(): ldc #10; ireturn. #11은 재배치 대조용이다.
    pool = (b'C', 1, b'java/lang/Object', 3, b'f', b'()I', b'Code', b'LineNumberTable', b'Vendor')
    raw = b''.join(pack('>BH', 7, value) if isinstance(value, int) else pack('>BH', 1, len(value)) + value
                   for value in pool)
    index = len(pool) + 1
    for value in constants:
        if isinstance(value, bytes):
            raw += pack('>BH', 1, len(value)) + value + pack('>BH', 8, index)
            index += 2
        else:
            raw += pack('>Bi', 3, value)
            index += 1
    header = pack('>IHHH', 0xcafebabe, 0, 49, index)
    members = pack('>10H', class_flags, 2, 4, 0, 0, 1, flags, 5, 6, 1)
    body = pack('>HHI', 1, 0, len(code)) + code + pack('>H', len(handlers))
    body += b''.join(pack('>4H', *entry) for entry in handlers)
    body += pack('>H', 1) + attribute(8, pack('>3H', 1, 0, line))
    return header + raw + members + attribute(7, body) + pack('>H', bool(extra)) + extra


class ValidationDeltaTest(unittest.TestCase):
    def test_line_numbers_alone_and_unrecognized_attribute_changes_are_distinct(self):
        original = fixture(extra=attribute(9, b'a'))
        debug = fixture(line=11, extra=attribute(9, b'a'))
        unknown = fixture(line=11, extra=attribute(9, b'b'))
        change = delta.difference(original, debug)
        self.assertEqual('debug_only', change['group'])
        self.assertEqual({'removed': 1, 'added': 1}, change['detail']['tables']['LineNumberTable']['f()I'])
        self.assertEqual({'group': 'metadata', 'changes': ['attribute:LineNumberTable', 'attribute:Vendor'],
                          'detail': {'kind': 'metadata:Vendor'},
                          'review': {'cause': 'metadata:Vendor', 'methods': {'f()I': ['LineNumberTable']}}},
                         delta.difference(original, unknown))

    def test_reordered_pool_and_changed_constant_at_same_index_are_not_conflated(self):
        original = fixture()
        reordered = fixture(constants=(8, 7), code=b'\x12\x0b\xac')
        self.assertEqual({'group': 'pool_layout', 'changes': ['code_bytes', 'pool'],
                          'detail': {'kind': 'pool_layout'},
                          'review': {'cause': 'pool_layout', 'methods': {'f()I': ['pool_reindex']}}},
                         delta.difference(original, reordered))
        changed = delta.difference(original, fixture(constants=(9, 8)))
        self.assertEqual('instructions', changed['group'])
        self.assertEqual(['instructions', 'pool', 'pool_entries'], changed['changes'])
        self.assertEqual('operations', changed['detail']['methods']['f()I']['kind'])
        self.assertEqual('pool_entries', delta.difference(original, fixture(constants=(7, 8, 8)))['group'])

    def test_width_access_and_handler_differences_survive_line_changes(self):
        wide = fixture(code=b'\x13\x00\x0a\xac', line=11)
        self.assertEqual('instructions', delta.difference(fixture(), wide)['group'])
        self.assertEqual('declarations', delta.difference(fixture(), fixture(flags=0x19, line=11))['group'])
        code = b'\x12\x0a\xac\x57\x03\xac'
        original = fixture(code=code, handlers=[(0, 2, 3, 0)])
        changed = fixture(code=code, handlers=[(0, 3, 3, 0)], line=11)
        self.assertEqual('code_structure', delta.difference(original, changed)['group'])

    def test_declaration_keeps_overlapping_method_change_and_flag_direction(self):
        detail = delta.difference(fixture(flags=0x19), fixture(class_flags=0x31, code=b'\x13\x00\x0a\xac'))['detail']
        self.assertEqual({'class': [0x21, 0x31], 'methods': {'f()I': [0x19, 9]}}, detail['access_flags'])
        self.assertEqual(1, detail['methods']['f()I']['ldc_to_ldc_w'])

    def test_width_only_requires_relocated_branches_and_exception_boundaries(self):
        suffix = b'\xac\x03\xac\x57\x04\xac'
        original = fixture(code=b'\x03\x99\x00\x06\x12\x0a' + suffix, handlers=[(4, 6, 9, 0)])

        def compare(jump=7, end=7, constant=7):
            wider = fixture(code=bytes([3, 0x99, 0, jump, 0x13, 0, 10]) + suffix,
                            handlers=[(4, end, 10, 0)], constants=(constant, 8))
            return delta.difference(wider, original)['detail']['methods']['f()I']

        self.assertEqual(1, compare()['ldc_w_to_ldc'])
        for changed in (compare(jump=3), compare(end=8), compare(constant=9)):
            self.assertEqual('operations', changed['kind'])

    def test_string_load_join_compares_values_not_only_instruction_counts(self):
        original = fixture(constants=(b'ab', b'cd'), code=b'\x12\x0b\x57\x12\x0d\x57\x03\xac')
        for value, kind in ((b'abcd', 'string_join'), (b'cdab', 'operations')):
            rebuilt = fixture(constants=(value,), code=b'\x12\x0b\x57\x03\xac')
            self.assertEqual(kind, delta.difference(original, rebuilt)['detail']['methods']['f()I']['kind'])

    def test_pool_cause_requires_matching_class_name_and_local_reference(self):
        name, local, empty = (1, b'C'), (1, b'i'), (1, b'')
        old = {'pool_entries': delta.Counter([local, empty]),
               'attribute:LocalVariableTable': {'owner': [((b'', local, (1, b'I'), 1),)]}}
        new = {'pool_entries': delta.Counter([(7, name), name])}
        self.assertEqual('class_utf8_added+empty_utf8_removed+local_utf8_removed', delta.pool_cause(old, new))
        del old['attribute:LocalVariableTable']
        new['pool_entries'][name] += 1
        self.assertEqual('empty_utf8_removed+other_added+other_removed', delta.pool_cause(old, new))

    def test_inner_class_reordering_preserves_multiplicity(self):
        def cause(rows):
            def side(values):
                return {'attribute:InnerClasses': {('class',): [values]}, 'instructions': {}}
            return delta.review('metadata', {'attribute:InnerClasses'}, {'kind': 'metadata:InnerClasses'},
                                side(('A', 'B', 'B')), side(rows))['cause']
        self.assertEqual('metadata:InnerClasses_order', cause(('B', 'A', 'B')))
        self.assertEqual('metadata:InnerClasses', cause(('B', 'A', 'A')))

    def test_decrement_pattern_checks_slot_and_signed_increment(self):
        old = fixture(code=b'\x1b\x59\x04\x64\x3c\xac')
        for slot, increment, signal in ((1, 255, 'decrement_to_iinc'), (2, 255, 'operations'), (1, 1, 'operations')):
            new = fixture(code=bytes([0x1b, 0x84, slot, increment, 0xac]), line=11)
            review = delta.difference(old, new)['review']
            self.assertEqual([signal, 'LineNumberTable'], review['methods']['f()I'])
            if signal == 'decrement_to_iinc':
                self.assertEqual({'pc': [1, 1], 'slot': 1}, review['decrement_sites']['f()I'])

    def test_review_counts_overloads_and_overlapping_signals_once_per_class(self):
        result = delta.review_summary({
            'C.class': {'cause': 'pool_layout', 'methods': {
                'f()I': ['pool_reindex', 'LineNumberTable'], 'f(I)I': ['pool_reindex']}},
            'D.class': {'cause': 'pool_layout', 'methods': {'f()I': ['pool_reindex']}},
            'E.class': {'cause': 'declarations:class', 'methods': {}},
        })
        self.assertEqual(3, result['distinct_methods'])
        self.assertEqual({'methods': 3, 'classes': 2}, result['signals']['pool_reindex'])
        self.assertEqual({'pool_layout': 2, 'declarations:class': 1}, result['causes'])

    def test_history_rejects_reassigned_classes_even_with_equal_totals(self):
        debug = {'group': 'debug_only', 'changes': ['attribute:LineNumberTable']}
        same = {'group': 'identical', 'changes': []}
        old = {'different': 1, 'paths': {'A.class': debug, 'B.class': same}}
        new = {'different': 1, 'paths': {'A.class': same, 'B.class': debug}}
        with self.assertRaises(ValueError):
            delta.check_history(old, new)

    def test_switch_offsets_wide_iinc_and_invokeinterface_count_are_not_pool_indices(self):
        pool = [None, 'first', 'first']
        for switch in (pack('>B3x5i', 0xaa, 0, -1, 0, 0x1201, 0), pack('>B3x4i', 0xab, 0, 1, 0x1201, 0)):
            prefix = switch + b'\xc4\x84\x00\x12\x12\x01\xb9\x00'
            original = tuple(delta.instructions(prefix + b'\x01\x01\x00', pool))
            self.assertEqual(original, tuple(delta.instructions(prefix + b'\x02\x01\x00', pool)))
            self.assertNotEqual(original, tuple(delta.instructions(prefix + b'\x01\x02\x00', pool)))
            self.assertNotEqual(original, tuple(delta.instructions(prefix.replace(b'\x12\x01', b'\x12\x02')
                                                                   + b'\x01\x01\x00', pool)))

    def test_truncated_attribute_and_trailing_bytes_stop_comparison(self):
        original = fixture()
        for invalid in (original[:-4], original + b'\x00', fixture(code=b'\x13\x00')):
            with self.assertRaises(ValueError):
                delta.difference(original, invalid)
