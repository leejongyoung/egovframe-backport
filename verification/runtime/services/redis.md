# 4.3.2 `psl.reactive.redis`용 격리 Redis

[redis.sh](redis.sh)는 `bash verification/runtime/services/redis.sh CONTAINER_NAME NETWORK_HOLDER_ID`로 호출한다. 두 번째 인수는 이번 시험만을 위해 `--network none`으로 시작한 컨테이너의 ID다. 준비에 성공하면 Redis를 실행 상태로 둔다. 원본 시험 JVM도 같은 네트워크 공간에서 실행해야 `localhost:6379`에 연결된다. 호스트 포트나 호스트 디렉터리는 공유하지 않는다. **준비 실패·시험 중단을 포함해 호출자가 Redis를 먼저, 네트워크 보유 컨테이너를 나중에 제거한다.**

## 단독 준비 확인

저장소 루트에서 Bash, Git, Docker를 사용한다. `build/phase5/runtime/objects.git`에 원본 커밋 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`가 있어야 한다. 시험 전에 이미지를 확보한다.

```bash
docker pull redis:7-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe
```

아래 예시는 같은 이미지에서 `sleep`으로 격리 공간을 유지하고, 준비 직후 인증 없이 접속하면 거부되는지 확인한 뒤 두 컨테이너를 제거한다.

```bash
bash -eu <<'BASH'
image=redis:7-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe
holder=$(docker run -d --rm --network none --tmpfs /data "$image" sleep 120)
name="reactive-redis-${holder:0:12}"
trap 'docker rm -fv "$name" >/dev/null; docker rm -fv "$holder" >/dev/null' EXIT
bash verification/runtime/services/redis.sh "$name" "$holder"
docker inspect -f '{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}} {{json .Mounts}} {{json .HostConfig.Tmpfs}}' "$name"
docker exec "$holder" timeout 3 redis-cli -h localhost -p 6379 PING | grep '^NOAUTH '
BASH
```

네트워크는 `container:<ID>`, 포트 매핑과 외부 마운트는 비어 있고 `/data`는 16 MiB 한도의 `tmpfs`여야 한다. Redis는 스냅샷과 AOF를 쓰지 않는다.

## 원본 시험과의 대응

- `Persistence/org.egovframe.rte.psl.reactive.redis`의 시험 설정 `RedisConfiguration.java`에서 Git으로 원본 시험 암호를 읽어 `docker exec`의 표준 입력으로만 전달한다. 처음에는 컨테이너 내부 유닉스 소켓만 열고 `requirepass` 설정 후 루프백(`127.0.0.1`, 지원 시 `::1`)에만 TCP 6379를 연다.
- `RedisTest.crudTest`는 `SampleRepository.insertSample`에서 `sample` 목록에 한 건을 넣고 `hasElement()` 결과가 참인지 검사한다. 스키마나 사전 데이터는 필요 없다. 준비 스크립트는 인증한 TCP 연결로 `PING`, 별도 키의 `LPUSH`·`LPOP`, `DBSIZE` 0을 확인한다. 소켓 대기부터 빈 DB 확인까지 15초를 넘기거나 응답이 다르면 실패한다.
- 2026-12-29 격리 확인에서 Redis 7.4.12로 준비를 마쳤다. 네트워크 보유 컨테이너에서도 `localhost`로 인증 없는 요청의 거부와 인증 후 `sample` 목록 쓰기·꺼내기 및 빈 DB를 확인했다. 이는 Spring·JUnit 실행 결과가 아니다. [원본 시험 판정](../tests43.md)과 HOLD는 바꾸지 않는다.
