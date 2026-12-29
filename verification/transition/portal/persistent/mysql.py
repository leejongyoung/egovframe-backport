"""MySQL 8·MariaDB의 단일 DB 백업과 복원. 벤더별로 해당 이미지의 기본 도구만 쓴다."""

from subprocess import CalledProcessError

from .engine import execute

_CHARSET = 'CHARACTER SET utf8mb4 COLLATE utf8mb4_bin'


def _database(database):
    if database not in ('portal', 'restored'):
        raise ValueError('포털 시험 DB만 사용할 수 있습니다.')
    return database


class MySQLFamily:
    PORT = 3306

    def __init__(self, image, client, dump, ssl, options):
        self.IMAGE = image
        self.client = client
        self.dump = dump
        self.flags = ['--protocol=TCP', '--host=127.0.0.1', ssl, '--user=portal', '--default-character-set=utf8mb4']
        self.options = options

    def environment(self, password):
        return {self.client.upper() + '_' + key: value for key, value in {
            'ROOT_HOST': 'localhost', 'ROOT_PASSWORD': password, 'DATABASE': 'portal',
            'USER': 'portal', 'PASSWORD': password}.items()}

    def jdbc(self, port, database):
        return f'jdbc:{self.client}://127.0.0.1:{port}/{_database(database)}?{self.options}'

    def query(self, container, password, database, sql):
        args = [self.client, *self.flags, '--batch', '--skip-column-names', '--raw', _database(database)]
        result = execute(container, args, {'MYSQL_PWD': password}, sql.encode('utf-8'))
        return result.decode('utf-8').removesuffix('\n')

    def ready(self, container, password):
        try:
            return self.query(container, password, 'portal', f'ALTER DATABASE portal {_CHARSET}; SELECT 1;') == '1'
        except CalledProcessError:
            return False

    def version(self, container, password):
        return self.query(container, password, 'portal', 'SELECT VERSION();')

    def snapshot(self, container, password, database):
        # USE/CREATE DATABASE 없이 AUTO_INCREMENT와 첨부 바이트를 보존한다.
        args = [*self.dump, *self.flags, '--single-transaction', '--hex-blob', '--create-options',
                '--skip-add-drop-table', '--skip-add-locks', _database(database)]
        return execute(container, args, {'MYSQL_PWD': password})

    def restore(self, container, password, database, data):
        if database != 'restored':
            raise ValueError('복원은 새 restored DB에만 허용합니다.')
        env = {'MYSQL_PWD': password}
        setup = (f'CREATE DATABASE restored {_CHARSET};\n'
                 "GRANT ALL PRIVILEGES ON restored.* TO 'portal'@'%';\n")
        execute(container, [self.client, '--protocol=SOCKET', '--user=root'], env, setup.encode('utf-8'))
        execute(container, [self.client, *self.flags, database], env, data)


# MySQL의 caching_sha2_password는 TLS로 사용한다. MariaDB의 TLS 제외는 격리된 루프백 시험에 한정한다.
mysql = MySQLFamily('mysql:8.0.46', 'mysql', ['mysqldump', '--no-tablespaces', '--set-gtid-purged=OFF'],
                    '--ssl-mode=REQUIRED', 'sslMode=REQUIRED&characterEncoding=UTF-8&connectionCollation=utf8mb4_bin')
mariadb = MySQLFamily('mariadb:11.4', 'mariadb', ['mariadb-dump'], '--skip-ssl', 'sslMode=disable')
