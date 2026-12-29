#!/usr/bin/env bash
# 4.3.2 시험 사본과 전용 Maven 캐시만 쓰기 가능하게 공유한다.
set -euo pipefail
umask 077
unset CDPATH
cd -P "$(dirname "$0")/../../.."

fail() {
    echo "$1" >&2
    exit 2
}

(( $# >= 3 )) || fail '사용법: bash verification/runtime/services/run.sh SOURCE REPO OUTPUTDIR [artifactId ...]'
settings="$PWD/verification/web-sample/settings.xml"
[[ $1 == /* && $2 == /* && $3 == /* ]] || fail '소스, 캐시, 결과 폴더는 절대 경로로 지정하세요.'
source43=$(cd -P "$1" && pwd)
repo=$(cd -P "$2" && pwd)
parent=$(cd -P "$(dirname "$3")" && pwd)
output="$parent/$(basename "$3")"
for path in "$source43" "$repo" "$output" "$settings"; do
    [[ $path != *[,$'\r\n'\"]* ]] || fail '쉼표·큰따옴표·줄바꿈 없는 경로가 필요합니다.'
done
shift 3
[[ -f $source43/pom.xml && -w $source43 && -d $repo/org/apache/maven && -w $repo ]] ||
    fail '쓰기 가능한 실행환경 소스 사본과 미리 채운 Maven 캐시 사본이 필요합니다.'
[[ ! -e $output && ! -L $output ]] || fail '결과 폴더는 아직 존재하지 않는 경로를 지정하세요.'
for path in "$source43" "$repo" "$output"; do
    case "$path" in
        "$PWD"/build/phase10/*|"$PWD"/build/phase12/13/*|"$PWD"/build/phase13/13/*|"$PWD"/build/phase14/15/*|"$PWD"/build/phase15/28/*) ;;
        "$PWD"|"$PWD"/*|"$HOME"/.m2|"$HOME"/.m2/*) fail '저장소 안에서는 build/phase10, build/phase12/13, build/phase13/13, build/phase14/15 또는 build/phase15/28 아래의 일회용 작업 폴더만 사용하세요. 사용자 캐시도 사용할 수 없습니다.' ;;
    esac
    [[ ! -e $path/.git && ! -e $path/.m2 && ! -e $path/settings.xml && ! -e $path/settings-security.xml ]] ||
        fail 'Git 작업 트리나 사용자 설정을 공유할 수 없습니다.'
done
[[ $source43/ != "$repo/"* && $repo/ != "$source43/"* && $output/ != "$source43/"* && $output/ != "$repo/"* ]] ||
    fail '소스, 캐시, 결과 폴더가 서로 겹치면 안 됩니다.'
for target in "$source43"/target "$source43"/*/target "$source43"/*/*/target; do
    [[ ! -e $target ]] || fail '이전 target이 없는 새 시험 사본을 준비하세요.'
done

projects=''
for artifact in "$@"; do
    [[ $artifact =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || fail '모듈은 옵션이나 경로 없이 artifactId 단위로 지정하세요.'
    projects+="${projects:+,}:$artifact"
done
set --
if [[ -n $projects ]]; then
    set -- -pl "$projects" -am
fi
uid=$(id -u); gid=$(id -g)
(( uid && gid )) || fail 'root가 아닌 사용자와 그룹으로 실행하세요.'
endpoint=${DOCKER_HOST:-$(docker context inspect -f '{{.Endpoints.docker.Host}}')}
[[ $endpoint == unix://* ]] || fail '로컬 Docker 소켓이 필요합니다.'
unset DOCKER_CONTEXT
export DOCKER_HOST="$endpoint"
mkdir "$output"
image=maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175
prefix="egov43-$(openssl rand -hex 12)"

snapshot() {
    local unit expected details id
    for unit in holder mysql mongodb redis cassandra; do
        expected="container:$holder"
        if [[ $unit == holder ]]; then expected=none; fi
        # 환경변수와 명령행에는 시험 계정 정보가 있어 필요한 필드만 읽는다.
        details=$(docker container inspect -f '{{.Id}} {{.State.Running}} {{.HostConfig.NetworkMode}} {{.HostConfig.PublishAllPorts}} {{if .HostConfig.PortBindings}}bound{{else}}none{{end}}' "$prefix-$unit")
        id=${details%% *}
        [[ $id =~ ^[0-9a-f]{64}$ && $details == "$id true $expected false none" ]] ||
            fail "$unit 실행·격리·포트 상태 불일치"
        [[ $unit != holder || $id == "$holder" ]] || fail '네트워크 보유 컨테이너 변경'
        printf '%s %s\n' "$prefix-$unit" "$details"
    done
}

cleanup() {
    local status=$? names unit name id
    trap - EXIT
    trap '' HUP INT TERM
    # 준비 스크립트가 도중에 실패해도 이번 실행이 만든 컨테이너만 역순으로 제거한다.
    names=$(docker container ls -a --no-trunc --filter "name=^/$prefix-" --format '{{.Names}} {{.ID}}') ||
        fail "컨테이너 정리 대상을 확인할 수 없습니다: $prefix"
    set --
    for unit in maven cassandra redis mongodb mysql holder; do
        while read -r name id; do
            [[ $name == "$prefix-$unit" ]] || continue
            set -- "$@" --filter "id=$id"
            if docker container rm -fv "$id" >/dev/null; then
                printf '%s %s\n' "$name" "$id" >>"$output/cleanup.removed" || status=2
            else
                status=2
            fi
        done <<<"$names"
    done
    if (( $# )); then
        names=$(docker container ls -a --no-trunc "$@" --format '{{.ID}}') ||
            fail "제거 대상 ID를 재확인할 수 없습니다: $prefix"
        [[ -z $names ]] || fail "제거 대상 컨테이너가 남아 있습니다: $prefix"
    fi
    names=$(docker container ls -a --filter "name=^/$prefix-" --format '{{.Names}}') ||
        fail "컨테이너 정리 결과를 확인할 수 없습니다: $prefix"
    [[ -z $names ]] || fail "실행 컨테이너가 남아 있습니다: $prefix"
    printf '%s\n' "$prefix" >"$output/cleaned"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

printf '격리 실행: %s · 결과: %s\n' "$prefix" "$output"
holder=$(docker run -d --rm --pull=never --name "$prefix-holder" --network none \
    --read-only --cap-drop=ALL --security-opt=no-new-privileges \
    --entrypoint /usr/bin/sleep "$image" infinity)
for service in mysql mongodb redis cassandra; do
    printf '%s 준비\n' "$service"
    (
        # 공용 준비 스크립트의 인자는 그대로 두고 이 실행에서만 이미지 다운로드를 금지한다.
        docker() {
            if [[ $1 == run ]]; then
                shift
                command docker run --pull=never "$@"
            else
                command docker "$@"
            fi
        }
        source "verification/runtime/services/$service.sh" "$prefix-$service" "$holder"
    )
done
snapshot >"$output/network.before"

# 호스트와 같은 basedir를 기록한다. Maven의 종료를 기다리는 중에도 신호를 처리한다.
docker run --rm --pull=never --name "$prefix-maven" --network "container:$holder" \
    --user "$uid:$gid" --read-only --cap-drop=ALL --security-opt=no-new-privileges \
    --tmpfs /tmp:rw,nodev,nosuid,size=2g,mode=1777 \
    --mount "type=bind,src=$source43,dst=$source43,bind-recursive=disabled" -w "$source43" \
    --mount "type=bind,src=$repo,dst=/repository,bind-recursive=disabled" \
    --mount "type=bind,src=$settings,dst=/settings.xml,readonly" \
    --entrypoint /usr/bin/env "$image" -i /bin/bash -euc '
        export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
        export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
        export MAVEN_SKIP_RC=true MAVEN_CONFIG="$HOME/.m2" MAVEN_OPTS="-Duser.home=$HOME"
        mkdir "$HOME"
        exec mvn -V -B -ntp -o -fae -Dstyle.color=never -s /settings.xml -gs /settings.xml \
            -Dmaven.repo.local=/repository -Duser.home="$HOME" "$@" clean test
    ' bash "$@" >"$output/maven.log" 2>&1 &
status=0
wait "$!" || status=$?
snapshot >"$output/network.after"
cmp -s "$output/network.before" "$output/network.after" || fail '시험 중 서버 또는 네트워크 변경'
# Docker 시작 오류를 Maven 실패로 기록하지 않는다.
grep -q '^Apache Maven 3\.9\.16 ' "$output/maven.log" || fail "Maven 시작 실패: $output/maven.log"
printf '%s\n' "$status" >"$output/maven.status"
exit "$status"
