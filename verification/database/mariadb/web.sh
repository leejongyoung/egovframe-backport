#!/bin/bash
set -euo pipefail
mode=--web
if [[ ${1-} == --extended ]]; then
    mode=--web-extended
    shift
fi
if (( $# == 0 )); then
    echo '사용법: bash verification/database/mariadb/web.sh [--extended] 명령 [인자 ...]' >&2
    exit 2
fi

jar="$HOME/.m2/repository/org/mariadb/jdbc/mariadb-java-client/3.5.11/mariadb-java-client-3.5.11.jar"
if [[ $jar != /* || ! -f $jar || ! -r $jar ]]; then
    echo '기본 Maven 저장소에 MariaDB Connector/J 3.5.11을 준비하세요.' >&2
    exit 2
fi
export WEB_DB_DRIVER=org.mariadb.jdbc.Driver WEB_DB_JAR="$jar"
exec bash "$(dirname "$0")/run.sh" "$mode" "$@"
