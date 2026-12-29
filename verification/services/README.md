# 실제 서버와 Boot 연동 시험

[공통 실행기](run.sh)는 실제 서버에 연결하는 저장소 시험 11건과 내장 Tomcat으로 요청을 받는 Boot 시험 3건을 실행한다. **전체 통과 기준은 5개 대상·14건**이다. [Beta-2 원본 시험 및 설정 시험](../runtime/line51.md)이나 공통 회귀 시험에 더하지 않는다.

| 대상 | 서버와 확인 범위 | 시험 클래스 | 건수 | 결과 폴더 번호 |
| --- | --- | --- | ---: | ---: |
| [mongodb](mongodb/README.md) | MongoDB 7 동기·리액티브 CRUD와 중복 키, `mongosh`로 원본 보존 확인 | `MongoServiceTest` | 4 | 21 |
| [redis](redis/README.md) | Redis 7 조건부 쓰기·목록·타입 오류, `redis-cli`로 양방향 대조와 빈 DB 확인 | `RedisServiceTest` | 3 | 22 |
| [cassandra](cassandra/README.md) | Cassandra 4.1 복합 키와 파티션 경계, `cqlsh`로 잔여 행 확인 | `CassandraServiceTest` | 2 | 23 |
| [r2dbc](r2dbc/run.sh) | PostgreSQL 17 리액티브 CRUD 커밋과 중복 키 롤백, `psql`로 최종 행 확인 | `R2dbcServiceTest` | 2 | 24 |
| [boot](boot/README.md) | Spring Boot 3.5.16 열 이름 변환 API의 실제 HTTP 응답과 요청 ID | `boot.BootSampleTest` | 3 | 26 |

**2026-12-29 KST 실측:** macOS arm64, JDK 17, Maven 3.9.16 전용 캐시와 로컬 Git 객체를 사용해 아래 `all`을 한 번 실행했다. MongoDB 7.0.50, Redis 7.4.12, Cassandra 4.1.12, PostgreSQL 17.6 및 Boot 3.5.16에서 **14/14 통과**했다. 별도로 실행한 개별 대상과 중복 합산하지 않는다.

## 로컬 실행

저장소 루트에서 Bash, Python 3.12, [JDK 17](../jdks.md), Maven 3.9.16을 사용한다. [Maven 설정](../web-sample/settings.xml)은 Central과 센터 Maven을 HTTPS로 조회한다. `boot`만 실행하면 별도 DB·Docker·실행환경 Git 저장소가 필요 없다.

```bash
export JAVA_HOME=$(python3 -m tools.jdks --home 17)
bash verification/services/run.sh boot
```

저장소 시험에는 Git, tar와 로컬 Docker 엔진이 필요하다. MongoDB는 `shasum`과 로컬 `mongo:7` 이미지가 필요하며 실행기가 태그를 갱신하지 않는다. Redis는 작업 폴더의 임시 설정 파일을 읽기 전용으로 연결한다. Cassandra는 `timeout`과 컨테이너용 CPU 2개·메모리 1,536 MiB가 필요하다. Redis·Cassandra·PostgreSQL은 각 실행기에 고정한 다이제스트의 이미지가 없으면 내려받는다.

```bash
# mongo:7이 로컬에 없을 때만 준비한다.
docker image inspect mongo:7 >/dev/null 2>&1 || docker pull mongo:7
bash verification/services/run.sh all

# 일부만 다시 확인할 때
bash verification/services/run.sh redis r2dbc
```

- `all` 하나 또는 표에 있는 대상 이름을 공백으로 구분해 지정한다. 인수 누락·중복·미등록 이름·`all`과 개별 이름의 혼용은 실행 전 종료 코드 2로 거부한다. 로컬에서는 지정 순서대로 실행하고 첫 실패에서 멈춘다. 저장소별로 컨테이너를 새로 만들고 `127.0.0.1`의 임의 포트만 연다. 외부 서버 주소나 운영 계정은 받지 않는다.
- **소스:** 저장소 시험은 `EGOV_RUNTIME_GIT` 또는 `build/phase5/runtime/objects.git`의 [공식 Beta-2 커밋 `617153f5854ed707b93a3783f2b95743035460b1`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)을 사용한다. 미지정이고 기본 경로가 없으면 공식 태그를 임시 Git 저장소에 받아 커밋을 대조한다. Boot는 이 소스 대신 센터의 `5.1.0` 의존성을 사용한다.
- **캐시:** 공통 실행기의 기본 Maven 저장소는 `build/phase9/36/repo`다. `EGOV_MAVEN_REPO`로 쓰기 가능한 전용 캐시 경로를 지정할 수 있다. 보관용 캐시 원본을 지정하지 않는다. 빈 캐시에서는 의존성과 플러그인을 새로 받는다.
- **판독:** 자식 실행기가 서버 대조와 종료 처리를 마치고 성공해야 한다. 이어서 이번에 생성된 `build/phase9/번호/run.*/대상/target/surefire-reports/TEST-org.egovframe.backport.시험클래스.xml` 한 개의 클래스·건수와 실패·오류·건너뜀 각 0건을 대조한다. 같은 대상의 동시 실행으로 새 폴더를 특정하지 못하면 실패한다. 실패 시 표시하는 `build/phase9/36/run.*/대상.log`는 로컬 진단용이다. 소스·캐시·로그·원본 XML·JAR은 제출하지 않는다.

## 수동 Linux 검증과 웹 게시판의 차이

[Service integration](../../.github/workflows/services.yml)은 `workflow_dispatch` 전용이다. `ubuntu-24.04`에서 대상마다 별도 러너와 빈 Maven 저장소를 사용한다. 한 작업이 실패해도 나머지는 실행한다. MongoDB 작업은 [로컬 관측 이미지](mongodb/README.md)의 다이제스트로 받아 `mongo:7`을 지정한다. 작업 요약에는 공통 실행기의 집계와 상대 경로만 남기며 원본 결과는 업로드하지 않는다. **워크플로 정의나 로컬 통과는 GitHub 실행 성공의 근거가 아니다.**

이 행렬은 macOS Homebrew의 PostgreSQL·MariaDB를 기동하는 [게시판 서버 DB 시험](../database/README.md#웹-게시판에서-서버-db-검증)을 대체하지 않는다. 그 시험은 `verification/database/<엔진>/web.sh`로 임시 서버를 띄우고 Chrome → Tomcat 10.1 → 5.1 개발본 WAR → MyBatis의 글 변경 이력을 대조한다. 여기서의 `r2dbc`는 WAR나 브라우저 없이 PostgreSQL을 직접 사용하며, `boot`는 게시판이 아닌 별도 JSON API다.
