#!/bin/sh
set -eu
umask 077
if [ ! -s data/password ]; then
    if [ -e data/portal.mv.db ]; then
        echo '기존 DB의 시험 비밀번호 파일이 없습니다. 같은 백업의 data/password를 복원하세요.' >&2
        exit 1
    fi
    cat /proc/sys/kernel/random/uuid > data/password
fi
export PORTAL_DEMOPASSWORD="$(cat data/password)"
exec java -jar portal.jar --server.address=0.0.0.0
