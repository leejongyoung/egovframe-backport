#!/usr/bin/env bash
# 4.3.2 fdl.access 전용. 실패 시에도 컨테이너 정리는 호출자가 맡는다.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $# != 2 || ! $2 =~ ^[0-9a-f]{12,64}$ ]]; then
    echo '사용법: bash verification/runtime/services/mysql.sh CONTAINER_NAME NETWORK_HOLDER_ID' >&2
    exit 2
fi
if [[ $(docker container inspect -f '{{.HostConfig.NetworkMode}} {{.State.Running}}' "$2") != 'none true' ]]; then
    echo '실행 중인 --network none 컨테이너가 필요합니다.' >&2
    exit 2
fi

# 원본 시험용 값만 표준 입력으로 전달한다. 호스트의 DB 설정은 사용하지 않는다.
revision=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
properties=Foundation/org.egovframe.rte.fdl.access/src/test/resources/META-INF/spring/test-jdbc.properties
password=$(git --git-dir=build/phase5/runtime/objects.git show "$revision:$properties" | sed -n 's/^jdbc\.password=//p')
[[ $password =~ ^[[:alnum:]]+$ ]] || { echo '원본 JDBC 시험 설정을 확인하세요.' >&2; exit 2; }

image=mysql:8.0.46@sha256:7dcddc01f13bab2f15cde676d44d01f61fc9f99fe7785e86196dfc07d358ae2b
root_password=$(openssl rand -hex 32)
id=$(MYSQL_ROOT_PASSWORD="$root_password" docker run -d --rm --name "$1" --network "container:$2" \
    --tmpfs /var/lib/mysql:rw,nosuid,nodev,noexec,size=512m \
    -e MYSQL_ROOT_PASSWORD -e MYSQL_ROOT_HOST=localhost "$image" \
    --bind-address=127.0.0.1 --port=3306 --mysqlx=OFF --skip-name-resolve --skip-log-bin)

# 이미지 초기화용 임시 서버도 소켓은 열지만 TCP는 비활성화한다.
docker exec -i "$id" timeout 60 bash -ec '
    export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"
    client=(mysql --protocol=SOCKET -uroot -BN)
    until [[ $("${client[@]}" -e "SELECT @@skip_networking" 2>/dev/null) == 0 ]]; do sleep 1; done
    exec "${client[@]}"
' <<SQL
CREATE DATABASE com;
CREATE USER 'com'@'127.0.0.1' IDENTIFIED BY '$password';
GRANT SELECT ON com.* TO 'com'@'127.0.0.1';
USE com;
CREATE TABLE comvnusermaster (esntl_id VARCHAR(20) PRIMARY KEY, user_se VARCHAR(8), user_id VARCHAR(20));
CREATE TABLE comtnemplyrscrtyestbs (scrty_dtrmn_trget_id VARCHAR(20), author_code VARCHAR(30));
CREATE TABLE comtnroleinfo (role_code VARCHAR(30) PRIMARY KEY, role_ty VARCHAR(8), role_pttrn VARCHAR(200), role_sort INT);
CREATE TABLE comtnauthorrolerelate (role_code VARCHAR(30), author_code VARCHAR(30));
INSERT INTO comvnusermaster VALUES ('U1', 'GNR', 'USER');
INSERT INTO comtnemplyrscrtyestbs VALUES ('U1', 'ROLE_USER');
INSERT INTO comtnroleinfo VALUES ('ZIP_LIST', 'url', '^/sym/ccm/zip/EgovCcmZipList[.]do$', 1);
INSERT INTO comtnauthorrolerelate VALUES ('ZIP_LIST', 'ROLE_USER');
SQL

# 애플리케이션 계정으로 실제 TCP 연결, 권한 조인과 URL 매칭까지 확인한다.
matched=$(docker exec -i "$id" timeout 10 bash -ec '
    IFS= read -r MYSQL_PWD
    export MYSQL_PWD
    exec mysql --protocol=TCP -h127.0.0.1 -P3306 --ssl-mode=REQUIRED -ucom -BN com
' <<SQL
$password
SELECT COUNT(*) FROM comvnusermaster u
JOIN comtnemplyrscrtyestbs a ON u.esntl_id = a.scrty_dtrmn_trget_id
JOIN comtnauthorrolerelate m ON a.author_code = m.author_code
JOIN comtnroleinfo r ON m.role_code = r.role_code
WHERE CONCAT(u.user_se, u.user_id) = 'GNRUSER' AND r.role_ty = 'url'
AND '/sym/ccm/zip/EgovCcmZipList.do' REGEXP r.role_pttrn;
SQL
)
if [[ $matched != 1 ]]; then
    echo 'MySQL 시험용 권한과 URL이 일치하지 않습니다.' >&2
    exit 1
fi
