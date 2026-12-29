# 임시 PostgreSQL 17로 Spring JDBC와 웹 게시판 검증

2026-12-29 기준. 저장소 루트에서 일반 사용자로 실행한다. 트랜잭션 확장은 로컬 Docker만 쓰고, Spring JDBC와 웹 게시판은 [Homebrew `postgresql@17`](https://formulae.brew.sh/formula/postgresql@17), Bash, Python 3 표준 라이브러리와 [공통 실행 조건](../README.md)이 필요하다. `brew services`는 시작하지 않는다.

## 트랜잭션 확장: 게시판 SQL 5건

```sh
bash verification/database/postgresql/transactions.sh
```

[실행기](transactions.sh)는 [R2DBC 시험](../../services/r2dbc/run.sh)과 같은 `postgres:17.6-alpine@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` 이미지가 로컬에 있어야 한다. 이미지를 내려받지 않는다. 외부 네트워크와 TCP 수신을 끄고 컨테이너의 `tmpfs`에 새 UTF-8 클러스터를 만든다. 호스트 디렉터리나 포트는 연결하지 않는다. 초기화 후 전용 DB 소유자 권한으로 내부 Unix 소켓만 사용한다. 종료 시 컨테이너와 데이터를 삭제한다.

[게시판 스키마와 이력 트리거](web.sql)를 그대로 불러온 뒤 [시험 SQL](transactions.sql)을 실행한다. 별도 연결의 종료 코드와 조회값을 함께 확인한다. 기준은 다음 5건과 실행기 종료 코드 0이다.

1. 한글 필드의 최대 길이, 중복 키(`23505`)와 길이 초과(`22001`)를 확인하고 초기 글 삭제와 채번 변경까지 `ROLLBACK`한다. 새 연결에 초기 글 한 건, 다음 번호 2만 남고 이력은 비어야 한다.
2. 채번과 등록을 커밋하기 전 다른 연결의 일반 조회는 이전 상태를 읽고, 같은 채번 행의 `FOR UPDATE NOWAIT`는 `55P03`으로 거부돼야 한다.
3. [원본 매퍼](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml)의 제목 검색식 `LIKE '%' || 검색어 || '%'`, 번호 내림차순과 `LIMIT`·`OFFSET`을 준비된 SQL로 실행한다. 제목이 다른 글을 제외하고 두 페이지의 ID를 대조한다.
4. [저장점](https://www.postgresql.org/docs/17/sql-rollback-to.html) 이후의 임시 수정·등록과 이력만 취소한다. 바깥 트랜잭션을 커밋하고 재접속해 등록한 글과 이력 각 한 건, 다음 번호 12를 확인한다.
5. [REPEATABLE READ](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-REPEATABLE-READ)에서 첫 조회 뒤 다른 연결이 수정·커밋한다. 기존 트랜잭션에서는 수정 전 값, 종료 후에는 수정한 값이 보여야 한다. 글을 삭제한 뒤 새 연결에서 등록 → 수정 → 삭제 이력과 최종 상태를 대조한다.

**2026-12-29 실행 결과: PostgreSQL 17.6에서 5/5 통과.** Alpine 이미지의 `initdb`에서 시스템 로캘을 찾지 못했다는 경고가 있었다. `C` 로캘에서 한글 값과 ID 순서를 확인했으며 한국어 사전순은 판정하지 않는다. PostgreSQL과 [psql](https://www.postgresql.org/docs/17/app-psql.html)의 SQL 동작에 한정한 결과다. Java·MyBatis나 웹 앱을 실행하지 않으며 아래 JDBC·브라우저 통과 건수에 합산하지 않는다.

## Spring JDBC

```sh
# JDK 8
bash verification/database/postgresql/run.sh \
  mvn -B -ntp -f verification/database/pom.xml -Pline43,postgresql clean test

# JAVA_HOME과 PATH를 JDK 17로 바꾼 뒤
bash verification/database/postgresql/run.sh \
  mvn -B -ntp -f verification/database/pom.xml -Pline51,postgresql clean test
```

각 실행의 `ServerDatabaseIT`가 **3건, 실패·오류·건너뜀 각 0건**인지 확인한다. 서버와 드라이버의 실제 버전은 시험 출력에서 확인한다. 다음 `clean`은 앞선 `verification/database/target/surefire-reports/`를 삭제한다.

## 5.1 개발본 웹 게시판

[웹 실행 준비](../../web-sample/weekly.md#로컬에서-같은-순서로-실행하기)에 따라 JDK 17, Tomcat 10.1(`home`), 개발본 WAR(`war`), Chrome과 Playwright를 준비한다. [POM](../pom.xml)의 PostgreSQL JDBC 42.7.15가 기본 로컬 Maven 저장소(`~/.m2/repository`)에 없으면 위의 `line51,postgresql` 명령으로 먼저 받는다. [web.sh](web.sh)와 [배포 사본 변환기](../../../tools/board_database.py)는 각각 [Maven Central 배포본](https://repo.maven.apache.org/maven2/org/postgresql/postgresql/42.7.15/)의 SHA-256과 대조한다.

```sh
bash verification/database/postgresql/web.sh python3 -m tools.board_ci \
  --database postgresql --home "$home" --war "$war" \
  --screenshots build/phase8/21/screens
```

`web.sh 명령 [인자 ...]`는 아래와 같은 임시 서버에서 [web.sql](web.sql)을 실행하고 명령에 `WEB_DB_URL`, `WEB_DB_USER`, `WEB_DB_PASSWORD`, `WEB_DB_DRIVER`(`org.postgresql.Driver`), `WEB_DB_JAR`(절대 경로)를 넘긴다. [원본 PostgreSQL 스키마](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/DATABASE/postgres/all_sample_ddl_postgres.sql)에 맞춰 첫 목록용 글 `SAMPLE-00001` 한 건과 `IDS`의 `SAMPLE` 시작값 2만 넣는다. [원본 매퍼](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml)의 `||` 검색과 `LIMIT ... OFFSET`은 그대로 쓴다.

브라우저 명령이 성공해도 새 `psql` 연결에서 다음 조건을 만족하지 못하면 실행기는 실패한다. 화면 결과와 함께 **실행기 종료 코드**를 확인한다.

- 초기 글을 넣은 뒤부터 트리거가 기록한 변경은 `SAMPLE-00002`의 등록 → 수정 → 삭제 각 한 건이다. 작성자는 같고 제목과 본문이 바뀌며 사용 여부는 `Y`에서 `N`으로 바뀐다. 삭제 직전 값은 수정 결과와 같다.
- `SAMPLE`에는 초기 글만 남고 [10개씩 채번하는 설정](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/spring/context-idgen.xml)에 따라 `IDS.NEXT_ID`는 12다. 이력도 임시 DB와 함께 삭제한다.

### 확장: 같은 DB에서 웹 앱 두 번 기동

`--extended`를 `web.sh`의 **첫 인자**로 넣는다. 실행기는 뒤따르는 명령을 한 번만 호출한다. 그 명령 안에서 같은 WAR로 `board_ci`를 차례로 두 번 실행한다. 각 실행의 화면과 `result.json`은 다른 경로에 보관한다.

```sh
bash verification/database/postgresql/web.sh --extended bash -ec '
  for round in 1 2; do
    python3 -m tools.board_ci --database postgresql --home "$1" --war "$2" \
      --screenshots "build/phase9/19/screens-$round"
  done
' board "$home" "$war"
```

- 두 JVM은 각각 10개씩 번호를 예약한다. 두 번째 글은 `SAMPLE-00003`이 아니라 `SAMPLE-00012`다. 새 `psql` 연결은 `SAMPLE-00002`, `SAMPLE-00012` 순서로 각 세 건만 커밋됐는지, [브라우저가 보낸 한글 제목·본문](../../web-sample/board.py)이 각 이력과 같은지, 초기 글의 모든 값이 그대로이며 다음 번호가 22인지 대조한다.
- **웹 요청과 별개로** 두 실행이 끝난 DB에서 `psql`이 한글 제목 50자·본문 200자·작성자 10자를 저장하고 유니코드 값과 대조한다. [예외 블록](https://www.postgresql.org/docs/17/plpgsql-control-structures.html#PLPGSQL-ERROR-TRAPPING)에서 기존 키 중복(`23505`) 시 직전 수정이 취소되고 제목 51자는 거부(`22001`)되는지 확인한다. 시험 글과 등록 이력은 명시적으로 `ROLLBACK`하고 위의 최종 대조에서 둘 다 남지 않았는지 확인한다. 웹 화면의 제약 오류 처리나 Spring의 예외 변환을 이 SQL로 판정하지 않는다.

## 격리와 종료

[run.sh](run.sh)는 명령과 인자를 그대로 받는다. 매번 `/tmp/egov-pg.XXXXXXXXXX` 형식의 전용 디렉터리에 [새 클러스터](https://www.postgresql.org/docs/17/app-initdb.html)를 만든다. 기존 `PGDATA`나 접속 서비스 설정은 쓰지 않는다. 관리용 `psql`은 전용 Unix 소켓에서 `peer`로 인증하고, TCP는 `127.0.0.1`의 OS 할당 임시 포트에서만 `scram-sha-256`으로 인증한다. 포트 선택과 서버 시작 사이에 다른 프로세스가 포트를 차지해 시작할 수 없으면 시험 명령을 실행하지 않는다.

- 명령에는 `EGOV_DB_URL=jdbc:postgresql://127.0.0.1:<포트>/<DB명>`, `EGOV_DB_USER`, `EGOV_DB_PASSWORD`와 같은 접속 대상의 `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`를 환경 변수로 전달한다. 로그인은 새 DB의 소유자이며 슈퍼유저가 아니다. 매번 생성한 비밀번호는 [psql의 `\getenv`](https://www.postgresql.org/docs/17/app-psql.html)로 읽으며 URL·명령 인자·비밀번호 파일에 넣지 않는다. 환경 변수를 읽을 수 있는 신뢰한 명령만 실행하고 환경 덤프나 원시 보고서는 게시하지 않는다.
- 명령이 끝나면 성공·실패에 관계없이 [빠른 종료](https://www.postgresql.org/docs/17/app-pg-ctl.html)로 열린 트랜잭션을 롤백하고 데이터와 서버 로그를 삭제한다. 정상 정리 시 명령의 종료 코드를 돌려준다. `HUP`·`INT`·`TERM`도 정리를 시도한다. `SIGKILL`이나 전원 차단 때는 보장하지 않는다.
- 서버 종료 확인이 실패하면 비정상 종료하고 해당 경로를 남긴다. 이때 **이번 실행의 경로만** `work`에 지정해 `"$(brew --prefix postgresql@17)/bin/pg_ctl" -D "$work/data" status`로 확인한다. 실행 중이면 같은 `-D`로 `-m fast -w stop` 후 종료를 확인하고 그 디렉터리만 삭제한다. 기존 서비스나 포트 기준으로 프로세스를 종료하지 않는다.

## Spring JDBC에서 볼 동작

[공통 SQL](../src/test/java/org/egovframe/backport/JdbcScenarios.java)은 연결마다 사라지는 임시 테이블 대신 새 DB의 일반 테이블 `visit`을 사용한다. `integer primary key`에 번호를 직접 넣는다. PostgreSQL의 `serial`이나 `identity`에서 쓰는 시퀀스의 증가분은 트랜잭션을 취소해도 되돌아가지 않으므로 번호의 연속성은 판정하지 않는다.

1. **한글 CRUD**: UTF-8의 `varchar(40)`에 `김하늘`과 `서울`을 바인딩하고 `대전`으로 수정한 뒤 삭제한다. 정렬 키는 숫자 `id`이며 `C` 로캘에서 한국어 정렬 규칙은 검증하지 않는다.
2. **중복 키**: 기존 행 수정과 두 번째 행 추가 뒤 첫 키를 다시 넣으면 [SQLSTATE `23505`](https://www.postgresql.org/docs/17/errcodes-appendix.html)에 해당한다. 시험은 원시 코드 대신 Spring `DuplicateKeyException`과 롤백 후 첫 행의 `서울`만 남는지를 확인한다. `ON CONFLICT DO NOTHING`으로 오류를 무시하지 않는다.
3. **커밋 가시성**: 쓰기 연결에서는 `대전`을 보지만 별도 `REQUIRES_NEW` 연결의 [READ COMMITTED](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-READ-COMMITTED) 일반 `SELECT`는 문장 시작 시점에 커밋된 `서울`을 읽는다. 커밋 후 다시 읽으면 `대전`이다. `FOR UPDATE`의 잠금 대기, 더 높은 격리 수준, 장애 복구·영속성은 검증하지 않는다.
