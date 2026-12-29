#!/bin/bash
set +x
set -euo pipefail
umask 077

if (( $# == 0 || EUID == 0 )); then
    echo '일반 사용자로 실행하세요: bash verification/database/postgresql/run.sh 명령 [인자 ...]' >&2
    exit 2
fi

bin=$(brew --prefix postgresql@17)/bin
for tool in initdb postgres pg_ctl psql; do
    if [[ ! -x $bin/$tool ]]; then
        echo "Homebrew postgresql@17 실행 파일이 필요합니다: $tool" >&2
        exit 2
    fi
done

# 외부 서비스 설정이나 PGHOSTADDR가 사설 소켓·루프백 주소를 덮어쓰지 못하게 한다.
unset PGDATA PGHOST PGHOSTADDR PGPORT PGUSER PGDATABASE PGPASSWORD PGPASSFILE \
    PGSERVICE PGSERVICEFILE PGOPTIONS PGSSLMODE PGREQUIRESSL PGCLIENTENCODING \
    PGTARGETSESSIONATTRS PGCHANNELBINDING EGOV_DB_URL EGOV_DB_USER EGOV_DB_PASSWORD

# macOS의 Unix 소켓 경로 길이 제한을 위해 짧은 전용 디렉터리를 쓴다.
work=$(mktemp -d /tmp/egov-pg.XXXXXXXXXX)
data=$work/data
child=
cleanup() {
    local status=$?
    trap '' HUP INT TERM
    if [[ -n $child ]]; then
        kill -TERM "$child" 2>/dev/null || :
    fi
    if [[ -f $data/postmaster.pid ]] && ! "$bin/pg_ctl" -s -D "$data" -m fast -w -t 30 stop; then
        echo "임시 PostgreSQL 종료를 확인하지 못해 삭제하지 않았습니다: $work" >&2
        exit 1
    fi
    rm -rf -- "$work"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

"$bin/initdb" -D "$data" --locale=C --encoding=UTF8 --auth-local=peer \
    --auth-host=scram-sha-256 --no-instructions >/dev/null
port=$(python3 -c 'import socket
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    print(sock.getsockname()[1])')
"$bin/pg_ctl" -s -D "$data" -l "$work/server.log" -w -t 30 \
    -o "-h 127.0.0.1 -p $port -k $work" start

# 관리자는 전용 소켓의 peer 인증만 쓴다. 시험에는 DB 소유권만 있는 별도 로그인을 넘긴다.
user=egov_jdbc_$$
database=egov_test_$$
EGOV_DB_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
export EGOV_DB_PASSWORD
"$bin/psql" -X -q -w -h "$work" -p "$port" -d postgres \
    -v ON_ERROR_STOP=1 -v app_user="$user" -v app_db="$database" <<'SQL'
SET log_min_error_statement = 'panic';
\getenv secret EGOV_DB_PASSWORD
CREATE ROLE :"app_user" LOGIN PASSWORD :'secret';
CREATE DATABASE :"app_db" OWNER :"app_user";
SQL

export PGHOST=127.0.0.1 PGPORT="$port" PGDATABASE="$database" PGUSER="$user" PGPASSWORD="$EGOV_DB_PASSWORD"
export EGOV_DB_URL="jdbc:postgresql://$PGHOST:$PGPORT/$PGDATABASE" EGOV_DB_USER="$PGUSER"
# web.sh도 같은 임시 서버와 신호 처리를 쓰되 명령 전후에 SQL을 실행한다.
run_command() {
    local status=0
    # 비대화형 Bash가 백그라운드 명령의 표준 입력을 닫기 전에 별도로 보존한다.
    "$@" <&3 3<&- &
    child=$!
    wait "$child" || status=$?
    child=
    return "$status"
} 3<&0

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    run_command "$@"
fi
