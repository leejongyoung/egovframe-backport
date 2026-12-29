import unittest

from verification.runtime.mvc43.priority import MEMBER, loaded
from verification.runtime.mvc43.run import original_failure, validation_copy


# 선택 빌드는 -fae 전체 빌드와 달리 MVC 실패 직후 끝난다.
FAILURE = '''[INFO] Building org.egovframe.rte.root 4.3.2 [1/5]
[INFO] Building org.egovframe.rte.fdl.logging 4.3.2 [2/5]
[INFO] Building org.egovframe.rte.fdl.cmmn 4.3.2 [3/5]
[INFO] Building spring-modules-validation 0.9 [4/5]
[INFO] Building org.egovframe.rte.ptl.mvc 4.3.2 [5/5]
[INFO] 2 errors
[INFO] Reactor Summary:
[INFO] org.egovframe.rte.root 4.3.2 .... SUCCESS
[INFO] org.egovframe.rte.fdl.logging 4.3.2 .... SUCCESS
[INFO] org.egovframe.rte.fdl.cmmn 4.3.2 .... SUCCESS
[INFO] spring-modules-validation 0.9 .... SUCCESS
[INFO] org.egovframe.rte.ptl.mvc 4.3.2 .... FAILURE
[INFO] ---
[INFO] BUILD FAILURE
[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:3.14.0:compile (default-compile) on project org.egovframe.rte.ptl.mvc: Compilation failure:
[ERROR] /src/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java:[21,44] package org.springmodules.validation.commons does not exist
[ERROR] /src/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java:[43,37] cannot find symbol
[ERROR]   symbol: class FieldChecks
[ERROR] -> [Help 1]
'''


class ClassPriorityTest(unittest.TestCase):
    def test_same_jar_name_requires_exact_first_path_and_single_load(self):
        paths = ['/center/validation.jar', '/subset/validation.jar']
        search = f'[search path for class files: /jdk/rt.jar,{",".join(paths)}]\n'
        first, second = [f'[loading ZipFileIndexFileObject[{path}({MEMBER})]]' for path in paths]
        self.assertEqual(loaded(search + first, paths), first)
        for log in (search, search + second, search + first + '\n' + second, search + first + '\n' + first,
                    search + first.replace('/center/', '/other/center/'),
                    search + first.replace('FieldChecks.class', 'RteFieldChecks.class'),
                    search.replace(','.join(paths), ','.join(reversed(paths))) + first,
                    search + first.replace('[loading ', '[parsing started ')):
            with self.subTest(log=log), self.assertRaises(ValueError):
                loaded(log, paths)


class ValidationCopyTest(unittest.TestCase):
    def test_reactor_cannot_borrow_another_modules_copy_or_compile_record(self):
        header = '[INFO] Building spring-modules-validation 0.9 [4/5]\n'
        copied = '[INFO] Copying 428 resources from src/main/resources to target/classes\n'
        empty = '[INFO] No sources to compile\n'
        mvc = '[INFO] Building org.egovframe.rte.ptl.mvc 4.3.2 [5/5]\n'
        for text in (copied + header + empty + mvc, header + copied + mvc + empty,
                     header + copied.replace('428', '10') + empty + mvc,
                     header + copied + copied + empty + mvc):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validation_copy(text, 428)


class OriginalFailureTest(unittest.TestCase):
    def test_partial_reactor_must_end_at_missing_parent(self):
        result = original_failure(FAILURE, 1)
        self.assertEqual(result['projects']['spring-modules-validation'], 'SUCCESS')
        self.assertEqual(result['projects']['org.egovframe.rte.ptl.mvc'], 'FAILURE')
        for old, new in [('class FieldChecks', 'class Field'), ('2 errors', '3 errors'),
                         ('0.9 .... SUCCESS', '0.9 .... FAILURE'), ('[43,37]', '[44,37]'),
                         ('org.springmodules.validation.commons', 'org.apache.commons.validator')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                original_failure(FAILURE.replace(old, new), 1)

    def test_stale_failure_cannot_explain_success_or_another_run(self):
        for log, status in [(FAILURE, 0), (FAILURE + FAILURE, 1), (FAILURE, -9)]:
            with self.subTest(status=status), self.assertRaises(ValueError):
                original_failure(log, status)
