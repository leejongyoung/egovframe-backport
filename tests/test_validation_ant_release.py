import unittest

from verification.runtime.validation.ant import __main__ as ant


class ReleaseTrace(unittest.TestCase):
    # Ant에서 두 실행이 같은 로그에 남는다. 실패한 원본의 줄을 성공한 실행으로 세면 안 된다.
    def setUp(self):
        self.log = '''ivy.configure:
BUILD FAILED
common-targets.xml: Could not create task antlib:fr.jayasoft.ivy.ant:configure
original-jar-exit=1
    java.home = /image/jre
    java.version = 1.8.0_504
    java.runtime.version = 1.8.0_504-b01
    java.vendor = Eclipse Adoptium
    java.vm.vendor = Eclipse Adoptium
    java.vm.name = OpenJDK 64-Bit Server VM
    java.vm.version = 25.504-b01
javac 1.8.0_504
init:
build.prepare:
statics.main:
copy.resources:
tiger.resources:
statics:
gen:
compile.main:
compile.source:
    [javac] Compiling 246 source files to classes
compile.tiger.source:
    [javac] Compiling 67 source files to classes
    [javac] Compiling 1 source file to classes
compile:
jar.pre:
jar.main:
jar.post:
jar:
BUILD SUCCESSFUL
'''

    def test_earlier_failure_cannot_supply_missing_compile_or_jar_target(self):
        for line in ('    [javac] Compiling 1 source file to classes\n', 'jar.main:\n'):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, '대상 순서'):
                ant.trace(line + self.log.replace(line, ''), [246, 67, 1])

    def test_ivy_target_label_does_not_explain_an_unrelated_failure(self):
        log = self.log.replace('antlib:fr.jayasoft.ivy.ant:configure', 'javac')
        with self.assertRaisesRegex(ValueError, 'Ivy'):
            ant.trace(log, [246, 67, 1])

    def test_compile_batches_cannot_be_merged_preserving_total(self):
        self.assertEqual(ant.trace(self.log, [246, 67, 1])['source_counts'], [246, 67, 1])
        log = self.log.replace('67 source files', '68 source files').replace(
            '    [javac] Compiling 1 source file to classes\n', '')
        with self.assertRaisesRegex(ValueError, '컴파일 수'):
            ant.trace(log, [246, 67, 1])
