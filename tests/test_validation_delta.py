import unittest
from struct import pack

from tools import validation_delta as delta


def attribute(index, body):
    return pack('>HI', index, len(body)) + body


def fixture(*, constants=(7, 8), code=b'\x12\x0a\xac', line=10, flags=9, handlers=(), extra=b''):
    # major 49. public static int f(): ldc #10; ireturn. #11은 재배치 대조용이다.
    pool = (b'C', 1, b'java/lang/Object', 3, b'f', b'()I', b'Code', b'LineNumberTable', b'Vendor')
    raw = b''.join(pack('>BH', 7, value) if isinstance(value, int) else pack('>BH', 1, len(value)) + value
                   for value in pool)
    raw += b''.join(pack('>Bi', 3, value) for value in constants)
    header = pack('>IHHH', 0xcafebabe, 0, 49, len(pool) + len(constants) + 1)
    members = pack('>10H', 0x21, 2, 4, 0, 0, 1, flags, 5, 6, 1)
    body = pack('>HHI', 1, 0, len(code)) + code + pack('>H', len(handlers))
    body += b''.join(pack('>4H', *entry) for entry in handlers)
    body += pack('>H', 1) + attribute(8, pack('>3H', 1, 0, line))
    return header + raw + members + attribute(7, body) + pack('>H', bool(extra)) + extra


class ValidationDeltaTest(unittest.TestCase):
    def test_line_numbers_alone_and_unrecognized_attribute_changes_are_distinct(self):
        original = fixture(extra=attribute(9, b'a'))
        debug = fixture(line=11, extra=attribute(9, b'a'))
        unknown = fixture(line=11, extra=attribute(9, b'b'))
        self.assertEqual('debug_only', delta.difference(original, debug)['group'])
        self.assertEqual({'group': 'metadata', 'changes': ['attribute:LineNumberTable', 'attribute:Vendor']},
                         delta.difference(original, unknown))

    def test_reordered_pool_and_changed_constant_at_same_index_are_not_conflated(self):
        original = fixture()
        reordered = fixture(constants=(8, 7), code=b'\x12\x0b\xac')
        self.assertEqual({'group': 'pool_layout', 'changes': ['code_bytes', 'pool']},
                         delta.difference(original, reordered))
        changed = fixture(constants=(9, 8))
        self.assertEqual({'group': 'instructions', 'changes': ['instructions', 'pool', 'pool_entries']},
                         delta.difference(original, changed))
        self.assertEqual('pool_entries', delta.difference(original, fixture(constants=(7, 8, 8)))['group'])

    def test_width_access_and_handler_differences_survive_line_changes(self):
        wide = fixture(code=b'\x13\x00\x0a\xac', line=11)
        self.assertEqual('instructions', delta.difference(fixture(), wide)['group'])
        self.assertEqual('declarations', delta.difference(fixture(), fixture(flags=0x19, line=11))['group'])
        code = b'\x12\x0a\xac\x57\x03\xac'
        original = fixture(code=code, handlers=[(0, 2, 3, 0)])
        changed = fixture(code=code, handlers=[(0, 3, 3, 0)], line=11)
        self.assertEqual('code_structure', delta.difference(original, changed)['group'])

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
