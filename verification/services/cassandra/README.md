# Cassandra 4.1 · 실행환경 5.1.0-Beta-2 리액티브 저장소 연동

2026-12-29 KST에 macOS arm64, Temurin 17.0.21.1, Maven 3.9.16과 로컬 Cassandra **4.1.12**에서 [연동 시험](CassandraServiceTest.java) **2건이 통과**했다. 실패·오류·건너뜀은 모두 0건이다. [기본 빌드와 세션 설정 시험](../../runtime/line51.md)과는 별도 결과다. 원본에서 생략한 시험을 그대로 실행한 것이 아니다.

| 검증 | 확인 방법 |
| --- | --- |
| 등록·조회·수정·삭제 | `notice`의 1번 글을 등록한 뒤 같은 복합 키로 다시 조회해 `첫 공지`를 읽는다. 수정 후 `수정된 공지`가 읽히고 삭제 후에는 값 없이 완료되는지 확인한다. 쓰기 메서드의 반환값을 조회 결과로 쓰지 않는다. |
| 복합 키와 파티션 경계 | `news`에 2번·1번 순으로 등록하고 `archive`에도 1번을 등록한다. `news`만 조회해 1번·2번 순서를 확인한다. `news`의 1번만 지우고 건수 1, 같은 게시판의 2번과 다른 게시판의 1번 내용을 대조한다. |
| 서버에서 독립 확인 | JVM 종료 후 컨테이너 안에서 `cqlsh`로 전체 행을 JSON으로 읽는다. `archive/1`의 `보관`, `news/2`의 `일정` 두 행만 남아야 한다. JUnit 건수에 더하지 않는다. |

## 실행

저장소 루트에서 Bash, Git, tar, `timeout`, Python 3.12, JDK 17, Maven 3.9.16과 로컬 Docker 엔진을 사용한다.

```bash
export JAVA_HOME=$(python3 -m tools.jdks --home 17)
bash verification/services/cassandra/run.sh
```

- [실행기](run.sh)는 `EGOV_RUNTIME_GIT` 또는 `build/phase5/runtime/objects.git`에서 [Beta-2 커밋 `617153f5`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)를 읽는다. 미지정이고 기본 경로도 없으면 공식 태그를 받아 커밋을 대조한다. 매번 새 경로에 POM과 logging·Cassandra의 제품 소스만 풀고, Cassandra POM 복사본에서 시험 생략을 해제하고 결과 경로를 지정한다. `-pl :egovframe-rte-psl-reactive-cassandra -am`으로 루트와 두 모듈만 선택한다. Maven 버전 `5.1.0`이 센터 배포 JAR의 빌드 출처를 입증하지는 않는다.
- Maven은 [공통 설정](../../web-sample/settings.xml)과 임시 저장소를 사용한다. `EGOV_MAVEN_REPO`로 쓰기 가능한 전용 캐시를 지정할 수 있다. 관측 시 `build/phase8/05/repo`의 복사본에 `MAVEN_ARGS=-o`를 적용했다. 빈 캐시에서의 다운로드는 확인하지 않았다.
- 이미지 `cassandra:4.1@sha256:14f47a2ca3accdf9732342c5da22b53ca083830fcb56b6f5a5ceaec49453b789`가 없으면 Docker가 내려받는다. 2 CPU·메모리 1,536 MiB·힙 512 MiB로 제한하고 컨테이너의 9042를 `127.0.0.1`의 임의 포트에만 연결한다. `cqlsh` 응답을 최대 120초 기다리고 전용 키스페이스와 테이블을 만든다. `EgovCassandraConfiguration`으로 실제 세션을 열고 `EgovCassandraRepository`의 여섯 메서드를 `StepVerifier`로 검증한다. 단일 노드·인증 없음 조건이며 복제, 인증, 재시작 후 내구성은 확인하지 않았다.
- `build/phase9/23/run.*/cassandra/target/surefire-reports/TEST-org.egovframe.backport.CassandraServiceTest.xml`과 **실행기 종료 코드 0**을 함께 확인한다. XML이 없거나 건수가 다르거나 서버 대조가 실패하면 통과가 아니다. 종료 시 컨테이너와 익명 볼륨, 임시 소스와 임시 Maven 저장소를 삭제한다. 별도 지정한 캐시와 시험 보고서는 남기고 제출하지 않는다.
