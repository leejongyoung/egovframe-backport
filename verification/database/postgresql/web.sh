#!/bin/bash
set +x
set -euo pipefail

extended=false
if [[ ${1-} == --extended ]]; then
    extended=true
    shift
fi
if (( $# == 0 || EUID == 0 )); then
    echo '일반 사용자로 실행하세요: bash verification/database/postgresql/web.sh [--extended] 명령 [인자 ...]' >&2
    exit 2
fi

WEB_DB_JAR=$HOME/.m2/repository/org/postgresql/postgresql/42.7.15/postgresql-42.7.15.jar
if [[ ! -r $WEB_DB_JAR ]]; then
    echo 'PostgreSQL JDBC 42.7.15가 없습니다. postgresql/README.md의 line51,postgresql 명령을 먼저 실행하세요.' >&2
    exit 2
fi
digest=$(shasum -a 256 "$WEB_DB_JAR")
if [[ ${digest%% *} != 9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881 ]]; then
    echo 'postgresql-42.7.15.jar SHA-256 불일치' >&2
    exit 2
fi

dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$dir/run.sh"
export WEB_DB_JAR WEB_DB_DRIVER=org.postgresql.Driver
export WEB_DB_URL="$EGOV_DB_URL" WEB_DB_USER="$EGOV_DB_USER" WEB_DB_PASSWORD="$EGOV_DB_PASSWORD"

psql=("$bin/psql" -X -q -w -v ON_ERROR_STOP=1)
"${psql[@]}" -f "$dir/web.sql"
run_command "$@"

if [[ $extended == true ]]; then
    "${psql[@]}" -c 'BEGIN; CALL probe_sample(); ROLLBACK;'
fi

# Tomcat과 시험 트랜잭션 양쪽과 다른 연결에서 커밋된 이력을 확인한다.
ids=$("${psql[@]}" -Atc "SELECT verified_sample($extended)")
if [[ -z $ids ]]; then
    echo 'PostgreSQL: 게시글 변경 이력 또는 최종 상태 불일치' >&2
    exit 1
fi
echo "PostgreSQL: $ids 등록 → 수정 → 삭제 및 최종 상태 확인"
if [[ $extended == true ]]; then
    echo 'PostgreSQL: 다음 채번 22, 한글 UTF-8 경계값·중복 키(23505)·길이 초과(22001)·롤백 확인'
fi
