import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verification.transition.portal import rollback


class PortalRollbackTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = Path(folder.name).resolve()
        classes = self.target / 'classes'
        classes.mkdir()
        self.app = classes / 'PortalApplication.class'
        self.app.write_bytes(b'portal')
        self.config = classes / 'application.properties'
        self.config.write_bytes(b'Globals.Auth=security')
        self.repo = self.target / 'repository'
        self.repo.mkdir()
        self.boot = self.repo / 'spring-boot.jar'
        self.starter = self.repo / 'trial-access-1.jar'
        self.starter.write_bytes(b'access')
        self.path = self.target / 'classpath.txt'
        self.path.write_text(os.pathsep.join(map(str, (self.boot, self.starter))), encoding='utf-8')
        self.rows = []
        for pid, (stage, phase) in enumerate(rollback.STAGES, 1):
            version = rollback.portal.PHASES[phase]
            self.boot.write_bytes(version.encode())
            self.rows.append({'stage': stage, 'phase': phase, 'pid': pid,
                              'me': {'username': 'editor', 'role': 'EDITOR', 'boot': version},
                              'sha256': rollback.inputs(self.target, self.repo)[1]})
        rollback.check(self.rows)

    def test_wrong_server_or_account_is_not_a_restore(self):
        for index, changes in [(1, {'boot': '3.5.16'}), (2, {'boot': '4.1.4'}),
                               (2, {'role': 'APPROVER'}), (0, {'username': 'approver'})]:
            rows = self.rows.copy()
            rows[index] = {**rows[index], 'me': {**rows[index]['me'], **changes}}
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, '/api/me'):
                rollback.check(rows)

    def test_copying_original_process_receipt_is_not_a_relaunch(self):
        self.rows[2]['pid'] = self.rows[0]['pid']
        with self.assertRaisesRegex(ValueError, 'JVM'):
            rollback.check(self.rows)

    def test_matching_boot_does_not_excuse_drift_in_restored_runtime(self):
        reversed_path = os.pathsep.join(map(str, (self.starter, self.boot))).encode()
        for file, different in [(self.app, b'other bytecode'), (self.config, b'Globals.Auth=session'),
                                (self.starter, b'other jar'), (self.path, reversed_path)]:
            with self.subTest(file=file.name):
                original = file.read_bytes()
                file.write_bytes(different)
                self.rows[2]['sha256'] = rollback.inputs(self.target, self.repo)[1]
                file.write_bytes(original)
                with self.assertRaisesRegex(ValueError, '최초 기준판'):
                    rollback.check(self.rows)

    def test_version_label_only_is_not_a_switch(self):
        self.rows[1]['sha256'] = self.rows[0]['sha256']
        with self.assertRaisesRegex(ValueError, '미전환'):
            rollback.check(self.rows)
