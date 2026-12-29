#!/bin/bash
set -euo pipefail
web_sql=
if [[ ${1-} == --web ]]; then
    web_sql="$(dirname "$0")/web.sql"
    shift
fi
if (( $# == 0 || EUID == 0 )); then
    echo '일반 사용자로 실행하세요: bash verification/database/mariadb/run.sh 명령 [인자 ...]' >&2
    exit 2
fi
prefix=$(brew --prefix mariadb@11.4)
for program in mariadb-install-db mariadbd mariadb; do
    if [[ ! -x "$prefix/bin/$program" ]]; then
        echo "mariadb@11.4 실행 파일이 없습니다: $program" >&2
        exit 2
    fi
done

# 표준 입력은 시험 명령에 전달하고, 임시 서버와 명령은 별도 프로세스 그룹으로 관리한다.
exec python3 -I - "$prefix" "$web_sql" "$@" 3<&0 <<'PY'
import os
import pwd
import re
import secrets
import signal
import socket
import subprocess as sp
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from pathlib import Path

prefix = Path(sys.argv[1])
web_sql = sys.argv[2]
admin = pwd.getpwuid(os.geteuid()).pw_name
if not re.fullmatch(r'[A-Za-z0-9_.-]+', admin):
    sys.exit('소켓 인증에 사용할 로컬 계정 이름을 확인하세요.')
interrupted = 0


def interrupt(signum, frame):
    # 자식 생성과 정리 도중에는 예외를 던지지 않는다.
    global interrupted
    interrupted = signum


for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
    signal.signal(sig, interrupt)


def check_running(server=None):
    if interrupted:
        sys.exit(128 + interrupted)
    if server is not None and server.poll() is not None:
        sys.exit('임시 MariaDB 서버가 예기치 않게 종료되었습니다.')


@contextmanager
def child(argv, **options):
    check_running()
    process = sp.Popen(argv, start_new_session=True, **options)
    try:
        yield process
    finally:
        if process.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except sp.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def wait(process, server=None, deadline=None):
    while True:
        check_running(server)
        if deadline is not None and time.monotonic() >= deadline:
            sys.exit('MariaDB 초기화 시간이 초과되었습니다.')
        try:
            return process.wait(timeout=0.2)
        except sp.TimeoutExpired:
            continue


with tempfile.TemporaryDirectory(dir='/tmp', prefix='egov-mariadb-') as work:
    # 소켓 경로 길이를 제한하고, 설정 파일 외에 MYSQL_* 등 환경 변수도 차단한다.
    db_env = dict(HOME=work, TMPDIR=work, PATH='/usr/bin:/bin', LC_ALL='C')
    tools = dict(cwd=work, env=db_env, stdin=sp.DEVNULL, stdout=sp.DEVNULL)
    common = ['--no-defaults', f'--basedir={prefix}', f'--datadir={work}/data',
              f'--tmpdir={work}']
    install = [prefix / 'bin/mariadb-install-db', *common, '--force', '--skip-test-db',
               '--auth-root-authentication-method=socket', f'--auth-root-socket-user={admin}']
    with child(install, **tools) as installer:
        if wait(installer, deadline=time.monotonic() + 60):
            sys.exit('MariaDB 시스템 테이블을 초기화하지 못했습니다.')

    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    sock = Path(work) / 'db.sock'
    daemon = [prefix / 'bin/mariadbd', *common, f'--socket={sock}', f'--pid-file={work}/db.pid',
              '--bind-address=127.0.0.1', f'--port={port}', '--skip-name-resolve',
              '--default-storage-engine=InnoDB', '--local-infile=0']
    client = [prefix / 'bin/mariadb', '--no-defaults', '--protocol=socket', f'--socket={sock}',
              f'--user={admin}', '--batch', '--skip-column-names', '--skip-reconnect']
    with child(daemon, **tools, stderr=sp.DEVNULL) as server:
        # 포트 선점 시 다른 서버에 접속하지 않도록 전용 소켓에서 준비 상태를 확인한다.
        deadline = time.monotonic() + 30
        while True:
            check_running(server)
            if time.monotonic() >= deadline:
                sys.exit('MariaDB 소켓 인증 또는 서버 준비 시간이 초과되었습니다.')
            if sock.is_socket():
                ready = sp.run(client, cwd=work, env=db_env, capture_output=True, timeout=5,
                               input=b'SELECT @@port, @@default_storage_engine;\n')
                if not ready.returncode:
                    if ready.stdout.strip() != f'{port}\tInnoDB'.encode():
                        sys.exit('임시 MariaDB의 포트 또는 저장 엔진이 일치하지 않습니다.')
                    break
            time.sleep(0.1)

        db = 'egov' + secrets.token_hex(8)
        user = 'jdbc' + secrets.token_hex(6)
        password = secrets.token_hex(32)
        account = f"'{user}'@'127.0.0.1'"
        sql = f"""CREATE DATABASE {db} CHARACTER SET utf8mb4;
CREATE USER {account} IDENTIFIED BY '{password}';
"""
        if web_sql:
            sql += f"USE {db};\n" + Path(web_sql).read_text(encoding='utf-8')
            sql += f"""
SET GLOBAL sql_mode = CONCAT(@@GLOBAL.sql_mode, ',PIPES_AS_CONCAT');
GRANT SELECT, INSERT, UPDATE, DELETE ON {db}.SAMPLE TO {account};
GRANT SELECT, UPDATE ON {db}.IDS TO {account};
"""
        else:
            sql += f"GRANT CREATE, DROP, SELECT, INSERT, UPDATE, DELETE ON {db}.visit TO {account};"
        # SQL 오류 메시지에는 비밀번호가 포함될 수 있으므로 출력하지 않는다.
        setup = sp.run(client, cwd=work, env=db_env, input=sql.encode(), timeout=10,
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        if setup.returncode:
            sys.exit('MariaDB 시험 DB·계정·테이블 권한 설정에 실패했습니다.')
        check_running(server)
        key = 'WEB_DB_' if web_sql else 'EGOV_DB_'
        env = os.environ.copy()
        env[key + 'URL'] = f'jdbc:mariadb://127.0.0.1:{port}/{db}'
        env[key + 'USER'] = user
        env[key + 'PASSWORD'] = password
        with child(sys.argv[3:], env=env, stdin=3) as command:
            status = wait(command, server)
            check_running(server)
        if web_sql and status == 0:
            audit = sp.run([*client, db], cwd=work, env=db_env, capture_output=True, timeout=10,
                           input=b"""SELECT GROUP_CONCAT(OP ORDER BY SEQ SEPARATOR ''),
                                     COUNT(DISTINCT ID), COUNT(DISTINCT NAME),
                                     MIN(ID), (SELECT COUNT(*) FROM SAMPLE),
                                     (SELECT ID FROM SAMPLE WHERE ID = 'SAMPLE-00001'),
                                     (SELECT NEXT_ID FROM IDS WHERE TABLE_NAME = 'SAMPLE') FROM BOARD_AUDIT;""")
            if audit.returncode or audit.stdout.strip() != b'IUD\t1\t2\tSAMPLE-00115\t1\tSAMPLE-00001\t125':
                sys.exit('MariaDB에서 같은 글의 등록·제목 변경·삭제 이력 또는 최종 상태가 맞지 않습니다.')
            print('MariaDB: SAMPLE-00115 등록 → 수정 → 삭제, 초기 글만 유지 · 다음 채번 125 확인')

check_running()
sys.exit(status if status >= 0 else 128 - status)
PY
