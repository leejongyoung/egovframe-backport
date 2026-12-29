#!/bin/bash
set +x
set -euo pipefail

if (( $# != 0 )); then
    echo '사용법: bash verification/database/postgresql/transactions.sh' >&2
    exit 2
fi
if [[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') != unix://* ]]; then
    echo '로컬 Unix 소켓을 쓰는 Docker 엔진이 필요합니다.' >&2
    exit 2
fi

dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
image=postgres:17.6-alpine@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94
# 공식 이미지의 초기화 서버 대신 전용 소켓 하나만 쓰는 클러스터를 직접 시작한다.
cat "$dir/web.sql" "$dir/transactions.sql" | docker run --rm --init -i --pull=never \
    --network=none --read-only --memory=512m --user postgres \
    --tmpfs /var/lib/postgresql/data:rw,nosuid,nodev,size=192m,mode=1777 \
    --entrypoint sh "$image" -ec '
        export PGDATA="$PGDATA/cluster"
        export PGHOST="$PGDATA"
        initdb --locale=C --encoding=UTF8 --auth-local=trust --auth-host=scram-sha-256 >/dev/null
        pg_ctl -s -w -t 15 -l "$PGDATA/server.log" \
            -o "-k $PGHOST -c listen_addresses= -c statement_timeout=5000 -c lock_timeout=2000" start
        psql -Xqw -v ON_ERROR_STOP=1 -d postgres -c "CREATE ROLE board LOGIN" \
            -c "CREATE DATABASE board OWNER board"
        export PGUSER=board PGDATABASE=board
        psql -Xqw -v ON_ERROR_STOP=1 -o /dev/null -f -
        pg_ctl -s -w -t 15 -m fast stop
    '
