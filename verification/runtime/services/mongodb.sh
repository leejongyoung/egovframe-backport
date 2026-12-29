#!/usr/bin/env bash
# 4.3.2 동기·리액티브 MongoDB 원본 시험 전용. 실패 시에도 정리는 호출자가 맡는다.
set -euo pipefail
cd "$(dirname "$0")/../../.."
if [[ $# != 2 || ! $2 =~ ^[0-9a-f]{12,64}$ ]]; then
    echo '사용법: bash verification/runtime/services/mongodb.sh CONTAINER_NAME NETWORK_HOLDER_ID' >&2
    exit 2
fi
if [[ $(docker container inspect -f '{{.HostConfig.NetworkMode}} {{.State.Running}}' "$2") != 'none true' ]]; then
    echo '실행 중인 --network none 컨테이너가 필요합니다.' >&2
    exit 2
fi

revision=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
properties=Persistence/org.egovframe.rte.psl.data.mongodb/src/test/resources/META-INF/spring/mongo.properties
password=$(git --git-dir=build/phase5/runtime/objects.git show "$revision:$properties" | sed -n 's/^mongodb\.password=//p')
[[ $password =~ ^[[:alnum:]]+$ ]] || { echo '원본 MongoDB 시험 설정을 확인하세요.' >&2; exit 2; }

# 익명 쓰기와 명시적 사용자 인증을 모두 지원해야 한다. 격리된 루프백에서만 사용한다.
image=mongo:7@sha256:2e7d41a1f44c2298ee549ab9be485f1e09fc80864b39d55b2a738d7bd8651208
id=$(docker run -d --rm --name "$1" --network "container:$2" \
    --tmpfs /data/db:rw,nosuid,nodev,noexec,size=512m \
    --tmpfs /data/configdb:rw,nosuid,nodev,noexec,size=16m \
    "$image" mongod --bind_ip 127.0.0.1 --port 27017 --noauth --wiredTigerCacheSizeGB 0.25)

# 이 컨테이너의 소켓이 생긴 뒤 실제 시험과 같은 TCP 경로를 확인한다.
docker exec "$id" timeout 30 bash -ec 'until [[ -S /tmp/mongodb-27017.sock ]]; do sleep 1; done'
docker exec -i "$id" timeout 30 mongosh --quiet --norc 'mongodb://127.0.0.1:27017/com?serverSelectionTimeoutMS=10000' --eval '
    const password = require("fs").readFileSync(0, "utf8").trim();
    function checkWrite(database) {
        const probe = database.getCollection("setup_probe");
        probe.insertOne({_id: 1});
        if (!probe.findOne({_id: 1}) || !probe.drop()) quit(1);
    }
    checkWrite(db.getSiblingDB("user"));
    db.createUser({user: "com", pwd: password, roles: ["readWrite"]});
    db.auth("com", password);
    const users = db.runCommand({connectionStatus: 1}).authInfo.authenticatedUsers;
    if (!users.some(u => u.user === "com" && u.db === "com")) quit(1);
    checkWrite(db);
    print("MongoDB " + db.version() + " · user(익명), com(인증) 준비 완료");
' <<<"$password"
