# 4.3.2 동기·리액티브 원본 시험용 MongoDB

[mongodb.sh](mongodb.sh)는 `bash verification/runtime/services/mongodb.sh CONTAINER_NAME NETWORK_HOLDER_ID`로 호출한다. 두 번째 인수는 **이번 시험 전용**으로 `--network none`을 지정해 기동한 컨테이너의 ID다. 원본 시험 JVM도 이 컨테이너에서 실행하거나 같은 네트워크 공간을 공유해야 한다. `localhost:27017`은 이 공간 안에서만 접근한다. 호스트 DB나 기존 서비스에는 연결하지 않는다.

## 단독 준비 확인

저장소 루트에서 Bash, Git, Docker를 사용한다. `build/phase5/runtime/objects.git`에 원본 커밋 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`가 필요하다. 이미지가 없다면 시험 전에 다음 다이제스트로 확보한다.

```bash
docker pull mongo:7@sha256:2e7d41a1f44c2298ee549ab9be485f1e09fc80864b39d55b2a738d7bd8651208
docker pull maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175
```

```bash
bash -eu <<'BASH'
holder=$(docker run -d --rm --pull=never --network none maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175 sleep 120)
name="psl-mongodb-${holder:0:12}"
trap 'docker rm -fv "$name" >/dev/null; docker rm -fv "$holder" >/dev/null' EXIT
bash verification/runtime/services/mongodb.sh "$name" "$holder"
docker inspect -f '{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}} {{json .Mounts}} {{json .HostConfig.Tmpfs}}' "$name"
docker exec "$holder" timeout 3 bash -ec ': >/dev/tcp/localhost/27017'
BASH
```

네트워크는 `container:<ID>`, 공개 포트와 호스트 마운트는 없고 `/data/db`와 `/data/configdb`는 각각 512 MiB, 16 MiB 한도의 `tmpfs`다. 준비 스크립트는 성공하면 서버를 실행 상태로 남긴다. **실패 시에도 호출자가 MongoDB를 먼저, 네트워크 보유 컨테이너를 나중에 제거한다.** 위 예시는 준비와 접속만 확인한 후 즉시 정리한다.

## 익명 쓰기와 사용자 인증

- `psl.data.mongodb`의 `MongoOperationsAnonymousTest`는 인증 없이 `user.person`에 쓰고 컬렉션을 삭제한다. 따라서 `mongod`는 `127.0.0.1`에만 바인딩하고 접근 제어를 강제하지 않는다(`--noauth`). **전용 격리 환경 밖에서 사용할 설정이 아니다.**
- 나머지 동기 시험은 `META-INF/spring/context-data-mongodb.xml`에서, `psl.reactive.mongodb`는 `MongoDbConfiguration`에서 `com` DB의 `com` 계정을 사용한다. 두 설정의 암호는 같다. 스크립트는 원본 `mongo.properties`에서 암호를 읽어 표준 입력으로 전달하고 `com` DB에 `readWrite` 역할로 사용자를 생성한다. 인증은 실제로 수행하지만 권한 제한을 검증하는 시험은 아니다.
- 컨테이너 내부 서버 소켓을 최대 30초 기다린 뒤 `mongosh`에서 최대 30초 동안 TCP로 준비를 확인한다. 익명 쓰기·조회·삭제, 사용자 생성과 인증, `connectionStatus`의 인증 사용자 확인, 인증 후 쓰기·조회·삭제가 모두 성공해야 한다. 확인용 컬렉션은 제거한다. `person`과 `sample` 자료 및 `location`의 `2d` 인덱스는 원본 시험이 직접 만들므로 미리 넣지 않는다.

2026-12-29 KST, macOS arm64에서 MongoDB 7.0.50의 준비, 바인딩, 격리, 확인용 컬렉션 제거를 확인했다. 별도 일회용 환경에서 Temurin 8과 원본 버전의 Java 드라이버 4.11.5로 익명 문서 삽입·건수 확인·컬렉션 삭제, 인증 후 `2d` 인덱스와 근접 조회, 리액티브 컬렉션 삭제·삽입·건수 확인을 수행했다. 이 결과는 Spring·JUnit 원본 시험 8+1건의 통과가 아니다. [기존 시험 판정](../tests43.md)과 HOLD는 유지한다.
