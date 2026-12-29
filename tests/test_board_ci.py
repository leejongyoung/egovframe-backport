import hashlib
import json
import shutil
import socket
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from tools import board_ci, board_database, web43, web_compatibility, web_sample


class BoardCiTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.screens = self.root / 'screens'

    def test_busy_port_rejected_without_contacting_listener(self):
        with socket.create_server(('127.0.0.1', 0)) as listener:
            with self.assertRaisesRegex(OSError, '사용 불가'):
                board_ci.check_port(listener.getsockname())
            listener.setblocking(False)
            with self.assertRaises(BlockingIOError):
                listener.accept()

    def test_changed_datasource_rejected_even_with_hsql_driver_and_scripts(self):
        prefix = f'egovframe-web-sample-{web_sample.DEV.commit}/'
        with ZipFile(BytesIO(), 'w') as source, ZipFile(BytesIO(), 'w') as war:
            for entry, original in board_ci.SOURCE_FILES.items():
                data = original.encode()
                source.writestr(prefix + original, data)
                war.writestr(entry, b'<beans/>' if entry.endswith('context-datasource.xml') else data)
            war.writestr(web_compatibility.CONTROLLER, b'controller')
            war.writestr('WEB-INF/lib/hsqldb-2.7.4.jar', b'driver')
            with self.assertRaisesRegex(ValueError, 'context-datasource.xml'):
                board_ci.check_sample(war, source)

    def check_legacy(self, *, changes=None, derived=True):
        prefix = f'egovframe-web-sample-{web_sample.SAMPLES[0].commit}/'
        pom = (b'<org.egovframe.rte.version>4.3.0</org.egovframe.rte.version>'
               b'<spring.maven.artifact.version>5.3.37</spring.maven.artifact.version>')
        files = {'index.jsp': b'forward', 'WEB-INF/web.xml': b'context-*.xml',
                 'WEB-INF/classes/egovframework/spring/context-datasource.xml': b'embedded HSQL',
                 'WEB-INF/classes/db/sampledb.sql': b'CREATE MEMORY TABLE SAMPLE'}
        with ZipFile(BytesIO(), 'w') as source, ZipFile(BytesIO(), 'w') as war:
            source.writestr(prefix + 'pom.xml', pom)
            for name, data in files.items():
                path = (name.replace('WEB-INF/classes/', 'src/main/resources/') if name.startswith('WEB-INF/classes/')
                        else 'src/main/webapp/' + name)
                source.writestr(prefix + path, data)
            files.update({web43.POM: web43.derive(pom) if derived else pom,
                          web_compatibility.CONTROLLER: b'controller',
                          'WEB-INF/lib/hsqldb-2.7.3-jdk8.jar': b'driver',
                          'WEB-INF/lib/javaee-api-8.0.1.jar': b'javaee',
                          'WEB-INF/lib/servlet-api-2.5.jar': b'servlet'})
            files.update(changes or {})
            for name, data in files.items():
                if data is not None:
                    war.writestr(name, data)
            board_ci.check_sample(war, source, 'line43')

    def test_legacy_rejects_unmodified_430_pom(self):
        with self.assertRaisesRegex(ValueError, '4.3.2'):
            self.check_legacy(derived=False)

    def test_legacy_checks_datasource_sql_and_additional_spring_configs(self):
        for name in ('egovframework/spring/context-datasource.xml', 'db/sampledb.sql',
                     'egovframework/spring/context-other.xml'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                self.check_legacy(changes={'WEB-INF/classes/' + name: b'changed'})

    def test_legacy_missing_api_requires_separate_variant_check(self):
        with self.assertRaisesRegex(ValueError, 'servlet-api-2.5.jar'):
            self.check_legacy(changes={'WEB-INF/lib/servlet-api-2.5.jar': None})

    def test_server_db_refuses_legacy_war_remote_hosts_and_mismatched_drivers(self):
        war = self.root / 'legacy.war'
        with self.assertRaisesRegex(ValueError, 'line51'):
            board_ci.run(self.root, war, self.screens, 'line43', database='postgresql')
        jar = self.root / 'driver.jar'
        jar.write_bytes(b'unverified')
        env = {'WEB_DB_USER': 'temporary', 'WEB_DB_PASSWORD': 'ephemeral', 'WEB_DB_JAR': str(jar),
               'WEB_DB_DRIVER': 'org.postgresql.Driver'}
        for address in ('localhost:4000/test', '127.0.0.1:65536/test', '127.0.0.1:4500/test?host=other'):
            with self.subTest(address=address), self.assertRaisesRegex(ValueError, '루프백'):
                board_database.configure(war, 'postgresql', dict(env, WEB_DB_URL='jdbc:postgresql://' + address))
        env['WEB_DB_URL'] = 'jdbc:postgresql://127.0.0.1:4500/test'
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            board_database.configure(war, 'postgresql', env)

    def test_baseline_option_cannot_select_legacy_for_default_line(self):
        with self.assertRaisesRegex(ValueError, 'line43'):
            board_ci.run(self.root, self.root / 'variant.war', self.screens, baseline_war=self.root / 'original.war')

    def test_failed_preparation_invalidates_old_result_and_all_images(self):
        self.screens.mkdir()
        for name in ('result.json', *board_ci.SCREENS):
            (self.screens / name).touch()
        with self.assertRaises((ValueError, FileNotFoundError)):
            board_ci.run(self.root / 'missing-tomcat', self.root / 'missing.war', self.screens)
        self.assertEqual(list(self.screens.iterdir()), [])

    def test_reset_never_erases_another_directory_or_documented_screens(self):
        other = self.root / 'other'
        other.mkdir()
        image = other / 'list.png'
        image.write_bytes(b'keep')
        self.screens.symlink_to(other, target_is_directory=True)
        with self.assertRaises(ValueError):
            board_ci.reset_output(self.screens)
        (other / 'README.md').touch()
        with self.assertRaises(ValueError):
            board_ci.reset_output(other)
        self.assertEqual(image.read_bytes(), b'keep')

    def copy_images(self):
        self.screens.mkdir()
        for name in board_ci.SCREENS:
            shutil.copyfile(board_ci.BOARD.parent / 'screens' / name, self.screens / name)

    def test_incomplete_and_repeated_captures_cannot_create_receipt(self):
        self.copy_images()
        deleted = self.screens / 'deleted.png'
        deleted.unlink()
        for replacement in (None, b'\x89PNG\r\n\x1a\n' + bytes(100), (self.screens / 'list.png').read_bytes()):
            if replacement is not None:
                deleted.write_bytes(replacement)
            with self.assertRaises(ValueError):
                board_ci.write_result(self.screens, '0' * 64)
            self.assertFalse((self.screens / 'result.json').exists())

    def test_legacy_receipt_identifies_sample_commit_and_deployed_variant(self):
        self.copy_images()
        digest = hashlib.sha256(b'without servlet APIs').hexdigest()
        board_ci.write_result(self.screens, digest, 'line43', variant=True)
        receipt = json.loads((self.screens / 'result.json').read_text(encoding='utf-8'))
        self.assertIs(receipt['servlet_api_removed'], True)
        self.assertEqual(receipt['sample'], web_sample.SAMPLES[0].commit)
        self.assertEqual(receipt['war_sha256'], digest)

    def test_receipt_uses_actual_image_hashes_and_no_machine_paths(self):
        self.copy_images()
        digest = hashlib.sha256(b'war').hexdigest()
        expected = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.screens.iterdir()}
        board_ci.write_result(self.screens, digest)
        receipt = json.loads((self.screens / 'result.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt, {'schema': 1, 'sample': web_sample.DEV.commit,
                                   'war_sha256': digest, 'screens': expected})
