import unittest

from tests.test_notice_audit import class_bytes
from tools import validation_origin as origin


class ValidationOriginTest(unittest.TestCase):
    def test_generated_helpers_use_sourcefile_not_name_or_generator_comment(self):
        header = b'// $ANTLR 2.7.5: "Grammar.g" -> "Parser.java"$'
        source = 'pkg/Tokens.java'
        classes = {name + '.class': class_bytes(name, 'Tokens.java') for name in ('pkg/Tokens', 'pkg/Helper$1')}
        result = origin.source_map(classes, {source: header + b'\r\n'}, {source: header + b'\n'},
                                   {source: 'src/java/'})[source]
        self.assertEqual(set(result['classes']), {'pkg/Tokens.class', 'pkg/Helper$1.class'})
        self.assertEqual(result['generated_header'], header.decode())
        self.assertEqual(result['comparison'], 'crlf-only')
        self.assertNotEqual(result['sha256'], result['tag_sha256'])

    def test_matching_stem_does_not_substitute_for_missing_attribute_or_wrong_package(self):
        for count, filename, message in ((0, 'A.java', 'SourceFile 누락'), (1, 'B.java', 'pkg/B.java')):
            with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, message):
                binary = {'pkg/A.class': class_bytes('pkg/A', filename, attribute_count=count)}
                origin.link_classes(binary, ['pkg/A.java', 'other/B.java'])

    def test_equal_counts_do_not_hide_unreferenced_java(self):
        classes = {name + '.class': class_bytes(name, 'A.java') for name in ('pkg/A', 'pkg/B')}
        with self.assertRaisesRegex(ValueError, 'pkg/B.java: 참조 클래스 누락'):
            origin.link_classes(classes, ['pkg/A.java', 'pkg/B.java'])
