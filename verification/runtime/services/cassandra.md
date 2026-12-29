# 4.3.2 `psl.reactive.cassandra`용 격리 Cassandra

[cassandra.sh](cassandra.sh)는 `bash verification/runtime/services/cassandra.sh CONTAINER_NAME NETWORK_HOLDER_ID`로 호출한다. 두 번째 인수는 **이번 시험만을 위해** `--network none`으로 시작한 컨테이너의 ID다. Cassandra와 시험 JVM은 이 컨테이너의 루프백을 공유한다. 호스트나 기존 DB에 접속하지 않는다.

## 단독 준비 확인

저장소 루트에서 Bash, Git, OpenSSL, Docker를 사용한다. `build/phase5/runtime/objects.git`에 4.3.2 원본 커밋 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`가 필요하다. 이미지가 없다면 시험 전에 별도로 확보한다.

```bash
docker pull cassandra:4.1@sha256:14f47a2ca3accdf9732342c5da22b53ca083830fcb56b6f5a5ceaec49453b789
docker pull maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175
```

```bash
bash -eu <<'BASH'
holder=$(docker run -d --rm --network none maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175 sleep 180)
name="reactive-cassandra-${holder:0:12}"
trap 'docker rm -fv "$name" >/dev/null; docker rm -fv "$holder" >/dev/null' EXIT
bash verification/runtime/services/cassandra.sh "$name" "$holder"
docker inspect -f '{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}} {{json .Mounts}} {{json .HostConfig.Tmpfs}}' "$name"
docker exec "$name" ss -lnt
docker exec "$holder" timeout 4 bash -ec 'exec 3<>/dev/tcp/localhost/9042'
BASH
```

`container:<ID>`, 공개 포트와 호스트 마운트 없음, `/var/lib/cassandra`는 512 MiB 한도의 `tmpfs`, 수신 주소는 모두 `127.0.0.1`인지 확인한다. 노드는 CPU 2개·메모리 1,536 MiB·힙 512 MiB로 제한한다. 외부 이름 해석 없이 기동하도록 Cassandra JVM 전용 파일에서만 자신의 호스트 이름을 루프백으로 지정한다. 준비가 끝나도 서버는 실행 중이다. **실패 시에도 호출자가 Cassandra를 먼저 제거하고 네트워크 보유 컨테이너를 나중에 제거한다.** 위 예시는 준비 상태를 확인한 뒤 둘 다 제거한다.

## 원본 시험과의 대응

- `Persistence/org.egovframe.rte.psl.reactive.cassandra`의 `CassandraConfiguration.java`에서 원본 시험 암호를 읽어 표준 입력으로 전달한다. `PasswordAuthenticator`와 `CassandraAuthorizer`를 사용하고 기본 관리자 암호는 실행마다 새 값으로 교체한다. `com` 역할에는 `com.sample`의 `SELECT`, `MODIFY`만 부여한다.
- `localhost:9042`, `datacenter1` 단일 노드에 복제 수 1인 `com` 키스페이스를 만든다. `Sample.java`의 `id`는 파티션 키, `sample_id`는 클러스터링 키다. 두 키와 `name`, `description`, `use_yn`, `reg_user` 모두 `text`다. `CassandraTest.crudTest`가 직접 삽입하므로 초기 행은 없다.
- `docker exec`에서 관리자 인증 질의가 성공할 때까지 기다리고 스키마와 역할을 만든다. 시험 계정으로 다시 접속해 데이터센터와 여섯 열 조회, 빈 테이블을 확인한다. 전체 준비 질의의 제한은 120초이고 종료 유예는 5초다. 오류나 시간 초과 시 0이 아닌 코드로 종료한다.
- 2026-12-29 KST에 Cassandra 4.1.12에서 위 격리와 연결을 확인했다. 별도로 같은 일회용 서버에서 `com`으로 `cqlsh`를 사용해 원본과 같은 샘플 한 건을 삽입하고 복합 키 `part01`·`SAMPLE-00001`로 여섯 값을 대조했다. 이 확인은 Spring·JUnit 시험 통과가 아니며 [원본 시험 판정](../tests43.md), [5.1.0-Beta-2 별도 시험](../../services/cassandra/README.md), HOLD를 변경하지 않는다.
