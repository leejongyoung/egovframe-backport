#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."

usage() {
    echo '사용법: bash verification/services/run.sh all | 대상 [대상 ...] (mongodb redis cassandra r2dbc boot)' >&2
    exit 2
}

(( $# )) || usage
if [[ $# == 1 && $1 == all ]]; then
    set -- mongodb redis cassandra r2dbc boot
fi
# 도중에 잘못된 인수가 발견돼 앞선 서버만 실행되는 일이 없도록 먼저 모두 검사한다.
selected=' '
for service in "$@"; do
    case "$service" in
        mongodb|redis|cassandra|r2dbc|boot) ;;
        *) usage ;;
    esac
    [[ $selected != *" $service "* ]] || usage
    selected+="$service "
done

if [[ -z ${JAVA_HOME:-} || ! -x $JAVA_HOME/bin/javac ]] || [[ $("$JAVA_HOME/bin/javac" -version 2>&1) != 'javac 17.'* ]]; then
    echo 'JAVA_HOME을 JDK 17로 지정하세요.' >&2
    exit 2
fi
export PATH="$JAVA_HOME/bin:$PATH"
if [[ $(python3 --version) != 'Python 3.12.'* || $(mvn -B -v) != *'Apache Maven 3.9.16 '* ]]; then
    echo 'Python 3.12와 Maven 3.9.16이 필요합니다.' >&2
    exit 2
fi

base=$PWD/build/phase9/36
export EGOV_MAVEN_REPO=${EGOV_MAVEN_REPO:-$base/repo}
mkdir -p "$base" "$EGOV_MAVEN_REPO"
EGOV_MAVEN_REPO=$(cd "$EGOV_MAVEN_REPO" && pwd)
work=$(mktemp -d "$base/run.XXXXXXXX")
if [[ $selected != ' boot ' ]]; then
    docker info >/dev/null
    if [[ $selected == *' mongodb '* ]] && ! docker image inspect mongo:7 >/dev/null 2>&1; then
        echo '먼저 docker pull mongo:7 로 로컬 이미지를 준비하세요.' >&2
        exit 2
    fi
    revision=617153f5854ed707b93a3783f2b95743035460b1
    export GIT_NO_REPLACE_OBJECTS=1
    if [[ -z ${EGOV_RUNTIME_GIT:-} && ! -d build/phase5/runtime/objects.git ]]; then
        EGOV_RUNTIME_GIT=$work/runtime.git
        trap 'rm -rf -- "$work/runtime.git"' EXIT
        git init --bare -q "$EGOV_RUNTIME_GIT"
        git -C "$EGOV_RUNTIME_GIT" fetch -q --no-tags --depth=1 \
            https://github.com/eGovFramework/egovframe-runtime.git refs/tags/v5.1.0-Beta-2
        [[ $(git -C "$EGOV_RUNTIME_GIT" rev-parse 'FETCH_HEAD^{commit}') == "$revision" ]] || {
            echo '공식 Beta-2 태그의 커밋이 예상과 다릅니다.' >&2
            exit 1
        }
    fi
    export EGOV_RUNTIME_GIT=${EGOV_RUNTIME_GIT:-$PWD/build/phase5/runtime/objects.git}
    git -C "$EGOV_RUNTIME_GIT" cat-file -e "$revision^{commit}"
fi

total=0
for service in "$@"; do
    case "$service" in
        mongodb)   number=21; suite=MongoServiceTest; count=4 ;;
        redis)     number=22; suite=RedisServiceTest; count=3 ;;
        cassandra) number=23; suite=CassandraServiceTest; count=2 ;;
        r2dbc)     number=24; suite=R2dbcServiceTest; count=2 ;;
        boot)      number=26; suite=boot.BootSampleTest; count=3 ;;
    esac
    root=build/phase9/$number
    previous=("$root"/run.*)
    log=$work/$service.log
    printf '%s 연동 시험 시작\n' "$service"
    bash "verification/services/$service/run.sh" >"$log" 2>&1 || {
        status=$?
        printf '%s 실행 실패 (종료 %s) · 비공개 로그: %s\n' "$service" "$status" "${log#"$PWD/"}" >&2
        exit "$status"
    }
    # 실행기의 서버 대조가 끝난 뒤, 이전 실행이나 동시 실행의 XML을 합산하지 않는다.
    python3 - "$root" "$service" "$suite" "$count" "${previous[@]}" <<'PY'
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

root, service, suite, count, *previous = sys.argv[1:]
created = set(Path(root).glob('run.*')).difference(map(Path, previous))
if len(created) != 1:
    sys.exit(f'{service}: 이번 실행 폴더를 하나로 특정할 수 없습니다.')
reports = created.pop() / service / 'target/surefire-reports'
name = f'org.egovframe.backport.{suite}'
report = reports / f'TEST-{name}.xml'
if set(reports.glob('TEST-*.xml')) != {report}:
    sys.exit(f'{service}: 시험 XML이 누락됐거나 예상하지 않은 결과가 있습니다.')
xml = ET.parse(report).getroot()
cases = xml.findall('testcase')
if (xml.tag != 'testsuite' or xml.get('name') != name or xml.get('tests') != count
        or any(xml.get(key) != '0' for key in ('errors', 'failures', 'skipped'))
        or len(cases) != int(count)
        or any(case.find(tag) is not None for case in cases for tag in ('failure', 'error', 'skipped'))):
    sys.exit(f'{service}: 시험 {count}건의 통과 근거가 일치하지 않습니다.')
print(f'{service} {len(cases)}건 통과 · {report}')
PY
    total=$((total + count))
done
printf '연동 대상 %d개 · 시험 %d건 통과 · 실패·오류·건너뜀 각 0건\n' "$#" "$total"
