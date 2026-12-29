import unittest

from verification.runtime.fieldchecks.check import FIELD, compare, contract, require_missing_parent


class FieldChecksTest(unittest.TestCase):
    listing = '''public class org.springmodules.validation.commons.FieldChecks implements java.io.Serializable
Constant pool:
    #1 = Class              #10           // org/springmodules/validation/commons/FieldChecks
    #2 = InterfaceMethodref #11.#12       // org/apache/commons/logging/Log.debug:(Ljava/lang/Object;)V
{
  public static final java.lang.String FIELD_TEST_NULL = "NULL";
    descriptor: Ljava/lang/String;
  protected static java.lang.String extractValue(java.lang.Object, org.apache.commons.validator.Field);
    descriptor: (Ljava/lang/Object;Lorg/apache/commons/validator/Field;)Ljava/lang/String;
}
'''

    def test_same_count_does_not_preserve_api(self):
        center = contract(self.listing, [FIELD])
        for old, new in [('implements java.io.Serializable', ''), ('protected static', 'public static'),
                         ('"NULL"', '"NOTNULL"'), (';)Ljava/lang/String;', ';)Ljava/lang/Object;')]:
            candidate = contract(self.listing.replace(old, new), [FIELD])
            with self.subTest(change=new), self.assertRaisesRegex(ValueError, '형식|공개·보호 선언'):
                compare('rebuilt', center, candidate)

    def test_same_declarations_do_not_preserve_dependency_call(self):
        center = contract(self.listing, [FIELD])
        for old, new in [('InterfaceMethodref', 'Methodref'), ('Log.debug', 'Log.error'),
                         ('Object;)V', 'Object;Ljava/lang/Throwable;)V')]:
            candidate = contract(self.listing.replace(old, new), [FIELD])
            with self.subTest(change=new), self.assertRaisesRegex(ValueError, '참조 심벌.*Log.debug'):
                compare('rebuilt', center, candidate)

    def test_mvc_failure_must_be_specific_to_missing_parent(self):
        package = 'RteFieldChecks.java:21:44: compiler.err.doesnt.exist: org.springmodules.validation.commons\n'
        parent = 'RteFieldChecks.java:43:37: compiler.err.cant.resolve: kindname.class, FieldChecks, , \n'
        other = 'RteGenericValidator.java:19:17: compiler.err.doesnt.exist: org.slf4j\n'
        for errors in (package, parent, package + parent + other):
            with self.subTest(errors=errors), self.assertRaisesRegex(ValueError, '상위 클래스 누락 대조 실패'):
                require_missing_parent(1, errors)
