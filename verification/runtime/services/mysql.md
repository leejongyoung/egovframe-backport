# 4.3.2 `fdl.access`용 격리 MySQL

[mysql.sh](mysql.sh)는 `bash verification/runtime/services/mysql.sh CONTAINER_NAME NETWORK_HOLDER_ID`로 호출한다. 두 번째 인수는 **이번 시험만을 위해** `--network none`으로 기동한 컨테이너의 ID다. MySQL은 그 컨테이너와 네트워크 공간만 공유한다. 시험 JVM도 같은 공간에서 실행해야 한다. 호스트에서 `127.0.0.1:3306`으로 접속하는 절차가 아니다.

## 단독 준비 확인

저장소 루트에서 Bash, Git, OpenSSL, Docker를 사용한다. `build/phase5/runtime/objects.git`에 원본 커밋 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`가 필요하다. 이미지 확보는 시험과 분리한다. 아래 두 이미지는 로컬 확인에 사용한 다이제스트로 고정했다.

```bash
docker pull mysql:8.0.46@sha256:7dcddc01f13bab2f15cde676d44d01f61fc9f99fe7785e86196dfc07d358ae2b
docker pull maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175
```

```bash
bash -eu <<'BASH'
holder=$(docker run -d --rm --network none maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175 sleep 120)
name="access-mysql-${holder:0:12}"
trap 'docker rm -fv "$name" "$holder" >/dev/null' EXIT
bash verification/runtime/services/mysql.sh "$name" "$holder"
docker inspect -f '{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}} {{json .Mounts}} {{json .HostConfig.Tmpfs}}' "$name"
BASH
```

`container:<ID>`, 공개 포트 없음, 호스트 마운트 없음, `/var/lib/mysql`은 512 MiB 한도의 `tmpfs`인지 본다. 서버는 `127.0.0.1:3306`에만 바인딩하고 X 프로토콜은 끈다. 준비 성공 후에도 서버는 실행 중이다. **호출자가 실패 경로를 포함해 MySQL을 먼저, 네트워크 보유 컨테이너를 나중에 제거한다.** 예시는 준비 상태만 확인한 뒤 둘 다 제거한다.

## 원본 시험과의 대응

- `Foundation/org.egovframe.rte.fdl.access/src/test/resources/META-INF/spring/test-jdbc.properties`에서 시험 암호를 읽는다. 관리자 암호는 매번 새로 만든다. `com` 계정은 `127.0.0.1`에서 `com` 데이터베이스 조회만 허용한다. 원본, JDBC URL, 시스템 설정은 바꾸지 않는다.
- `context-access.xml`의 두 SQL에 필요한 열과 행만 만든다. `comvnusermaster`의 `GNR`과 `USER`를 결합해 세션 사용자 `GNRUSER`를 만들고 `comtnemplyrscrtyestbs`에서 `ROLE_USER`를 연결한다. `comtnauthorrolerelate`와 `comtnroleinfo`는 이 권한에 `/sym/ccm/zip/EgovCcmZipList.do` 한 경로만 매칭하는 정규식을 연결한다. 운영 스키마나 사용자 자료는 사용하지 않는다.
- 초기화용 임시 서버가 아닌 TCP 활성 서버를 기다리고 스키마를 준비하는 데 최대 60초, 시험 계정으로 TCP/TLS 접속 후 권한과 URL 조인 결과가 정확히 한 건인지 확인하는 데 최대 10초를 둔다. 실패하면 0이 아닌 코드로 종료한다.
- 별도 격리 확인에서 MySQL 8.0.46과 Temurin 8, Connector/J 8.4.0으로 원본 XML의 두 SQL을 실행하고 Java에서 사용자·권한·경로 일치를 확인했다. 이 확인은 `log4jdbc`를 거치지 않은 직접 연결이다. 준비 성공이나 직접 접속 결과를 Spring·JUnit의 `EgovAccessConfigTest` 통과로 세지 않는다. 실제 판정은 [시험 결과](../tests43.md)를 따른다. 기존 원본 빌드 판정과 HOLD는 유지한다.
