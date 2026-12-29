"""MySQL 8·MariaDB의 단일 DB 백업과 복원. 벤더별로 해당 이미지의 기본 도구만 쓴다."""

from contextlib import contextmanager
import re
from subprocess import CalledProcessError

from .engine import execute

_CHARSET = 'CHARACTER SET utf8mb4 COLLATE utf8mb4_bin'


def _database(database):
    if database not in ('portal', 'restored'):
        raise ValueError('포털 시험 DB만 사용할 수 있습니다.')
    return database


def _check_mysql_reader(rows):
    session, *grants = rows.split('\n')
    if session != 'portal_reader@%\tportal\tNONE\t1':
        raise ValueError('MySQL 조회 계정·대상 DB·활성 역할 또는 신청 조회 결과가 다릅니다.')
    if sorted(grants) != ['GRANT SELECT ON `portal`.* TO `portal_reader`@`%`',
                          'GRANT USAGE ON *.* TO `portal_reader`@`%`']:
        raise ValueError('MySQL 조회 계정은 portal의 SELECT만 가져야 합니다.')


class MySQLFamily:
    PORT = 3306

    def __init__(self, image, client, dump, ssl, options):
        self.IMAGE = image
        self.client = client
        self.dump = dump
        self.flags = ['--protocol=TCP', '--host=127.0.0.1', ssl, '--default-character-set=utf8mb4']
        self.options = options

    def environment(self, password):
        return {self.client.upper() + '_' + key: value for key, value in {
            'ROOT_HOST': 'localhost', 'ROOT_PASSWORD': password, 'DATABASE': 'portal',
            'USER': 'portal', 'PASSWORD': password}.items()}

    def jdbc(self, port, database):
        return f'jdbc:{self.client}://127.0.0.1:{port}/{_database(database)}?{self.options}'

    def _sql(self, container, password, sql, *options):
        args = [self.client, '--batch', '--skip-column-names', '--raw', *options]
        result = execute(container, args, {'MYSQL_PWD': password}, sql.encode('utf-8'))
        return result.decode('utf-8').removesuffix('\n')

    def query(self, container, password, database, sql, *, reader=False):
        user = 'portal_reader' if reader else 'portal'
        return self._sql(container, password, sql, *self.flags, f'--user={user}', _database(database))

    def _admin(self, container, password, sql):
        return self._sql(container, password, sql, '--protocol=SOCKET', '--user=root')

    def reader(self, container, password, reader_password):
        if self.client == 'mariadb':
            from . import maria_reader
            return maria_reader.reader(self, container, password, reader_password)
        return self._mysql_reader(container, password, reader_password)

    @contextmanager
    def _mysql_reader(self, container, password, reader_password):
        # 전환 실행기가 새로 발급한 token_hex(24)만 SQL 리터럴로 사용한다.
        if not re.fullmatch('[0-9a-f]{48}', reader_password) or reader_password == password:
            raise ValueError('MySQL 조회 전용 임시 암호가 필요합니다.')
        account = "'portal_reader'@'%'"
        self._admin(container, password, f"CREATE USER {account} IDENTIFIED BY '{reader_password}' REQUIRE SSL;")
        try:
            self._admin(container, password, f'GRANT SELECT ON portal.* TO {account};')
            rows = self.query(container, reader_password, 'portal',
                              'SELECT CURRENT_USER(), DATABASE(), CURRENT_ROLE(), EXISTS(SELECT id FROM work_request);'
                              ' SHOW GRANTS;', reader=True)
            _check_mysql_reader(rows)
            yield
        finally:
            # DROP USER만으로 기존 세션은 종료되지 않는다. WAR 종료 뒤 둘 다 없어야 한다.
            remaining = self._admin(container, password, f"""
                DROP USER {account};
                SELECT COUNT(*) FROM mysql.user WHERE user = 'portal_reader';
                SELECT COUNT(*) FROM information_schema.processlist WHERE user = 'portal_reader';
            """)
            if remaining != '0\n0':
                raise ValueError('MySQL 조회 계정 또는 연결이 남았습니다.')

    def ready(self, container, password):
        try:
            return self.query(container, password, 'portal', f'ALTER DATABASE portal {_CHARSET}; SELECT 1;') == '1'
        except CalledProcessError:
            return False

    def version(self, container, password):
        return self.query(container, password, 'portal', 'SELECT VERSION();')

    def snapshot(self, container, password, database):
        # USE/CREATE DATABASE 없이 AUTO_INCREMENT와 첨부 바이트를 보존한다.
        args = [*self.dump, *self.flags, '--user=portal', '--single-transaction', '--hex-blob', '--create-options',
                '--skip-add-drop-table', '--skip-add-locks', _database(database)]
        return execute(container, args, {'MYSQL_PWD': password})

    def restore(self, container, password, database, data):
        if database != 'restored':
            raise ValueError('복원은 새 restored DB에만 허용합니다.')
        setup = (f'CREATE DATABASE restored {_CHARSET};\n'
                 "GRANT ALL PRIVILEGES ON restored.* TO 'portal'@'%';\n")
        self._admin(container, password, setup)
        execute(container, [self.client, *self.flags, '--user=portal', database], {'MYSQL_PWD': password}, data)


# MySQL의 caching_sha2_password는 TLS로 사용한다. MariaDB의 TLS 제외는 격리된 루프백 시험에 한정한다.
mysql = MySQLFamily('mysql:8.0.46', 'mysql', ['mysqldump', '--no-tablespaces', '--set-gtid-purged=OFF'],
                    '--ssl-mode=REQUIRED', 'sslMode=REQUIRED&characterEncoding=UTF-8&connectionCollation=utf8mb4_bin')
mariadb = MySQLFamily('mariadb:11.4', 'mariadb', ['mariadb-dump'], '--skip-ssl', 'sslMode=disable')
