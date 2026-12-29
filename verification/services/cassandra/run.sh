#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $# != 0 || -z ${JAVA_HOME:-} ]] || ! "$JAVA_HOME/bin/java" -version 2>&1 | grep -q 'version "17\.'; then
    echo 'JAVA_HOME을 JDK 17로 지정하고 bash verification/services/cassandra/run.sh를 실행하세요.' >&2
    exit 2
fi
export PATH="$JAVA_HOME/bin:$PATH"

revision=617153f5854ed707b93a3783f2b95743035460b1
tag=refs/tags/v5.1.0-Beta-2
image=cassandra:4.1@sha256:14f47a2ca3accdf9732342c5da22b53ca083830fcb56b6f5a5ceaec49453b789
module=Persistence/org.egovframe.rte.psl.reactive.cassandra
settings="$PWD/verification/web-sample/settings.xml"
mkdir -p build/phase9/23
run=$(mktemp -d "$PWD/build/phase9/23/run.XXXXXXXX")
work="$run/work"
source_dir="$work/source51"
reports="$run/cassandra/target/surefire-reports"
mkdir -p "$source_dir"
cleanup() {
    local status=$?
    trap '' HUP INT TERM
    if [[ -s $work/cid ]]; then
        timeout 30 docker rm -fv "$(<"$work/cid")" >/dev/null || status=1
    fi
    rm -rf -- "$work"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

repo=${EGOV_MAVEN_REPO:-"$work/repo"}
objects=${EGOV_RUNTIME_GIT:-build/phase5/runtime/objects.git}
if [[ -z ${EGOV_RUNTIME_GIT:-} && ! -d $objects ]]; then
    objects="$work/objects.git"
    git init --bare -q "$objects"
    timeout 120 git -C "$objects" fetch --no-tags --depth=1 \
        https://github.com/eGovFramework/egovframe-runtime.git "$tag:$tag"
    test "$(git -C "$objects" rev-parse "$tag^{commit}")" = "$revision"
fi

# 전체 모듈의 모델과 필요한 두 모듈의 제품 코드만 풀고 새 시험만 추가한다.
git --no-replace-objects -C "$objects" archive "$revision" LICENSE pom.xml '*/*/pom.xml' \
    Foundation/org.egovframe.rte.fdl.logging/src/main "$module/src/main" | tar -x -C "$source_dir"
project="$source_dir/$module"
mkdir -p "$project/src/test/java/org/egovframe/backport"
cp verification/services/cassandra/CassandraServiceTest.java "$project/src/test/java/org/egovframe/backport/"
test "$(grep -Fc '<skipTests>true</skipTests>' "$project/pom.xml")" = 1
sed 's|<skipTests>true</skipTests>|<skipTests>false</skipTests><reportsDirectory>${cassandra.reports}</reportsDirectory>|' \
    "$project/pom.xml" > "$project/pom.test.xml"
mv "$project/pom.test.xml" "$project/pom.xml"

cid=$(timeout 180 docker run --detach --cidfile "$work/cid" --cpus=2 --memory=1536m \
    -e MAX_HEAP_SIZE=512M -e HEAP_NEWSIZE=100M -p 127.0.0.1::9042 "$image")
endpoint=$(docker port "$cid" 9042/tcp)
[[ $endpoint =~ ^127\.0\.0\.1:([0-9]+)$ ]]
port=${BASH_REMATCH[1]}
timeout 120 docker exec "$cid" bash -ec '
    until cqlsh -e "SELECT release_version FROM system.local" 2>/dev/null; do sleep 2; done'
timeout 30 docker exec -i "$cid" cqlsh <<'CQL'
CREATE KEYSPACE egov_service WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};
CREATE TABLE egov_service.posts (board text, number int, title text, PRIMARY KEY (board, number));
CQL

timeout -k 15 420 mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$repo" \
    -f "$source_dir/pom.xml" -pl :egovframe-rte-psl-reactive-cassandra -am \
    -Dcassandra.port="$port" -Dcassandra.reports="$reports" \
    -Dtest=CassandraServiceTest -Dsurefire.failIfNoSpecifiedTests=false test
report="$reports/TEST-org.egovframe.backport.CassandraServiceTest.xml"
# Maven 성공만으로는 시험 생략을 판별할 수 없다. JVM 종료 뒤 실제 남은 행도 확인한다.
timeout 30 docker exec "$cid" cqlsh --encoding=utf8 -e 'SELECT JSON board, number, title FROM egov_service.posts' |
    python3 -c '
import json
import sys
import xml.etree.ElementTree as ET

suite = ET.parse(sys.argv[1]).getroot()
if (suite.get("tests") != "2" or any(suite.get(k) != "0" for k in ("errors", "skipped", "failures"))
        or len(suite.findall("testcase")) != 2):
    sys.exit("Cassandra 시험 2건이 모두 통과하지 않았습니다.")
rows = [json.loads(line) for line in sys.stdin if line.lstrip().startswith("{")]
if sorted(rows, key=lambda row: row["board"]) != [
    {"board": "archive", "number": 1, "title": "보관"},
    {"board": "news", "number": 2, "title": "일정"},
]:
    sys.exit("Cassandra에서 조회한 최종 행이 예상과 다릅니다.")
' "$report"
printf 'Cassandra 연동 2건 통과 · cqlsh 잔여 행 2개 대조 완료: %s\n' "${report#"$PWD"/}"
