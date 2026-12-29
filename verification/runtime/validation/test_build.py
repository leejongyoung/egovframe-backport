import unittest

from tools.validation_inputs import FIELD
from verification.runtime.validation.build import compare


class AssemblyTest(unittest.TestCase):
    field = FIELD + '.class'
    parser = 'org/springmodules/validation/bean/conf/namespace/AnnotationBasedValidatorBeanDefinitionParser.class'
    legacy = bytes.fromhex('cafebabe0000002f')
    tiger = bytes.fromhex('cafebabe00000031')
    center = {field: legacy, parser: tiger}

    def test_equal_count_cannot_hide_missing_consumer_class(self):
        files = {'other/FieldChecks.class': self.legacy, self.parser: self.tiger}
        with self.assertRaisesRegex(ValueError, '누락.*commons/FieldChecks.class'):
            compare(files, self.center, {})

    def test_same_major_histogram_cannot_hide_wrong_source_partition(self):
        files = {self.field: self.tiger, self.parser: self.legacy}
        with self.assertRaisesRegex(ValueError, 'major'):
            compare(files, self.center, {})

    def test_source_jar_tld_cannot_replace_git_resource(self):
        path = 'META-INF/valang.tld'
        git = b'<taglib><tag><name>codebase</name><body-content>empty</body-content></tag></taglib>'
        files = {**self.center, path: git.replace(b'empty', b'None')}
        with self.assertRaisesRegex(ValueError, 'Git 리소스'):
            compare(files, self.center, {path: git})

    def test_byte_differences_are_not_missing_classes_or_exact_matches(self):
        files = {**self.center, self.field: self.legacy + b'\x00\x01'}
        result = compare(files, self.center, {})
        self.assertEqual(1, result['identical_classes'])
        self.assertFalse(result['field_checks_identical'])
