#!/usr/bin/env bash
set +x
set -euo pipefail
umask 077

cd "$(dirname "$0")/../../.."
if [[ $# != 0 || -z ${JAVA_HOME:-} ]] || ! "$JAVA_HOME/bin/java" -version 2>&1 | grep -q 'version "17\.'; then
    echo 'JAVA_HOME을 JDK 17로 지정하고 bash verification/services/r2dbc/run.sh를 실행하세요.' >&2
    exit 2
fi
revision=617153f5854ed707b93a3783f2b95743035460b1
module=Persistence/org.egovframe.rte.psl.reactive.r2dbc
image=postgres:17.6-alpine@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94
settings=$PWD/verification/web-sample/settings.xml
mkdir -p build/phase9/24
run=$(mktemp -d "$PWD/build/phase9/24/run.XXXXXXXX")
work=$run/work
source_dir=$work/source
reports=$run/r2dbc/target/surefire-reports
child=
cleanup() {
    local status=$?
    trap '' HUP INT TERM
    if [[ -n $child ]]; then
        kill -TERM "$child" 2>/dev/null || :
    fi
    if [[ -s $work/postgres.cid ]]; then
        docker rm -fv "$(<"$work/postgres.cid")" >/dev/null || status=1
    fi
    rm -rf -- "$work"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir -p "$source_dir"

objects=${EGOV_RUNTIME_GIT:-$PWD/build/phase5/runtime/objects.git}
if [[ -z ${EGOV_RUNTIME_GIT:-} && ! -d $objects ]]; then
    objects=$work/objects.git
    git init --bare -q "$objects"
    git -C "$objects" fetch --no-tags --depth=1 https://github.com/eGovFramework/egovframe-runtime.git refs/tags/v5.1.0-Beta-2
    [[ $(git -C "$objects" rev-parse 'FETCH_HEAD^{commit}') == "$revision" ]]
fi
git --no-replace-objects -C "$objects" archive "$revision" LICENSE pom.xml '*/*/pom.xml' \
    Foundation/org.egovframe.rte.fdl.logging/src/main Foundation/org.egovframe.rte.fdl.cmmn/src/main \
    "$module/src/main" | tar -xf - -C "$source_dir"
project=$source_dir/$module
# 원본 시험과 섞지 않고 복사본의 시험 드라이버만 PostgreSQL로 교체한다.
sed 's/R2DBC-H2/R2DBC-PostgreSQL/; s|<groupId>io.r2dbc</groupId>|<groupId>org.postgresql</groupId>|; s|<artifactId>r2dbc-h2</artifactId>|<artifactId>r2dbc-postgresql</artifactId><version>1.0.9.RELEASE</version>|' \
    "$project/pom.xml" > "$work/pom.xml"
mv "$work/pom.xml" "$project/pom.xml"
tests=$project/src/test/java/org/egovframe/backport
mkdir -p "$tests"
cp verification/services/r2dbc/R2dbcServiceTest.java "$tests/"

POSTGRES_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))') \
    docker create --cidfile "$work/postgres.cid" --publish 127.0.0.1::5432 \
    --tmpfs /var/lib/postgresql/data:rw,nosuid,nodev,size=192m --memory=512m \
    -e POSTGRES_PASSWORD "$image" >/dev/null
cid=$(<"$work/postgres.cid")
docker start "$cid" >/dev/null
address=$(docker port "$cid" 5432/tcp)
[[ $address =~ ^127\.0\.0\.1:([0-9]+)$ ]]
port=${BASH_REMATCH[1]}
# initdb 도중 소켓만 여는 임시 서버가 종료되고 TCP 서버가 뜰 때까지 기다린다.
deadline=$((SECONDS + 45))
until docker exec "$cid" pg_isready -q -h 127.0.0.1 -U postgres; do
    if (( SECONDS >= deadline )) || [[ $(docker inspect -f '{{.State.Running}}' "$cid") != true ]]; then
        echo '임시 PostgreSQL이 TCP 연결을 받지 못했습니다.' >&2
        exit 1
    fi
    sleep 1
done

# 관리자는 컨테이너 내부에서만 사용한다. Maven에는 한 테이블만 다루는 계정을 넘긴다.
password=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
EGOV_R2DBC_PASSWORD=$password docker exec -i -e EGOV_R2DBC_PASSWORD "$cid" \
    psql -X -v ON_ERROR_STOP=1 -U postgres <<'SQL'
SHOW server_version;
SET log_min_error_statement = 'panic';
\getenv secret EGOV_R2DBC_PASSWORD
CREATE ROLE egov LOGIN PASSWORD :'secret';
CREATE TABLE posts (id bigint PRIMARY KEY, title text NOT NULL);
GRANT SELECT, INSERT, UPDATE, DELETE ON posts TO egov;
INSERT INTO posts VALUES (1, '원본');
SQL

EGOV_R2DBC_PASSWORD=$password mvn -B -ntp -V -s "$settings" -gs "$settings" \
    -Dmaven.repo.local="${EGOV_MAVEN_REPO:-$work/maven}" -f "$source_dir/pom.xml" \
    -pl "$module" -am -Dtest=R2dbcServiceTest -Dsurefire.failIfNoSpecifiedTests=false \
    -Dr2dbc.port="$port" test &
child=$!
status=0
wait "$child" || status=$?
child=
if [[ -d $project/target/surefire-reports ]]; then
    mkdir -p "$run/r2dbc/target"
    mv "$project/target/surefire-reports" "$reports"
    printf 'Surefire: %s\n' "${reports#"$PWD/"}"
fi
(( status == 0 )) || exit "$status"
# 선행 모듈 때문에 지정 시험 누락을 허용했으므로 실제 두 건의 성공을 별도로 확인한다.
python3 - "$reports/TEST-org.egovframe.backport.R2dbcServiceTest.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET

suite = ET.parse(sys.argv[1]).getroot()
cases = suite.findall('testcase')
if (len(cases) != 2 or {case.get('name') for case in cases} != {'commitCrud', 'rollbackOnDuplicateKey'}
        or any(suite.get(key) != '0' for key in ('errors', 'failures', 'skipped'))):
    sys.exit('R2DBC 시험 두 건의 통과 근거를 확인할 수 없습니다.')
PY
rows=$(docker exec "$cid" psql -XAt -v ON_ERROR_STOP=1 -U postgres -c 'SELECT id, title FROM posts ORDER BY id')
[[ $rows == "1|원본"$'\n'"2|수정한 '한글' 글" ]]
printf 'R2DBC 2건 통과 · psql 최종 행 대조:\n%s\n' "$rows"
