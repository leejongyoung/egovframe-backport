import unittest

from tools.reactor43 import MVC, ROOT, VALIDATION, verify


MODULES = {ROOT: 'pom', VALIDATION: 'jar', MVC: 'jar', 'other': 'pom'}
FILE = '/work/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java'


def log(control=False, recovered=False):
    names = [name for name in MODULES if not control or name != VALIDATION]
    lines = ['[INFO] Reactor Build Order:', *(f'[INFO] {name}  [{MODULES[name]}]' for name in names)]
    rows = []
    for i, name in enumerate(names, 1):
        version = '0.9' if name == VALIDATION else '4.3.2'
        lines.extend([f'[INFO] Building {name} {version} [{i}/{len(names)}]',
                      f'[INFO] --- clean:3.2.0:clean (default-clean) @ {name} ---'])
        status = 'SUCCESS'
        if name == MVC and not (control or recovered):
            lines.append(f'[INFO] --- compiler:3.14.0:compile (default-compile) @ {name} ---')
            status = 'FAILURE'
        elif MODULES[name] == 'jar':
            lines.extend(['[INFO] Not compiling test sources', '[INFO] Tests are skipped.',
                          f'[INFO] --- jar:3.5.0:jar (default-jar) @ {name} ---'])
        label = name if control else f'{name} {version}'
        rows.append(f'[INFO] {label} .... {status} [ 1 s]')
    lines.append('[INFO] Reactor Summary' + (f' for {ROOT} 4.3.2:' if control else ':'))
    lines.extend(rows)
    lines.extend(['[INFO] -----', '[INFO] BUILD SUCCESS' if control or recovered else '[INFO] BUILD FAILURE'])
    if not (control or recovered):
        lines.extend(['[ERROR] Failed to execute goal org.apache.maven.plugins:maven-compiler-plugin:3.14.0:compile '
                      f'(default-compile) on project {MVC}: Compilation failure: Compilation failure:',
                      f'[ERROR] {FILE}:[21,44] package org.springmodules.validation.commons does not exist',
                      f'[ERROR] {FILE}:[43,37] cannot find symbol', '[ERROR]   symbol: class FieldChecks',
                      '[ERROR] -> [Help 1]'])
    return '\n'.join(lines) + '\n'


class Reactor43Test(unittest.TestCase):
    def test_source_failure_and_external_control_are_distinct(self):
        source = verify(log(), MODULES)
        self.assertEqual('FAILURE', source['build'])
        self.assertEqual('SUCCESS', source['projects'][ROOT])
        self.assertEqual('FAILURE', source['projects'][MVC])
        control = verify(log(True), MODULES, control=True)
        self.assertNotIn(VALIDATION, control['projects'])
        self.assertEqual('SUCCESS', control['projects'][MVC])
        with self.assertRaises(ValueError):
            verify(log(True), MODULES)

    def test_recovery_requires_full_success_not_an_original_or_external_control(self):
        recovered = log(recovered=True)
        self.assertEqual(len(MODULES), verify(recovered, MODULES, recovered=True)['success'])
        with self.assertRaises(ValueError):
            verify(recovered, MODULES)
        for text in [log(), log(True), recovered.replace(f'{MVC} 4.3.2 .... SUCCESS', f'{MVC} 4.3.2 .... SKIPPED'),
                     recovered.replace(f':jar (default-jar) @ {MVC}', 'missing')]:
            with self.assertRaises(ValueError):
                verify(text, MODULES, recovered=True)
        with self.assertRaises(ValueError):
            verify(recovered, MODULES, control=True, recovered=True)

    def test_reject_incomplete_or_different_build(self):
        row = '[INFO] other 4.3.2 .... SUCCESS [ 1 s]\n'
        for old, new in [(row, ''), (row, row * 2), ('other', 'substitute'),
                         (f'{ROOT} 4.3.2 .... SUCCESS', f'{ROOT} 4.3.2 .... FAILURE'),
                         ('other 4.3.2 .... SUCCESS', 'other 4.3.2 .... SKIPPED'),
                         ('BUILD FAILURE', 'BUILD SUCCESS'), ('Not compiling test sources', ''),
                         ('default-jar', 'default-install'), ('default-clean', 'other'),
                         ('symbol: class FieldChecks', 'symbol: class FieldChecksExtra'),
                         ('RteFieldChecks.java', 'Other.java'), ('[21,44]', '[22,44]'),
                         ('maven-compiler-plugin', 'maven-resources-plugin')]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                verify(log().replace(old, new), MODULES)

    def test_missing_from_entire_log_or_combined_runs(self):
        with self.assertRaisesRegex(ValueError, 'missing'):
            verify(log(), {**MODULES, 'missing': 'jar'})
        with self.assertRaises(ValueError):
            verify(log() + log(True), MODULES)
