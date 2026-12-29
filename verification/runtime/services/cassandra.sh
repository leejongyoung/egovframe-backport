#!/usr/bin/env bash
# 4.3.2 psl.reactive.cassandra 전용. 실패 시에도 컨테이너 정리는 호출자가 맡는다.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $# != 2 || ! $2 =~ ^[0-9a-f]{12,64}$ ]]; then
    echo '사용법: bash verification/runtime/services/cassandra.sh CONTAINER_NAME NETWORK_HOLDER_ID' >&2
    exit 2
fi
if [[ $(docker container inspect -f '{{.HostConfig.NetworkMode}} {{.State.Running}}' "$2") != 'none true' ]]; then
    echo '실행 중인 --network none 컨테이너가 필요합니다.' >&2
    exit 2
fi

revision=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
config=Persistence/org.egovframe.rte.psl.reactive.cassandra/src/test/java/org/egovframe/rte/psl/reactive/cassandra/repository/CassandraConfiguration.java
password=$(git --git-dir=build/phase5/runtime/objects.git show "$revision:$config" |
    sed -n 's/^[[:space:]]*private String password = "\([[:alnum:]]*\)";$/\1/p')
[[ $password =~ ^[[:alnum:]]+$ ]] || { echo '원본 Cassandra 시험 설정을 확인하세요.' >&2; exit 2; }
admin_password=$(openssl rand -hex 32)

image=cassandra:4.1@sha256:14f47a2ca3accdf9732342c5da22b53ca083830fcb56b6f5a5ceaec49453b789
id=$(docker run -d --rm --name "$1" --network "container:$2" \
    --cpus 2 --memory 1536m --tmpfs /var/lib/cassandra:rw,nosuid,nodev,noexec,size=512m \
    -e MAX_HEAP_SIZE=512M -e HEAP_NEWSIZE=128M \
    -e JVM_EXTRA_OPTS=-Djdk.net.hosts.file=/tmp/cassandra.hosts \
    -e CASSANDRA_LISTEN_ADDRESS=127.0.0.1 -e CASSANDRA_RPC_ADDRESS=127.0.0.1 \
    -e CASSANDRA_ENDPOINT_SNITCH=GossipingPropertyFileSnitch -e CASSANDRA_DC=datacenter1 \
    "$image" bash -ec '
        # --network none의 호스트 이름은 Cassandra JVM 안에서만 해석한다.
        printf "127.0.0.1 localhost %s\n" "$(hostname)" > /tmp/cassandra.hosts
        sed -i -e "s/^authenticator:.*/authenticator: PasswordAuthenticator/" \
               -e "s/^authorizer:.*/authorizer: CassandraAuthorizer/" "$CASSANDRA_CONF/cassandra.yaml"
        exec docker-entrypoint.sh cassandra -f
    ')

# TCP 연결보다 기본 관리자 역할 생성이 늦을 수 있다. 인증된 질의까지 기다린다.
state=$(docker exec -i "$id" timeout -k 5 120 bash -ec '
    IFS= read -r password
    credentials=$(mktemp)
    trap "rm -f $credentials" EXIT
    login() { printf "[PlainTextAuthProvider]\nusername = %s\npassword = %s\n" "$1" "$2" > "$credentials"; }
    query() { cqlsh --disable-history --credentials "$credentials" 127.0.0.1 9042 "$@"; }
    login cassandra cassandra
    until query -e "SELECT release_version FROM system.local" >/dev/null 2>&1; do sleep 1; done
    query
    login com "$password"
    query -k com -e "SELECT data_center FROM system.local; SELECT id,sample_id,name,description,use_yn,reg_user FROM sample LIMIT 1;"
' <<CQL
$password
ALTER ROLE cassandra WITH PASSWORD = '$admin_password';
CREATE KEYSPACE com WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': 1};
CREATE TABLE com.sample (id text, sample_id text, name text, description text, use_yn text, reg_user text, PRIMARY KEY (id, sample_id));
CREATE ROLE com WITH PASSWORD = '$password' AND LOGIN = true;
GRANT SELECT ON TABLE com.sample TO com;
GRANT MODIFY ON TABLE com.sample TO com;
CQL
)
if [[ $state != *datacenter1* || $state != *'(0 rows)'* ]]; then
    echo 'Cassandra 데이터센터 또는 시험 테이블 초기 상태가 일치하지 않습니다.' >&2
    exit 1
fi
