import hashlib
import json
import shutil
import socket
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from tools import board_ci, web_compatibility, web_sample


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

    def test_receipt_uses_actual_image_hashes_and_no_machine_paths(self):
        self.copy_images()
        digest = hashlib.sha256(b'war').hexdigest()
        expected = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.screens.iterdir()}
        board_ci.write_result(self.screens, digest)
        receipt = json.loads((self.screens / 'result.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt, {'schema': 1, 'sample': web_sample.DEV.commit,
                                   'war_sha256': digest, 'screens': expected})
