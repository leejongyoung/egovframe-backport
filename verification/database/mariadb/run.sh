#!/bin/bash
set -euo pipefail
web_sql=
mode=
if [[ ${1-} == --web || ${1-} == --web-extended || ${1-} == --transactions ]]; then
    mode=$1
    web_sql="$(dirname "$0")/web.sql"
    shift
fi
if [[ $mode == --transactions && $# != 0 ]]; then
    echo '트랜잭션 시험은 별도 명령을 받지 않습니다.' >&2
    exit 2
fi
if [[ $EUID == 0 || ( $# == 0 && $mode != --transactions ) ]]; then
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
exec python3 -I - "$prefix" "$web_sql" "$mode" "$@" 3<&0 <<'PY'
import os
import pwd
import re
import secrets
import select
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
transactions = sys.argv[3] == '--transactions'
extended = transactions or sys.argv[3] == '--web-extended'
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


def check_web(ids):
    # 매번 새 소켓 연결에서 커밋된 행만 읽는다. 롤백해도 SEQ에 빈 번호가 생길 수 있다.
    result = sp.run([*client, db], cwd=work, env=db_env, capture_output=True, timeout=10,
                    input=b"""SELECT ID, NAME, DESCRIPTION, USE_YN, REG_USER FROM SAMPLE LIMIT 2;
                              SELECT TABLE_NAME, NEXT_ID FROM IDS LIMIT 2;
                              SELECT OP, ID, NAME, DESCRIPTION, USE_YN, REG_USER, NEXT_ID
                              FROM BOARD_AUDIT ORDER BY SEQ LIMIT 7;""")
    if result.returncode:
        sys.exit('MariaDB 게시판 이력을 조회하지 못했습니다.')
    rows = result.stdout.decode('utf-8').splitlines()
    next_id = 115 + 10 * len(ids)
    if rows[:2] != ['SAMPLE-00001\t첫 게시글\t목록 확인용 게시글\tY\teGov', f'SAMPLE\t{next_id}']:
        sys.exit('MariaDB 초기 글 또는 다음 채번 값이 맞지 않습니다.')
    audit = [row.split('\t') for row in rows[2:]]
    if len(audit) != 3 * len(ids):
        sys.exit('MariaDB의 커밋된 게시글 변경 횟수가 맞지 않습니다.')
    for index, number in enumerate(ids):
        record = f'SAMPLE-{number:05d}'
        changes = audit[3 * index:3 * index + 3]
        if [row[:2] for row in changes] != [[op, record] for op in 'IUD']:
            sys.exit(f'MariaDB {record}의 등록·수정·삭제 순서가 맞지 않습니다.')
        created, updated, deleted = changes
        if created[2] == updated[2] or updated[2:] != deleted[2:]:
            sys.exit(f'MariaDB {record}의 제목 변경 또는 삭제 시점 내용이 맞지 않습니다.')
        if extended:
            title, body, use, author, block = created[2:]
            revised, edited, flag, editor, _ = updated[2:]
            if (block != str(number + 10) or (use, flag) != ('Y', 'N') or body == edited
                    or not all(re.search('[가-힣]', text) for text in (title, body, revised, edited))
                    or not re.fullmatch('[0-9a-f]{10}', author) or author != editor
                    or author not in title or author not in revised):
                sys.exit(f'MariaDB {record}의 한글 내용·사용 여부·작성자·채번 블록이 맞지 않습니다.')


def check_transactions():
    # 첫 일반 조회에서 스냅숏을 확정한 뒤 다른 연결에서 커밋한다.
    def snapshot(control, expected):
        reader.stdin.write(control + b"""
            SELECT (SELECT NEXT_ID FROM IDS WHERE TABLE_NAME='SAMPLE'),
                   (SELECT COUNT(*) FROM BOARD_AUDIT);
        """)
        reader.stdin.flush()
        if not select.select([reader.stdout], [], [], 5)[0] or reader.stdout.readline() != expected:
            sys.exit('MariaDB 반복 읽기에서 채번 또는 이력 건수가 맞지 않습니다.')

    script = Path(web_sql).with_name('transactions.sql').read_bytes()
    with child([*client, '--unbuffered', db], cwd=work, env=db_env,
               stdin=sp.PIPE, stdout=sp.PIPE) as reader:
        snapshot(b'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ; START TRANSACTION;', b'115\t0\n')
        writer = sp.run([*client, db], cwd=work, env=db_env, input=script, timeout=10)
        if writer.returncode:
            sys.exit('MariaDB 트랜잭션·검색 SQL 시험에 실패했습니다.')
        check_web((115,))
        snapshot(b'', b'115\t0\n')
        snapshot(b'COMMIT;', b'125\t3\n')
        reader.stdin.close()
        if wait(reader, server, time.monotonic() + 5):
            sys.exit('MariaDB 반복 읽기 연결이 실패했습니다.')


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

    if transactions:
        network = ['--skip-networking']
    else:
        with socket.socket() as reservation:
            reservation.bind(('127.0.0.1', 0))
            port = reservation.getsockname()[1]
        network = ['--bind-address=127.0.0.1', f'--port={port}']
    sock = Path(work) / 'db.sock'
    daemon = [prefix / 'bin/mariadbd', *common, f'--socket={sock}', f'--pid-file={work}/db.pid',
              *network, '--skip-name-resolve',
              '--default-storage-engine=InnoDB', '--local-infile=0']
    client = [prefix / 'bin/mariadb', '--no-defaults', '--protocol=socket', f'--socket={sock}',
              f'--user={admin}', '--default-character-set=utf8mb4', '--batch',
              '--skip-column-names', '--skip-reconnect']
    with child(daemon, **tools, stderr=sp.DEVNULL) as server:
        # 포트 선점 시 다른 서버에 접속하지 않도록 전용 소켓에서 준비 상태를 확인한다.
        deadline = time.monotonic() + 30
        while True:
            check_running(server)
            if time.monotonic() >= deadline:
                sys.exit('MariaDB 소켓 인증 또는 서버 준비 시간이 초과되었습니다.')
            if sock.is_socket():
                probe, expected = ('@@skip_networking', 1) if transactions else ('@@port', port)
                ready = sp.run(client, cwd=work, env=db_env, capture_output=True, timeout=5,
                               input=f'SELECT {probe}, @@default_storage_engine;\n'.encode())
                if not ready.returncode:
                    if ready.stdout.strip() != f'{expected}\tInnoDB'.encode():
                        sys.exit('임시 MariaDB의 포트 또는 저장 엔진이 일치하지 않습니다.')
                    break
            time.sleep(0.1)

        db = 'egov' + secrets.token_hex(8)
        sql = f"CREATE DATABASE {db} CHARACTER SET utf8mb4;\n"
        if not transactions:
            user = 'jdbc' + secrets.token_hex(6)
            password = secrets.token_hex(32)
            account = f"'{user}'@'127.0.0.1'"
            sql += f"CREATE USER {account} IDENTIFIED BY '{password}';\n"
        if web_sql:
            sql += f"USE {db};\nSET @extended = {int(extended)};\n" + Path(web_sql).read_text(encoding='utf-8')
            sql += "\nSET GLOBAL sql_mode = CONCAT(@@GLOBAL.sql_mode, ',PIPES_AS_CONCAT');\n"
            if not transactions:
                sql += f"GRANT SELECT, INSERT, UPDATE, DELETE ON {db}.SAMPLE TO {account};\n"
                sql += f"GRANT SELECT, UPDATE ON {db}.IDS TO {account};\n"
        else:
            sql += f"GRANT CREATE, DROP, SELECT, INSERT, UPDATE, DELETE ON {db}.visit TO {account};"
        # SQL 오류 메시지에는 비밀번호가 포함될 수 있으므로 출력하지 않는다.
        setup = sp.run(client, cwd=work, env=db_env, input=sql.encode(), timeout=10,
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        if setup.returncode:
            sys.exit('MariaDB 시험 DB·계정·테이블 권한 설정에 실패했습니다.')
        check_running(server)
        if extended:
            check_web(())
            print('MariaDB: 한글·4바이트 문자 경계, 중복 키·제목 길이 제약, 게시글·채번·이력 롤백 확인', flush=True)
        if transactions:
            check_transactions()
            check_running(server)
            print('MariaDB: 검색·페이지 구분, 문장 취소·저장점 복원, 커밋·반복 읽기 확인')
            status = 0
        else:
            key = 'WEB_DB_' if web_sql else 'EGOV_DB_'
            env = os.environ.copy()
            env[key + 'URL'] = f'jdbc:mariadb://127.0.0.1:{port}/{db}'
            env[key + 'USER'] = user
            env[key + 'PASSWORD'] = password
            with child(sys.argv[4:], env=env, stdin=3) as command:
                status = wait(command, server)
                check_running(server)
        if web_sql and not transactions and status == 0:
            ids = (115, 125) if extended else (115,)
            check_web(ids)
            records = ', '.join(f'SAMPLE-{number:05d}' for number in ids)
            print(f'MariaDB: {records} 등록 → 수정 → 삭제, 초기 글만 유지 · 다음 채번 {ids[-1] + 10} 확인')

check_running()
sys.exit(status if status >= 0 else 128 - status)
PY
