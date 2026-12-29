# R2DBC 트랜잭션 검증

[기존 시험](run.sh)은 CRUD 커밋과 중복 키 롤백 2건으로 [서비스 공통 집계](../README.md)에 포함된다. 아래 [추가 시험](transactions.sh)은 PostgreSQL에서 트랜잭션 경계와 두 저장소 생성자의 호환성을 확인하는 **별도 5건**이다. 기존 집계에는 더하지 않는다.

## 실행

저장소 루트에서 인수 없이 실행한다.

```bash
bash verification/services/r2dbc/transactions.sh
```

Bash, Git, tar, Python 3.12와 로컬 Unix 소켓을 사용하는 Docker 엔진이 필요하다. 다음 입력은 미리 준비해야 하며 실행기가 내려받지 않는다.

- `EGOV_RUNTIME_GIT`(기본 `build/phase5/runtime/objects.git`): 실행환경 Beta-2 커밋 `617153f5854ed707b93a3783f2b95743035460b1`이 있는 Git 저장소. 임시 복사본에서만 H2 시험 의존성을 `org.postgresql:r2dbc-postgresql:1.0.9.RELEASE`로 교체한다.
- `EGOV_MAVEN_REPO`(기본 `build/phase9/24/maven`): 기존 R2DBC 시험용 의존성과 플러그인을 갖춘 Maven 저장소. 읽기 전용으로 연결하고 Maven을 오프라인으로 실행한다.
- `postgres:17.6-alpine@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`와 `maven:3.9.16-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584` 로컬 이미지.

PostgreSQL은 `--network none` 컨테이너의 `tmpfs`에서 시작한다. 시험 JVM은 그 네트워크 공간의 `127.0.0.1:5432`로만 접속한다. 호스트에 포트를 열거나 기존 DB를 사용하지 않는다. 시험 계정은 `posts` 테이블에만 조회·등록·수정·삭제 권한을 갖는다. 종료 시 두 컨테이너와 `build/phase10/15/run.*`의 해당 작업 폴더를 제거한다.

## 통과 기준

[R2dbcTransactionTest](R2dbcTransactionTest.java)는 시험별로 다른 키를 사용하고 트랜잭션이 끝난 뒤 다시 조회한다.

| 시험 | 확인할 결과 |
| --- | --- |
| 두 생성자 간 커밋 | `DatabaseClient`·방언·변환기로 조립한 저장소가 쓴 값 타입을 기존 연결 팩토리 생성자의 저장소에서 문자열로 읽는다. 반대 방향의 수정도 같은 트랜잭션에서 조회하고 커밋한다. |
| 애플리케이션 오류 | 수정·삭제·등록이 반영된 중간 상태를 읽은 뒤 발생한 오류가 그대로 전달되고 세 변경이 모두 취소된다. |
| DB 제약 위반 | 빈 제목은 `DataIntegrityViolationException`과 SQLSTATE `23514`로 거절된다. 먼저 등록한 글도 취소되어 다음 트랜잭션에서 같은 키를 다시 쓸 수 있다. |
| `NESTED` | 내부 수정만 저장점으로 되돌리고 외부에서 저장점 전후에 등록한 두 글은 남긴다. |
| `REQUIRES_NEW` | 독립 트랜잭션에서는 외부의 미커밋 글이 보이지 않는다. 외부를 롤백해도 독립 커밋한 글은 남는다. |

Maven 성공만으로 통과하지 않는다. Surefire XML에서 지정한 5개 시험의 실행과 실패·오류·건너뜀 각 0건을 확인한 뒤, `psql`로 전체 테이블의 키와 제목을 대조한다. **2026-12-29 KST 실측:** Linux arm64 컨테이너, JDK 17.0.20.1, Maven 3.9.16, PostgreSQL 17.6에서 **5/5 통과**했고 최종 7행(키 `10, 20, 21, 30, 40, 41, 51`)이 일치했다. Boot 애플리케이션 기동이나 다른 DB 드라이버의 호환성은 이 결과에 포함하지 않는다.
