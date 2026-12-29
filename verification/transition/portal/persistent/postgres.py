"""PostgreSQL 17 시험 DB. 관리자는 계정과 DB만 만들고 포털 소유자가 백업·복원한다."""

import subprocess

from .engine import execute

IMAGE = 'postgres:17.6-alpine'
PORT = 5432
ADMIN = 'postgres'


def environment(password: str) -> dict[str, str]:
    # Alpine의 시스템 로캘 대신 PostgreSQL 17 내장 C.UTF-8 정렬을 사용한다.
    return {'POSTGRES_USER': ADMIN, 'POSTGRES_PASSWORD': password, 'POSTGRES_DB': 'portal',
            'POSTGRES_HOST_AUTH_METHOD': 'scram-sha-256',
            'POSTGRES_INITDB_ARGS': '--encoding=UTF8 --locale=C --locale-provider=builtin '
                                    '--builtin-locale=C.UTF-8 --auth-host=scram-sha-256'}


def jdbc(port: int, database: str) -> str:
    if database not in ('portal', 'restored'):
        raise ValueError('포털 시험 DB가 아닙니다.')
    return f'jdbc:postgresql://127.0.0.1:{port}/{database}'


def _connection(password, database, user='portal'):
    # 초기화 중인 소켓 전용 임시 서버와 trust 인증을 모두 배제한다.
    return {'PGHOST': '127.0.0.1', 'PGUSER': user, 'PGPASSWORD': password, 'PGDATABASE': database,
            'PGCLIENTENCODING': 'UTF8', 'PGREQUIREAUTH': 'scram-sha-256'}


_PSQL = ['psql', '-XqAtw', '-F', '\t', '-v', 'ON_ERROR_STOP=1']


def query(container: str, password: str, database: str, sql: str) -> str:
    if database not in ('portal', 'restored'):
        raise ValueError('포털 시험 DB가 아닙니다.')
    return execute(container, _PSQL, _connection(password, database), sql.encode()).decode().rstrip('\n')


def _check_owner(container, password, database):
    result = query(container, password, database, """
        SELECT 1 FROM pg_database d JOIN pg_roles r ON d.datdba = r.oid
        WHERE d.datname = current_database() AND r.rolname = current_user AND NOT r.rolsuper
          AND pg_encoding_to_char(d.encoding) = 'UTF8' AND d.datlocprovider = 'b' AND d.datlocale = 'C.UTF-8';
    """)
    if result != '1':
        raise ValueError('포털 DB 소유자 또는 UTF-8 정렬 설정이 다릅니다.')


def ready(container: str, password: str) -> bool:
    admin = _connection(password, 'portal', ADMIN)
    try:
        execute(container, _PSQL, admin, b'SELECT 1;')
    except subprocess.CalledProcessError:
        return False
    # 공식 이미지의 POSTGRES_USER는 슈퍼유저이므로 앱 계정을 따로 만든다.
    execute(container, _PSQL, admin, rb"""
        SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'portal') AS missing \gset
        \if :missing
            \getenv password PGPASSWORD
            CREATE ROLE portal LOGIN PASSWORD :'password';
            ALTER DATABASE portal OWNER TO portal;
        \endif
    """)
    _check_owner(container, password, 'portal')
    return True


def version(container: str, password: str) -> str:
    return query(container, password, 'portal', 'SHOW server_version;')


def snapshot(container: str, password: str, database: str) -> bytes:
    if database != 'portal':
        raise ValueError('원본 포털 DB만 백업할 수 있습니다.')
    # 전체 덤프의 COPY와 setval을 유지해 실패한 신청이 소비한 ID도 재사용하지 않는다.
    return execute(container, ['pg_dump', '-w', '--no-owner', '--no-privileges'],
                   _connection(password, database))


def restore(container: str, password: str, database: str, data: bytes) -> None:
    if database != 'restored':
        raise ValueError('별도 복원 DB가 필요합니다.')
    execute(container, _PSQL, _connection(password, 'portal', ADMIN),
            b'CREATE DATABASE restored OWNER portal TEMPLATE template0;')
    execute(container, [*_PSQL, '-1', '-f', '-'], _connection(password, database), data)
    _check_owner(container, password, database)
