"""MariaDB 11.4 전환 중에만 원본 포털의 SELECT를 허용한다."""

from contextlib import contextmanager
import re
from subprocess import CalledProcessError

from . import engine

_ACCOUNT = "'portal_reader'@'%'"
_PROBE = """
SELECT CURRENT_USER(), CURRENT_ROLE(), EXISTS(SELECT 1 FROM portal_schema);
SHOW GRANTS;
"""


def _verify(result):
    # SHOW GRANTS에 포함된 인증 해시는 오류나 영수증에 남기지 않는다.
    rows = result.splitlines()
    if (len(rows) != 3 or rows[0] != 'portal_reader@%\tNULL\t1'
            or not re.fullmatch(r"GRANT USAGE ON \*\.\* TO `portal_reader`@`%` IDENTIFIED BY PASSWORD '\*[A-F0-9]{40}'", rows[1])
            or rows[2] != 'GRANT SELECT ON `portal`.* TO `portal_reader`@`%`'):
        raise ValueError('MariaDB 포털 읽기 계정 또는 권한 불일치')


@contextmanager
def reader(adapter, container, password, reader_password):
    if not re.fullmatch('[0-9a-f]{48}', reader_password) or reader_password == password:
        raise ValueError('MariaDB 읽기 전용 시험 암호가 필요합니다.')

    def admin(sql):
        args = [adapter.client, '--protocol=SOCKET', '--user=root', '--batch', '--skip-column-names']
        return engine.execute(container, args, {'MYSQL_PWD': password}, sql.encode('utf-8'))

    def login():
        return adapter.query(container, reader_password, 'portal', _PROBE, reader=True)

    # 개인 SHOW GRANTS에는 모든 계정에 적용되는 PUBLIC 권한이 표시되지 않는다.
    if admin('SHOW GRANTS FOR PUBLIC;'):
        raise ValueError('MariaDB PUBLIC 추가 권한이 있습니다.')
    admin(f"CREATE USER {_ACCOUNT} IDENTIFIED BY '{reader_password}';")
    try:
        admin(f'GRANT SELECT ON portal.* TO {_ACCOUNT};')
        _verify(login())
        yield
    finally:
        # DROP USER만으로 기존 세션은 종료되지 않으므로 WAR 종료 후 함께 대조한다.
        remaining = admin(f"""
            DROP USER {_ACCOUNT};
            SELECT COUNT(*) FROM mysql.global_priv WHERE User = 'portal_reader';
            SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE USER = 'portal_reader';
        """)
        if remaining != b'0\n0\n':
            raise ValueError('MariaDB 읽기 계정 또는 연결이 남았습니다.')
        try:
            login()
        except CalledProcessError as exc:
            if b'ERROR 1045 (28000)' not in (exc.stderr or b''):
                raise
        else:
            raise ValueError('MariaDB 읽기 계정 삭제 후 접속 성공')
