from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verification.transition.portal.persistent import war


class WarRuntimeTests(unittest.TestCase):
    runtime = b'PORTAL_RUNTIME=jdk:25 boot:4.1.4 tomcat:11.0.30 source:external paused:true\n'
    ready = b'PORTAL_READY=49152\n'

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log = Path(directory.name) / 'server.log'

    def test_read_only_and_writable_launches_are_not_interchangeable(self):
        self.log.write_bytes(b'JVM warning\n' + self.runtime + self.ready + b'shutdown\n')
        self.assertEqual(war.check_log(self.log, 25, 'migrated', True), 49152)
        for args in ((25, 'migrated', False), (21, 'migrated', True), (25, 'baseline', True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                war.check_log(self.log, *args)
        self.log.write_bytes(b'PORTAL_RUNTIME=jdk:21 boot:3.5.16 tomcat:10.1.55 source:external paused:false\r\n'
                             b'PORTAL_READY=45678\r\n')
        self.assertEqual(war.check_log(self.log, 21, 'baseline', False), 45678)

    def test_rejects_wrong_source_or_partial_version_matches(self):
        for value, replacement in ((b'external', b'embedded'), (b'11.0.30', b'11.0.301'),
                                   (b'4.1.4', b'4.1.40'), (b'jdk:25', b'jdk:250')):
            self.log.write_bytes(self.runtime.replace(value, replacement) + self.ready)
            with self.subTest(value=value), self.assertRaises(ValueError):
                war.check_log(self.log, 25, 'migrated', True)

    def test_partial_replayed_or_out_of_order_log_is_not_one_launch(self):
        runtime, ready = self.runtime, self.ready
        for data in (ready, runtime, ready + runtime, runtime + runtime + ready, runtime + ready + ready,
                     runtime + ready + runtime, runtime + ready[:-1], runtime + b'PORTAL_READY=65536\n',
                     runtime + b'PORTAL_READY=0\n'):
            self.log.write_bytes(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                war.check_log(self.log, 25, 'migrated', True)
