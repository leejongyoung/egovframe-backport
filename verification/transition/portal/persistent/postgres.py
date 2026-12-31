"""PostgreSQL 17 시험 DB. 관리자는 DB와 접근 권한을 관리하고 포털 소유자가 백업·복원한다."""

from contextlib import contextmanager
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


_TABLES = ('users', 'authorities', 'roles_hierarchy', 'secured_resources', 'secured_resources_role',
           'portal_schema', 'work_request', 'work_attachment', 'work_audit', 'work_summary')


def _check_reader(container, reader_password):
    # 읽기 전용 기본값을 바꾸더라도 PUBLIC·열 단위 권한으로 쓸 수 없어야 한다.
    result = execute(container, _PSQL, _connection(reader_password, 'portal', 'portal_reader'), f"""
        SELECT version FROM public.portal_schema;
        SELECT 1 FROM pg_roles r WHERE r.rolname = current_user AND current_user = 'portal_reader'
          AND current_database() = 'portal' AND current_setting('transaction_read_only') = 'on'
          AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
          AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
          AND NOT has_database_privilege('portal', 'CREATE,TEMP')
          AND NOT EXISTS (SELECT FROM pg_database WHERE datallowconn AND datname <> 'portal'
                          AND has_database_privilege(oid, 'CONNECT'))
          AND has_schema_privilege('public', 'USAGE')
          AND NOT EXISTS (SELECT FROM pg_namespace WHERE has_schema_privilege(oid, 'CREATE'))
          AND NOT EXISTS (
              SELECT FROM pg_class WHERE relnamespace = 'public'::regnamespace
                AND relkind IN ('r', 'p', 'v', 'm', 'f')
                AND (has_table_privilege(oid, 'SELECT') <> (relname IN {_TABLES})
                     OR has_table_privilege(oid, 'DELETE,TRUNCATE,TRIGGER,MAINTAIN,SELECT WITH GRANT OPTION')
                     OR has_any_column_privilege(oid, 'INSERT,UPDATE,REFERENCES')))
          -- WHERE 조건의 평가 순서에 의존하지 않고 시퀀스 OID만 검사한다.
          AND NOT EXISTS (SELECT FROM pg_class WHERE CASE WHEN relkind = 'S'
                          THEN has_sequence_privilege(oid, 'USAGE,UPDATE,SELECT') END);
    """.encode())
    if result.splitlines() != [b'3', b'1']:
        raise ValueError('포털 조회 계정의 스키마 버전 또는 유효 권한이 다릅니다.')


@contextmanager
def reader(container: str, password: str, reader_password: str):
    admin = _connection(password, 'portal', ADMIN)
    tables = ', '.join('public.' + name for name in _TABLES)
    # 전용 컨테이너의 기본 PUBLIC 접속·임시 테이블 권한은 다시 열지 않는다.
    execute(container, _PSQL, {**admin, 'READER_PASSWORD': reader_password}, rf"""
        BEGIN;
        \getenv secret READER_PASSWORD
        CREATE ROLE portal_reader LOGIN PASSWORD :'secret';
        ALTER ROLE portal_reader SET default_transaction_read_only = on;
        DO $do$
        DECLARE db record;
        BEGIN
            FOR db IN SELECT datname FROM pg_database WHERE datname <> 'portal' LOOP
                EXECUTE format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC', db.datname);
            END LOOP;
        END
        $do$;
        REVOKE CONNECT, TEMP ON DATABASE portal FROM PUBLIC;
        GRANT CONNECT ON DATABASE portal TO portal_reader;
        GRANT USAGE ON SCHEMA public TO portal_reader;
        GRANT SELECT ON {tables} TO portal_reader;
        COMMIT;
    """.encode())
    try:
        _check_reader(container, reader_password)
        yield
    finally:
        result = execute(container, _PSQL, admin, b"""
            ALTER ROLE portal_reader NOLOGIN;
            SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity WHERE usename = 'portal_reader';
            DROP OWNED BY portal_reader;
            DROP ROLE portal_reader;
            SELECT count(*) FROM pg_roles WHERE rolname = 'portal_reader';
        """)
        if result.splitlines()[-1:] != [b'0'] or b'f' in result:
            raise ValueError('포털 조회 계정 또는 세션 회수 실패')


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
