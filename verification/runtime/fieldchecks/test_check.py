import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.validation_inputs import fingerprint
from verification.runtime.fieldchecks.assemble import MEMBERS, package
from verification.runtime.fieldchecks.check import FIELD, compare, contract, require_missing_parent, require_run


class AssemblyTest(unittest.TestCase):
    @staticmethod
    def archive(names):
        stream = BytesIO()
        with ZipFile(stream, 'w') as jar:
            jar.writestr('META-INF/MANIFEST.MF', 'Class-Path: unexpected.jar')
            jar.writestr('Extra.class', b'extra')
            for name in names:
                jar.writestr(name, name.encode())
        return stream.getvalue()

    def test_subset_is_stable_and_does_not_import_manifest_or_unrelated_classes(self):
        expected = {name: fingerprint(name.encode()) for name in MEMBERS}
        with TemporaryDirectory() as temp:
            first, second = Path(temp) / 'a.jar', Path(temp) / 'b.jar'
            package(self.archive(MEMBERS), first, expected)
            package(self.archive(reversed(MEMBERS)), second, expected)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with ZipFile(first) as jar:
                self.assertEqual(jar.namelist(), sorted(expected))
                self.assertTrue(all(entry.date_time == (1980, 1, 1, 0, 0, 0) for entry in jar.infolist()))

    def test_swapped_classes_do_not_pass_by_name_or_count(self):
        expected = {name: fingerprint(name.encode()) for name in MEMBERS}
        a, b = MEMBERS[:2]
        expected[a], expected[b] = expected[b], expected[a]
        with TemporaryDirectory() as temp, self.assertRaisesRegex(ValueError, '지문 불일치'):
            package(self.archive(MEMBERS), Path(temp) / 'subset.jar', expected)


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

    def test_unrelated_linkage_failure_does_not_confirm_missing_parent(self):
        error = 'Exception in thread "main" java.lang.NoClassDefFoundError: '
        for stderr in (error + FIELD + 'Helper', error + 'antlr/TokenStream', 'Caused by: ' + FIELD):
            with self.subTest(stderr=stderr), self.assertRaisesRegex(ValueError, '누락 대조 실패'):
                require_run(1, '', stderr, FIELD)

    def test_successful_process_must_report_validation_result(self):
        for status, output in [(0, ''), (0, 'validateEnglish=false\n'), (1, 'validateEnglish=true\n')]:
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, 'MVC 호출 실패'):
                require_run(status, output, '', None)

    def test_mvc_failure_must_be_specific_to_missing_parent(self):
        package = 'RteFieldChecks.java:21:44: compiler.err.doesnt.exist: org.springmodules.validation.commons\n'
        parent = 'RteFieldChecks.java:43:37: compiler.err.cant.resolve: kindname.class, FieldChecks, , \n'
        other = 'RteGenericValidator.java:19:17: compiler.err.doesnt.exist: org.slf4j\n'
        for errors in (package, parent, package + parent + other):
            with self.subTest(errors=errors), self.assertRaisesRegex(ValueError, '상위 클래스 누락 대조 실패'):
                require_missing_parent(1, errors)
