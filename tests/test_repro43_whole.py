import hashlib
import tempfile
import unittest
from pathlib import Path

from tools import reactor43, repeat_build, repro_profile
from verification.runtime.repro43 import whole


class OriginalTreeTest(unittest.TestCase):
    def test_build_output_is_ignored_but_a_validation_overlay_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root / 'Presentation' / reactor43.VALIDATION
            (module / 'target').mkdir(parents=True)
            (module / 'target/validation.jar').write_bytes(b'output')
            (module / 'pom.xml').write_bytes(b'<project/>')
            resource = module / 'src/main/resources/message.properties'
            resource.parent.mkdir(parents=True)
            resource.write_bytes(b'name=value')
            files = {path.relative_to(root).as_posix():
                     (False, hashlib.sha1(b'blob 10\0' + path.read_bytes()).hexdigest())
                     for path in (module / 'pom.xml', resource)}
            repeat_build.verify_source(root, files, built=True)
            extra = resource.parent / 'target/FieldChecks.class'
            extra.parent.mkdir()
            extra.write_bytes(b'overlay')
            with self.assertRaisesRegex(ValueError, 'FieldChecks'):
                repeat_build.verify_source(root, files, built=True)
            extra.unlink()
            resource.unlink()
            with self.assertRaisesRegex(ValueError, '누락'):
                repeat_build.verify_source(root, files, built=True)

    def test_equal_total_does_not_hide_a_module_with_no_compilation(self):
        log = ('[INFO] Building validation 0.9 [1/2]\n[INFO] No sources to compile\n'
               '[INFO] Building mvc 4.3.2 [2/2]\n'
               '[INFO] Compiling 26 source files with javac [debug parameters release 8] to target/classes\n')
        sources = {'validation': 0, 'mvc': 26}
        whole.compile_inputs(log, sources)
        with self.assertRaises(ValueError):
            whole.compile_inputs(log, {'validation': 26, 'mvc': 0})
        with self.assertRaises(ValueError):
            whole.compile_inputs(log.replace('release 8', 'release 17'), sources)


class CoverageTest(unittest.TestCase):
    def setUp(self):
        validation = repro_profile.VALIDATION
        self.report = {
            'builds': [{'exit': 1, 'reactor': {'projects': {reactor43.VALIDATION: 'SUCCESS',
                                                           reactor43.MVC: 'FAILURE'}}} for _ in whole.ARMS],
            'summary': {'expected': 2, 'identical': 1, 'a': {}, 'b': {}},
            'modules': {validation: {arm: {'sha256': '1' * 64} for arm in whole.ARMS},
                        whole.MVC: {'a': None, 'b': None}},
        }
        self.receipt = {'expected': 2, 'compared': 1, 'missing': 1, 'different': 0, 'identical': 1,
                        'passed': False, 'jars': [
                            {'gav': validation, 'status': 'identical', 'left': {'classes': 0}, 'right': {'classes': 0}},
                            {'gav': whole.MVC, 'status': 'missing-both', 'left': None, 'right': None}]}

    def test_both_missing_stays_in_denominator_and_out_of_compared(self):
        whole.classify(self.report, self.receipt)
        summary = self.report['summary']
        self.assertEqual((summary['compared'], summary['expected'], summary['mvc']), (1, 2, 'missing-both'))
        self.assertIn('FieldChecks', self.report['modules'][whole.MVC]['diagnostic'])

    def test_missing_jar_after_a_success_cannot_be_labeled_a_compile_failure(self):
        self.report['builds'][1]['reactor']['projects'][reactor43.MVC] = 'SUCCESS'
        with self.assertRaisesRegex(ValueError, '기본 JAR 유무'):
            whole.classify(self.report, self.receipt)

    def test_repeated_validation_supplement_and_false_pass_are_rejected(self):
        self.receipt['passed'] = True
        with self.assertRaisesRegex(ValueError, '성공 여부'):
            whole.classify(self.report, self.receipt)
        self.receipt['passed'] = False
        for key in ('left', 'right'):
            self.receipt['jars'][0][key]['classes'] = 418
        with self.assertRaisesRegex(ValueError, '클래스 보충'):
            whole.classify(self.report, self.receipt)
