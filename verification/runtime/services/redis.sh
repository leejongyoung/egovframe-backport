#!/usr/bin/env bash
# 4.3.2 psl.reactive.redis 전용. 실패 시에도 컨테이너 정리는 호출자가 맡는다.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $# != 2 || ! $2 =~ ^[0-9a-f]{12,64}$ ]]; then
    echo '사용법: bash verification/runtime/services/redis.sh CONTAINER_NAME NETWORK_HOLDER_ID' >&2
    exit 2
fi
if [[ $(docker container inspect -f '{{.HostConfig.NetworkMode}} {{.State.Running}}' "$2") != 'none true' ]]; then
    echo '실행 중인 --network none 컨테이너가 필요합니다.' >&2
    exit 2
fi

revision=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
config=Persistence/org.egovframe.rte.psl.reactive.redis/src/test/java/org/egovframe/rte/psl/reactive/redis/repository/RedisConfiguration.java
password=$(git --git-dir=build/phase5/runtime/objects.git show "$revision:$config" |
    sed -n 's/^[[:space:]]*private String password = "\([[:alnum:]]*\)";$/\1/p')
[[ $password =~ ^[[:alnum:]]+$ ]] || { echo '원본 Redis 시험 설정을 확인하세요.' >&2; exit 2; }

# TCP는 이 컨테이너 안의 소켓으로 인증 설정을 마친 뒤에만 연다.
image=redis:7-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe
id=$(docker run -d --rm --name "$1" --network "container:$2" \
    --tmpfs /data:rw,nosuid,nodev,noexec,size=16m "$image" \
    redis-server --bind 127.0.0.1 -::1 --port 0 --unixsocket /data/redis.sock \
    --unixsocketperm 600 --save '' --appendonly no)

docker exec -i "$id" timeout 15 sh -ec '
    IFS= read -r REDISCLI_AUTH
    socket() { redis-cli --raw -e -s /data/redis.sock "$@"; }
    until [ "$(socket PING 2>/dev/null)" = PONG ]; do sleep 0.1; done
    [ "$(printf %s "$REDISCLI_AUTH" | socket -x CONFIG SET requirepass)" = OK ]
    export REDISCLI_AUTH
    [ "$(socket CONFIG SET port 6379)" = OK ]

    tcp() { redis-cli --raw -e -h 127.0.0.1 -p 6379 "$@"; }
    [ "$(tcp PING)" = PONG ]
    [ "$(tcp LPUSH readiness probe)" = 1 ]
    [ "$(tcp LPOP readiness)" = probe ]
    [ "$(tcp DBSIZE)" = 0 ]
' <<<"$password"
