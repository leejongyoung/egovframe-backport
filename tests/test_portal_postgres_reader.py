import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from verification.transition.portal.persistent import postgres


@unittest.skipUnless(all(shutil.which(tool) for tool in ('initdb', 'pg_ctl', 'psql'))
                     and getattr(os, 'geteuid', lambda: 0)() != 0, '로컬 PostgreSQL 17 일반 계정 필요')
class PostgresReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if b'PostgreSQL) 17.' not in subprocess.check_output(['initdb', '--version']):
            raise unittest.SkipTest('PostgreSQL 17 필요')
        # 중첩된 CI 사본의 절대 경로는 macOS의 Unix 소켓 경로 한도를 넘을 수 있다.
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db = tmp.name
        cls.password = secrets.token_hex(24)
        cls.secret = secrets.token_hex(24)
        options = postgres.environment(cls.password)['POSTGRES_INITDB_ARGS'].split()
        subprocess.run(['initdb', '-D', cls.db, '-U', 'postgres', '--pwfile=/dev/stdin', '--auth-local=scram-sha-256',
                        *options], input=(cls.password + '\n').encode(), capture_output=True, check=True)
        # TCP를 열지 않고 이번 시험의 전용 소켓에서만 실제 SCRAM 인증을 거친다.
        ctl = ['pg_ctl', '-D', cls.db, '-w']
        subprocess.run([*ctl, '-l', str(Path(cls.db) / 'server.log'), '-o', "-h '' -k .", 'start'],
                       check=True, capture_output=True)
        cls.addClassCleanup(subprocess.run, [*ctl, '-m', 'fast', 'stop'], check=True, capture_output=True)

        def local(directory, argv, env, data=None):
            return subprocess.run(argv, input=data, check=True, capture_output=True,
                                  env={'PATH': os.environ['PATH'], **env, 'PGHOST': directory}).stdout

        cls.enterClassContext(patch.object(postgres, 'execute', local))
        local(cls.db, postgres._PSQL, postgres._connection(cls.password, 'postgres', 'postgres'),
              b'CREATE DATABASE portal;')
        if not postgres.ready(cls.db, cls.password):
            raise RuntimeError('PostgreSQL 준비 실패')
        resources = Path(postgres.__file__).parents[1] / 'src/main/resources'
        for name in ('security', 'work', 'upgrade'):
            sql = (resources / f'portal-{name}.sql').read_text(encoding='utf-8')
            postgres.query(cls.db, cls.password, 'portal', sql.replace('content blob', 'content bytea'))
        postgres.query(cls.db, cls.password, 'portal', 'UPDATE portal_schema SET version = 2; CREATE TABLE extra(id int);')

    def owner(self, sql):
        return postgres.query(self.db, self.password, 'portal', sql)

    def test_reader_login_and_revocation_on_exception(self):
        with self.assertRaisesRegex(RuntimeError, '중단'):
            with postgres.reader(self.db, self.password, self.secret):
                result = postgres.execute(self.db, postgres._PSQL,
                                          postgres._connection(self.secret, 'portal', 'portal_reader'), b'''
                    SELECT count(*) > 0 FROM work_request;
                    SELECT has_table_privilege('extra', 'SELECT'), has_schema_privilege('public', 'CREATE'),
                           has_database_privilege('portal', 'TEMP'), has_database_privilege('postgres', 'CONNECT'),
                           has_table_privilege('work_request', 'INSERT,UPDATE,DELETE,TRUNCATE'),
                           has_sequence_privilege('work_request_id_seq', 'USAGE,UPDATE');
                ''')
                self.assertEqual(result, b't\nf\tf\tf\tf\tf\tf\n')
                raise RuntimeError('중단')
        self.assertEqual(self.owner("SELECT count(*) FROM pg_roles WHERE rolname = 'portal_reader';"), '0')

    def test_public_column_update_or_schema_creation_prevents_switch(self):
        for permission in ('UPDATE(title) ON work_request', 'CREATE ON SCHEMA public'):
            with self.subTest(permission=permission):
                self.owner(f'GRANT {permission} TO PUBLIC;')
                try:
                    with self.assertRaisesRegex(ValueError, '유효 권한'):
                        with postgres.reader(self.db, self.password, self.secret):
                            self.fail('쓰기 권한이 남아 있습니다.')
                    self.assertEqual(self.owner("SELECT count(*) FROM pg_roles WHERE rolname = 'portal_reader';"), '0')
                finally:
                    self.owner(f'REVOKE {permission} FROM PUBLIC;')
