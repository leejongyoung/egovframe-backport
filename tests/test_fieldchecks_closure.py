import unittest
from io import BytesIO
from struct import pack
from zipfile import ZipFile

from verification.runtime.fieldchecks import check, closure


def class_bytes(owner, target):
    def utf8(value):
        raw = value.encode()
        return pack('>BH', 1, len(raw)) + raw

    # 배열 필드의 서술자에만 target이 있다. #7은 클래스처럼 보이는 문자열 상수다.
    pool = (utf8(owner) + pack('>BH', 7, 1) + utf8('java/lang/Object') + pack('>BH', 7, 3)
            + utf8('items') + utf8(f'[[L{target};') + utf8(f'L{closure.NAMESPACE}Decoy;') + pack('>BH', 8, 7))
    return (pack('>IHHH', 0xcafebabe, 0, 47, 9) + pool
            + pack('>11H', 0x21, 2, 4, 0, 1, 1, 5, 6, 0, 0, 0))


def archive(pairs):
    data = BytesIO()
    with ZipFile(data, 'w') as jar:
        for owner, target in pairs:
            jar.writestr(owner + '.class', class_bytes(owner, target))
    return data


class ClosureTest(unittest.TestCase):
    direct = closure.NAMESPACE + 'Direct'
    nested = closure.NAMESPACE + 'Nested'

    def test_descriptor_only_cycle_ignores_unreachable_classes_and_literals(self):
        source = archive([(check.FIELD, self.direct), (self.direct, self.nested), (self.nested, check.FIELD),
                          (closure.NAMESPACE + 'Unused', 'external/Unused')])
        with ZipFile(source) as jar:
            edges, members = closure.closure(jar)
        self.assertEqual(set(members), {x + '.class' for x in (check.FIELD, self.direct, self.nested)})
        self.assertIn(self.nested, edges[self.direct])
        self.assertIn(check.FIELD, edges[self.nested])

    def test_missing_transitive_class_is_not_external(self):
        source = archive([(check.FIELD, self.direct), (self.direct, self.nested)])
        with ZipFile(source) as jar, self.assertRaisesRegex(ValueError, '전이 클래스 누락: .*Nested'):
            closure.closure(jar)

    def test_external_class_requires_one_provider(self):
        edges = {check.FIELD: ['antlr/TokenStream']}
        with self.assertRaisesRegex(ValueError, '외부 클래스 누락: .*TokenStream'):
            closure.providers(edges, {})
        jars = {pin: archive([('antlr/TokenStream', 'java/lang/Object')]) for pin in (check.ANTLR, check.VALIDATOR)}
        with self.assertRaisesRegex(ValueError, '외부 클래스 중복: antlr/TokenStream'):
            closure.providers(edges, jars)
