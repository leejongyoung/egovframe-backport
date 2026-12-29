#!/usr/bin/env bash
set +x
set -euo pipefail
umask 077

root=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$root"
rev=617153f5854ed707b93a3783f2b95743035460b1
module=Persistence/org.egovframe.rte.psl.reactive.redis
image=redis:7-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe
settings=$root/verification/web-sample/settings.xml
if [[ $# != 0 || -z ${JAVA_HOME:-} || ! -x $JAVA_HOME/bin/java ]] || ! "$JAVA_HOME/bin/java" -version 2>&1 | grep -q 'version "17\.'; then
    echo 'JAVA_HOME을 JDK 17로 지정하고 bash verification/services/redis/run.sh를 실행하세요.' >&2
    exit 2
fi

mkdir -p build/phase9/22
run=$(mktemp -d "$root/build/phase9/22/run.XXXXXXXX")
work=$run/work
source=$work/source
reports=$run/redis/target/surefire-reports
child=
cleanup() {
    local status=$?
    trap '' HUP INT TERM
    if [[ -n $child ]]; then
        kill -TERM "$child" 2>/dev/null || :
    fi
    if [[ -s $work/redis.cid ]]; then
        docker rm -fv "$(<"$work/redis.cid")" >/dev/null || status=1
    fi
    rm -rf -- "$work"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir -p "$source"

objects=${EGOV_RUNTIME_GIT:-$root/build/phase5/runtime/objects.git}
if [[ -z ${EGOV_RUNTIME_GIT:-} && ! -d $objects ]]; then
    objects=$work/objects.git
    git init --bare -q "$objects"
    git -C "$objects" fetch --depth=1 --no-tags https://github.com/eGovFramework/egovframe-runtime.git refs/tags/v5.1.0-Beta-2
    [[ $(git -C "$objects" rev-parse 'FETCH_HEAD^{commit}') == "$rev" ]]
fi
# 모듈 선택에 필요한 POM과 Redis·선행 모듈의 운영 소스만 추출한다.
git --no-replace-objects -C "$objects" archive "$rev" LICENSE pom.xml '*/*/pom.xml' \
    Foundation/org.egovframe.rte.fdl.logging/src/main Foundation/org.egovframe.rte.fdl.cmmn/src/main \
    "$module/src/main" | tar -xf - -C "$source"
pom=$source/$module/pom.xml
[[ $(grep -Fc '<skipTests>true</skipTests>' "$pom") == 1 ]]
sed 's|<skipTests>true</skipTests>|<skipTests>false</skipTests>|' "$pom" > "$work/test-pom.xml"
mv "$work/test-pom.xml" "$pom"
tests=$source/$module/src/test/java/org/egovframe/backport
mkdir -p "$tests"
cp verification/services/redis/RedisServiceTest.java "$tests/"

# 일회용 인증 값은 프로세스 인자나 Maven 시스템 속성에 넣지 않는다.
password=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
printf 'requirepass %s\nsave ""\nappendonly no\n' "$password" > "$work/redis.conf"
# 비공개 작업 폴더 안의 이 파일만 컨테이너의 redis 사용자에게 읽기 전용으로 제공한다.
chmod 444 "$work/redis.conf"
docker run -d --cidfile "$work/redis.cid" --publish 127.0.0.1::6379 --read-only \
    --tmpfs /data:rw,nosuid,nodev,noexec,size=32m \
    --mount "type=bind,src=$work/redis.conf,dst=/etc/redis.conf,readonly" \
    "$image" redis-server /etc/redis.conf >/dev/null
cid=$(<"$work/redis.cid")
redis() {
    REDISCLI_AUTH=$password docker exec -e REDISCLI_AUTH "$cid" redis-cli -e --raw "$@"
}
deadline=$((SECONDS + 30))
until [[ $(redis PING 2>/dev/null) == PONG ]]; do
    if (( SECONDS >= deadline )) || [[ $(docker inspect -f '{{.State.Running}}' "$cid") != true ]]; then
        echo '임시 Redis 기동 또는 인증에 실패했습니다.' >&2
        exit 1
    fi
    sleep 1
done
address=$(docker port "$cid" 6379/tcp)
[[ $address =~ ^127\.0\.0\.1:([0-9]+)$ ]]
port=${BASH_REMATCH[1]}
printf 'Redis: %s\n' "$(redis INFO server | grep '^redis_version:' | tr -d '\r')"
[[ $(redis SET phase9:probe "${run##*/}") == OK ]]

EGOV_REDIS_PASSWORD=$password mvn -B -ntp -V -s "$settings" -gs "$settings" \
    -Dmaven.repo.local="${EGOV_MAVEN_REPO:-$work/maven}" -f "$source/pom.xml" \
    -pl "$module" -am -Dtest=RedisServiceTest -Dsurefire.failIfNoSpecifiedTests=false \
    -Dredis.port="$port" -Dredis.probe="${run##*/}" test &
child=$!
status=0
wait "$child" || status=$?
child=
if [[ -d $source/$module/target/surefire-reports ]]; then
    mkdir -p "$run/redis/target"
    mv "$source/$module/target/surefire-reports" "$reports"
    printf 'Surefire: %s\n' "${reports#"$root/"}"
fi
(( status == 0 )) || exit "$status"
# 선행 모듈에 지정 시험이 없어도 빌드되므로, Redis 시험 생략은 별도로 차단한다.
grep -Fq 'tests="3" errors="0" skipped="0" failures="0"' "$reports/TEST-org.egovframe.backport.RedisServiceTest.xml"
[[ $(redis GET phase9:probe) == "확인:${run##*/}" ]]
[[ $(redis DEL phase9:probe) == 1 && $(redis DBSIZE) == 0 ]]
echo 'Redis 저장소 3건 통과 · redis-cli 양방향 대조 완료 · 남은 키 0개'
