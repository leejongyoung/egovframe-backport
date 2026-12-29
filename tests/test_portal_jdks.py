import unittest

from verification.transition.portal import jdks


class PortalJdkTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for version in ('17.0.17', '21.0.9', '25.0.1'):
            for phase, boot in jdks.portal.PHASES.items():
                self.rows.append({'phase': phase, 'runtime': {'java.version': version}, 'pid': len(self.rows) + 1,
                                  'me': {'username': 'editor', 'role': 'EDITOR', 'boot': boot},
                                  'sha256': {'bytecode': 'app', 'config': 'settings', 'dependencies': phase}})
        jdks.check(self.rows)

    def test_missing_last_runtime_or_repeating_a_jdk_is_not_coverage(self):
        with self.assertRaises(ValueError):
            jdks.check(self.rows[:-1])
        self.rows[-1]['runtime']['java.version'] = '21.0.9'
        with self.assertRaisesRegex(ValueError, 'JDK 25 / migrated'):
            jdks.check(self.rows)

    def test_correct_jdk_but_wrong_portal_or_account(self):
        row = self.rows[2]
        for field, value in [('boot', self.rows[3]['me']['boot']), ('username', 'approver'), ('role', 'APPROVER')]:
            with self.subTest(field=field):
                original = row['me'][field]
                row['me'][field] = value
                with self.assertRaisesRegex(ValueError, 'JDK 21 / baseline: /api/me'):
                    jdks.check(self.rows)
                row['me'][field] = original

    def test_jdk_switch_must_preserve_each_phases_own_inputs(self):
        hashes = self.rows[-1]['sha256']
        for key in hashes:
            with self.subTest(key=key):
                original = hashes[key]
                hashes[key] = 'changed'
                with self.assertRaisesRegex(ValueError, 'JDK 25 / migrated: JDK 교체'):
                    jdks.check(self.rows)
                hashes[key] = original

    def test_different_boot_labels_cannot_reuse_the_same_classpath(self):
        for row in self.rows:
            row['sha256']['dependencies'] = 'baseline'
        with self.assertRaisesRegex(ValueError, '의존성 미전환'):
            jdks.check(self.rows)

    def test_reused_process_is_not_a_new_jvm(self):
        self.rows[4]['pid'] = self.rows[0]['pid']
        with self.assertRaisesRegex(ValueError, '프로세스'):
            jdks.check(self.rows)
