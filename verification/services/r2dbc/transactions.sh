#!/usr/bin/env bash
set +x
set -euo pipefail
umask 077

if (( $# != 0 )); then
    echo '사용법: bash verification/services/r2dbc/transactions.sh' >&2
    exit 2
fi
if [[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') != unix://* ]]; then
    echo '로컬 Unix 소켓을 쓰는 Docker 엔진이 필요합니다.' >&2
    exit 2
fi
cd "$(dirname "$0")/../../.."
revision=617153f5854ed707b93a3783f2b95743035460b1
module=Persistence/org.egovframe.rte.psl.reactive.r2dbc
postgres=postgres:17.6-alpine@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94
maven=maven:3.9.16-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584
objects=${EGOV_RUNTIME_GIT:-$PWD/build/phase5/runtime/objects.git}
repo=$(cd "${EGOV_MAVEN_REPO:-build/phase9/24/maven}" && pwd -P)
mkdir -p build/phase10/15
work=$(mktemp -d "$PWD/build/phase10/15/run.XXXXXXXX")
cleanup() {
    local status=$? file
    trap '' HUP INT TERM
    for file in "$work/maven.cid" "$work/postgres.cid"; do
        if [[ -s $file ]]; then
            docker rm -fv "$(<"$file")" >/dev/null || status=1
        fi
    done
    rm -rf -- "$work"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

source_dir=$work/source
project=$source_dir/$module
mkdir "$source_dir"
git --no-replace-objects -C "$objects" archive "$revision" LICENSE pom.xml '*/*/pom.xml' \
    Foundation/org.egovframe.rte.fdl.logging/src/main Foundation/org.egovframe.rte.fdl.cmmn/src/main \
    "$module/src/main" | tar -xf - -C "$source_dir"
sed 's/R2DBC-H2/R2DBC-PostgreSQL/; s|<groupId>io.r2dbc</groupId>|<groupId>org.postgresql</groupId>|; s|<artifactId>r2dbc-h2</artifactId>|<artifactId>r2dbc-postgresql</artifactId><version>1.0.9.RELEASE</version>|' \
    "$project/pom.xml" > "$work/pom.xml"
mv "$work/pom.xml" "$project/pom.xml"
tests=$project/src/test/java/org/egovframe/backport
mkdir -p "$tests"
cp verification/services/r2dbc/R2dbcTransactionTest.java "$tests/"
cp verification/web-sample/settings.xml "$source_dir/"

# 외부 인터페이스 없는 공간에 서버를 올리고 시험 JVM만 이 공간을 공유한다.
POSTGRES_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))') \
    docker run -d --pull=never --cidfile "$work/postgres.cid" --network none --hostname localhost --memory=512m \
    --tmpfs /var/lib/postgresql/data:rw,nosuid,nodev,size=192m -e POSTGRES_PASSWORD \
    "$postgres" -c listen_addresses=127.0.0.1 -c statement_timeout=5000 -c lock_timeout=2000 >/dev/null
cid=$(<"$work/postgres.cid")
deadline=$((SECONDS + 30))
until docker exec "$cid" pg_isready -q -h 127.0.0.1 -U postgres; do
    if (( SECONDS >= deadline )) || [[ $(docker inspect -f '{{.State.Running}}' "$cid") != true ]]; then
        echo '임시 PostgreSQL이 TCP 연결을 받지 못했습니다.' >&2
        exit 1
    fi
    sleep 1
done
password=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
EGOV_R2DBC_PASSWORD=$password docker exec -i -e EGOV_R2DBC_PASSWORD "$cid" \
    psql -Xq -v ON_ERROR_STOP=1 -U postgres <<'SQL'
SHOW server_version;
SET log_min_error_statement = 'panic';
\getenv secret EGOV_R2DBC_PASSWORD
CREATE ROLE egov LOGIN PASSWORD :'secret';
CREATE TABLE posts (id bigint PRIMARY KEY, title text NOT NULL CHECK (char_length(title) > 0));
GRANT SELECT, INSERT, UPDATE, DELETE ON posts TO egov;
INSERT INTO posts VALUES (20, '수정 전'), (21, '삭제 전');
SQL

EGOV_R2DBC_PASSWORD=$password docker run --pull=never --cidfile "$work/maven.cid" \
    --network "container:$cid" --memory=1536m --cpus=2 --read-only --tmpfs /tmp:rw,exec,nosuid,nodev,mode=1777 \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e MAVEN_OPTS=-Duser.home=/tmp -e EGOV_R2DBC_PASSWORD \
    --mount "type=bind,src=$repo,dst=/maven,readonly" --mount "type=bind,src=$source_dir,dst=/source" \
    -w /source --entrypoint mvn "$maven" -B -ntp -o -V -s settings.xml -gs settings.xml \
    -Dmaven.repo.local=/maven -pl "$module" -am -Dtest=R2dbcTransactionTest \
    -Dsurefire.failIfNoSpecifiedTests=false test

python3 - "$project/target/surefire-reports/TEST-org.egovframe.backport.R2dbcTransactionTest.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET

suite = ET.parse(sys.argv[1]).getroot()
cases = suite.findall('testcase')
expected = {
    'commitAcrossRepositoryConstructors',
    'applicationErrorRestoresUpdateDeleteAndInsert',
    'constraintFailureRollsBackAndAllowsNextTransaction',
    'nestedRollbackPreservesOuterWrites',
    'independentCommitSurvivesOuterRollback',
}
if (len(cases) != len(expected) or {case.get('name') for case in cases} != expected
        or any(suite.get(key) != '0' for key in ('errors', 'failures', 'skipped'))):
    sys.exit('R2DBC 트랜잭션 시험 5건의 통과 근거를 확인할 수 없습니다.')
PY
rows=$(docker exec "$cid" psql -XAt -v ON_ERROR_STOP=1 -U postgres -c 'SELECT id, title FROM posts ORDER BY id')
expected='10|제목:수정한 글
20|수정 전
21|삭제 전
30|다시 저장
40|저장점 전
41|저장점 후
51|독립 글'
if [[ $rows != "$expected" ]]; then
    printf 'psql 최종 행 불일치:\n%s\n' "$rows" >&2
    exit 1
fi
printf 'R2DBC 트랜잭션 5건 통과 · psql 최종 행 대조:\n%s\n' "$rows"
