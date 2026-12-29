#!/usr/bin/env bash
# 기본 34개 프로젝트와 원본 POM이 생략한 네 모듈을 서로 다른 사본에서 실행한다.
set -euo pipefail
umask 077
unset CDPATH
cd -P "$(dirname "$0")/../../.."

fail() { echo "$1" >&2; exit 2; }
groups_to_run=(default services)
prepare=prepare
if (( $# )); then
    [[ $# == 1 && $1 == --services-only ]] || fail '사용법: bash verification/runtime/beta-services/run.sh [--services-only]'
    groups_to_run=(services)
    prepare=prepare-services
fi
uid=$(id -u); gid=$(id -g)
(( uid && gid )) || fail '비루트 계정으로 실행하세요.'
[[ $PWD != *[,$'\r\n'\"]* ]] || fail '쉼표·큰따옴표·줄바꿈 없는 경로가 필요합니다.'
endpoint=${DOCKER_HOST:-$(docker context inspect -f '{{.Endpoints.docker.Host}}')}
[[ $endpoint == unix://* ]] || fail '로컬 Docker 소켓이 필요합니다.'
unset DOCKER_CONTEXT
export DOCKER_HOST="$endpoint"

# 기존 준비 스크립트의 docker run에도 로컬 이미지·아키텍처 제약을 적용한다.
docker() {
    if [[ $1 == run ]]; then
        shift
        command docker run --pull=never --platform linux/arm64 "$@"
    else
        command docker "$@"
    fi
}
image=$(<build/phase9/12/line51-arm64.iid)
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]] || fail 'line51 이미지 ID가 필요합니다.'
[[ $(docker image inspect -f '{{.Os}}/{{.Architecture}}' "$image") == linux/arm64 ]] || fail 'Linux arm64 이미지가 필요합니다.'
cache=$PWD/build/phase7/maven51
settings=$PWD/verification/web-sample/settings.xml
[[ -d $cache/org/apache/maven && ! -L $cache && ! -f $cache/settings.xml && ! -f $cache/settings-security.xml && -f $settings && ! -L $settings ]] || fail '전용 캐시와 저장소 설정을 확인하세요.'
python="$(mise where python@3.12.16)/bin/python3"
report() { PYTHONPATH="$PWD" "$python" -B verification/runtime/beta-services/report.py "$work" "$1"; }
db=build/phase5/runtime/objects.git
rev=617153f5854ed707b93a3783f2b95743035460b1
[[ $(git -C "$db" rev-parse 'refs/tags/v5.1.0-Beta-2^{commit}') == "$rev" ]] || fail 'Beta-2 태그 불일치'
mkdir -p build/phase14/24
work=$(mktemp -d "$PWD/build/phase14/24/services-XXXXXXXX")
prefix="egov51-$(openssl rand -hex 12)"
printf '격리 실행: %s · 결과: %s\n' "$prefix" "$work"
printf '%s\n' "$rev" "$image" "$prefix" > "$work/inputs"
for group in "${groups_to_run[@]}"; do
    mkdir -p "$work/$group/source"
    git -C "$db" archive "$rev" | tar -xf - -C "$work/$group/source"
done
report "$prepare"

snapshot() {
    local unit expected details id
    for unit in holder mongodb redis cassandra; do
        expected="container:$holder"
        if [[ $unit == holder ]]; then expected=none; fi
        details=$(docker container inspect -f '{{.Id}} {{.State.Running}} {{.HostConfig.NetworkMode}} {{.HostConfig.PublishAllPorts}} {{if .HostConfig.PortBindings}}bound{{else}}none{{end}} {{.Image}}' "$prefix-$unit")
        id=${details%% *}
        [[ $id =~ ^[0-9a-f]{64}$ && $details == "$id true $expected false none sha256:"* ]] ||
            fail "$unit 실행·격리·포트 상태 불일치"
        printf '%s %s\n' "$prefix-$unit" "$details"
    done
}

cleanup() {
    local status=$? names unit
    trap - EXIT
    trap '' HUP INT TERM
    names=$(docker container ls -a --filter "name=^/$prefix-" --format '{{.Names}}') || fail "정리 대상을 확인할 수 없습니다: $prefix"
    for unit in maven cassandra redis mongodb holder; do
        if grep -Fxq "$prefix-$unit" <<<"$names"; then
            docker container rm -fv "$prefix-$unit" >/dev/null || status=2
        fi
    done
    names=$(docker container ls -a --filter "name=^/$prefix-" --format '{{.Names}}') || fail "정리 확인 실패: $prefix"
    [[ -z $names ]] || fail "컨테이너가 남아 있습니다: $prefix"
    printf '%s\n' "$prefix" >"$work/cleaned"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

result=0
measure() {
    local group=$1 network=$2 out="$work/$1" status=0
    shift 2
    printf '%s: Maven 실행\n' "$group"
    # 백그라운드 프로세스는 함수가 아닌 Docker CLI 자체여야 신호 후 정리할 수 있다.
    command docker run --pull=never --platform linux/arm64 --rm --name "$prefix-maven" --network "$network" \
        --user "$uid:$gid" --read-only --cap-drop ALL --security-opt no-new-privileges \
        --tmpfs /tmp:rw,nodev,nosuid,size=2g,mode=1777 \
        --mount "type=bind,src=$cache,dst=/cache,readonly,bind-recursive=disabled" \
        --mount "type=bind,src=$settings,dst=/settings.xml,readonly" \
        --mount "type=bind,src=$out/source,dst=/source,bind-recursive=disabled" -w /source \
        --entrypoint /usr/bin/env "$image" -i /bin/bash -euc '
            export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
            export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
            export MAVEN_SKIP_RC=true MAVEN_CONFIG="$HOME/.m2" MAVEN_OPTS="-Duser.home=$HOME"
            mkdir "$HOME"
            cp -R /cache /tmp/repository
            chmod -R u+rwX /tmp/repository
            exec mvn -V -B -ntp -o -fae -Dstyle.color=never -s /settings.xml -gs /settings.xml \
                -Dmaven.repo.local=/tmp/repository -Duser.home="$HOME" "$@" clean test
        ' bash "-Degovframe.backport.execution=$prefix:$group" "$@" >"$out/maven.log" 2>&1 &
    wait "$!" || status=$?
    grep -q '^Apache Maven 3\.9\.16 ' "$out/maven.log" || fail "Maven 시작 실패: $out/maven.log"
    printf '%s\n' "$status" >"$out/maven.status"
    status=0
    report "$group" || status=$?
    (( status <= 1 )) || exit "$status"
    if (( status )); then result=1; fi
}

if [[ ${groups_to_run[0]} == default ]]; then measure default none; fi
holder=$(docker run -d --rm --name "$prefix-holder" --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --entrypoint /usr/bin/sleep "$image" infinity)
for service in mongodb redis cassandra; do
    printf '%s 준비\n' "$service"
    # 같은 깊이의 스크립트에 전용 이름·네트워크만 넘기고 설정 변경은 상속하지 않는다.
    (source "verification/runtime/services/$service.sh" "$prefix-$service" "$holder")
done
snapshot >"$work/network.before"
measure services "container:$holder" -pl "$(<"$work/projects")" -am
snapshot >"$work/network.after"
cmp -s "$work/network.before" "$work/network.after" || fail '시험 중 서버 또는 네트워크 변경'
exit "$result"
