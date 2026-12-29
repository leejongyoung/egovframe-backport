# 임시 MariaDB 11.4로 Spring JDBC 검증

2026-12-29 기준 macOS의 [Homebrew `mariadb@11.4`](https://formulae.brew.sh/formula/mariadb@11.4) 11.4.14를 기준으로 한다. [실행 스크립트](run.sh)는 기존 서버에 접속하거나 서비스를 시작·중지하지 않는다. Homebrew, Bash, Python 3.12 표준 라이브러리, Maven 3.9.16과 계열별 JDK가 필요하다. 새 시험용 환경에서 MariaDB가 없다면 `brew install mariadb@11.4`로 준비한다. `brew services start`, `brew link`, `sudo`는 필요 없다.

## 실행

저장소 루트에서 일반 사용자로 실행한다. `JAVA_HOME`과 `PATH`는 첫 명령에 JDK 8, 두 번째 명령에 JDK 17을 지정한다. [두 계열 자동 선택 예시](../README.md#임시-postgresqlmariadb)도 참고한다.

```sh
# JDK 8
bash verification/database/mariadb/run.sh \
  mvn -B -ntp -f verification/database/pom.xml -Pline43,mariadb clean test
```

```sh
# JDK 17
bash verification/database/mariadb/run.sh \
  mvn -B -ntp -f verification/database/pom.xml -Pline51,mariadb clean test
```

각 실행에서 MariaDB와 Connector/J 버전, `ServerDatabaseIT` **3건, 실패·오류·건너뜀 각 0건**을 확인한다. 이 수치는 기대값이다. 두 명령은 같은 Maven 출력 경로를 쓰므로 순서대로 실행한다.

## 격리와 정리

- 매번 `/tmp/egov-mariadb-*` 아래에 소유자 전용 디렉터리를 만들고 [시스템 테이블](https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-install-db)만 초기화한다. 데이터, 소켓, PID 파일, 서버 임시 파일은 이 디렉터리 안에 둔다. 초기화 도구·서버·관리 클라이언트 모두 `--no-defaults`와 별도 환경을 사용한다.
- 서버는 `127.0.0.1`의 임시 포트만 사용한다. 현재 OS 사용자가 전용 유닉스 소켓으로 포트·InnoDB를 확인하고 `utf8mb4` DB와 임의의 시험 계정을 만든다. 포트 충돌 시 기존 서버로 전환하지 않는다. TCP 계정은 `127.0.0.1`에서만 접속하며 [권한](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant)은 해당 DB의 `visit` 테이블에 대한 `CREATE`, `DROP`, `SELECT`, `INSERT`, `UPDATE`, `DELETE`뿐이다.
- 인자로 받은 명령은 셸에서 다시 해석하지 않는다. 명령과 그 자식에만 `EGOV_DB_URL`(`jdbc:mariadb://127.0.0.1:<포트>/<DB>`), `EGOV_DB_USER`, `EGOV_DB_PASSWORD`(매회 난수 32바이트의 16진 표기)를 전달한다. 같은 OS 사용자의 프로세스를 격리하는 샌드박스가 아니다. 신뢰하는 명령만 사용하고 환경 변수·디버그 로그·원본 시험 XML은 공유하지 않는다.
- 명령의 종료 코드를 반환하며 실패나 `HUP`·`INT`·`TERM`에도 직접 시작한 프로세스를 종료한 뒤 임시 디렉터리를 삭제한다. `SIGKILL`이나 전원 중단 시에는 자동 정리가 불가능하다. 잔여물이 있다면 소유자와 프로세스의 `--datadir`을 대조해 해당 임시 인스턴스만 종료하고 그 디렉터리만 삭제한다.

## 트랜잭션 해석

[공통 시나리오](../src/test/java/org/egovframe/backport/JdbcScenarios.java)는 InnoDB 테이블에서 한글 CRUD, 중복 키 예외 뒤의 변경 취소, 독립 연결의 읽기를 확인한다. 중복 키 자체가 모든 변경을 취소하는 것은 아니다. 예외가 Spring 트랜잭션 경계를 벗어나면서 앞선 수정·추가도 롤백되어야 한다. 일반 `CREATE TABLE`과 `DROP TABLE`은 [암묵적 커밋](https://mariadb.com/docs/server/reference/sql-statements/transactions/sql-statements-that-cause-an-implicit-commit)을 일으키므로 시험 전후에 별도로 실행한다.

InnoDB 기본 격리 수준은 [REPEATABLE READ](https://mariadb.com/docs/server/reference/sql-statements/transactions/set-transaction)다. 여기서는 별도 읽기 트랜잭션에만 `READ_COMMITTED`를 지정해 쓰기 커밋 전에는 `서울`, 커밋 후 새로 읽으면 `대전`인지 확인한다. 같은 트랜잭션에서의 반복 읽기, 잠금 읽기, 비트랜잭션 엔진, 운영 환경의 내구성은 검증하지 않는다.
