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

## 소켓 전용 트랜잭션·검색 검증

저장소 루트에서 인자 없이 실행한다. Homebrew `mariadb@11.4`, Bash, Python 3.12만 있으면 된다. [전용 실행기](transactions.sh)는 임시 서버의 TCP 통신을 끄고(`--skip-networking`) 전용 유닉스 소켓으로만 접속한다. TCP 계정은 만들지 않는다.

```sh
bash verification/database/mariadb/transactions.sh
```

1. **전체 롤백** — [게시판 초기화 SQL](web.sql)의 확장 시험으로 한글·4바이트 문자 경계와 중복 키·길이 오류를 확인한다. `ROLLBACK` 뒤 새 연결에서 초기 글 한 건, 채번 115, 이력 0건을 대조한다.
2. **문장 단위 취소와 부분 롤백** — [추가 SQL](transactions.sql)에서 `SAMPLE-00115`를 등록한다. 여러 행을 넣는 다음 문장의 두 번째 행이 중복이면 그 문장의 첫 행과 트리거 이력만 취소돼야 한다. 이후 [저장점](https://mariadb.com/docs/server/reference/sql-statements/transactions/savepoint)을 두고 초기 글 삭제·두 글 등록·채번 변경을 실행한다. `ROLLBACK TO SAVEPOINT` 뒤에는 초기 글과 115번 글, 채번 125, 등록 이력 한 건이 남아야 한다.
3. **검색과 페이지 구분** — 저장점 복원 **전**에 `NULL`과 빈 본문을 구별하고 [게시판 검색 매퍼](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml)의 `LIKE '%' || … || '%'` 조건을 SQL로 대조한다. ID 검색은 3건, 제목 검색은 2건이다. 제목 검색어와 `LIMIT 1 OFFSET 1` 값을 바인딩하면 ID 내림차순 두 번째 결과는 `SAMPLE-00115`여야 한다.
4. **커밋과 반복 읽기** — 115번 글 수정·삭제까지 커밋한 뒤 새 연결에서 초기 글과 채번 125, 등록·수정·삭제 이력 3건을 확인한다. 쓰기 전에 조회한 별도 `REPEATABLE READ` 연결에서는 여전히 채번 115·이력 0건이고, 읽기 트랜잭션 종료 뒤 같은 연결에서 125·3건으로 바뀌어야 한다.

**실행 결과 · 2026-12-29** — MariaDB 11.4.14에서 위 명령이 종료 코드 0으로 통과했다. 임시 사본에서 마지막 커밋을 롤백으로 바꾸거나 읽기 격리 수준을 `READ COMMITTED`로 바꾼 대조는 각각 종료 코드 1로 실패했다. 서버 SQL만 확인하며 JDBC 3건이나 웹 시험 횟수에 합산하지 않는다.

## 5.1 개발본 게시판 검증

앞의 `line51,mariadb` 명령으로 [Connector/J 3.5.11](../pom.xml)을 기본 Maven 저장소(`~/.m2/repository`)에 준비한다. [웹 게시판 실행 절차](../README.md#웹-게시판에서-서버-db-검증)에 따라 JDK 17·Tomcat 10.1·Chrome·Playwright와 개발본 WAR를 준비한 뒤 실행한다.

```sh
bash verification/database/mariadb/web.sh python3 -m tools.board_ci \
  --database mariadb --home "$home" --war "$war" --screenshots build/phase8/22/screens
```

- [웹 실행기](web.sh)는 아래와 같은 임시 서버에서 [초기화 SQL](web.sql)을 실행한다. 개발본의 [MariaDB 스키마와 채번 시작값](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5/DATABASE/maria)을 사용하되 목록이 비면 JSP가 표를 렌더링하지 않으므로 트리거 생성 전에 초기 글 한 건을 둔다. `IDS`의 `SAMPLE` 행은 115부터 시작한다.
- [검색 매퍼](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml)가 `||`로 문자열을 연결하므로 이 임시 서버의 새 연결에만 기본 SQL 모드에 [`PIPES_AS_CONCAT`](https://mariadb.com/docs/server/server-management/variables-and-modes/sql-mode#pipes_as_concat)을 추가한다. 매퍼와 JDBC URL은 변경하지 않는다.
- `visit` 권한 대신 `SAMPLE` 조회·등록·수정·삭제와 `IDS` 조회·수정만 허용한다. 명령에는 `WEB_DB_URL`, `WEB_DB_USER`, `WEB_DB_PASSWORD`, `WEB_DB_DRIVER`, `WEB_DB_JAR`를 전달한다. [배포 사본 생성 시](../../../tools/board_database.py) 드라이버 SHA-256을 대조한다.
- 명령이 성공하면 관리 소켓으로 InnoDB 트리거 이력을 읽는다. 시험 글 `SAMPLE-00115`의 등록 → 제목 변경 → 삭제가 각 한 번이어야 한다. 초기 글 `SAMPLE-00001`만 남고 채번 블록은 115에서 125로 이동해야 한다. 웹 계정은 이력 테이블에 직접 쓸 수 없다. 브라우저만 성공하거나 DB 변경을 롤백했다면 실행기는 실패한다.

### 같은 DB에서 두 번 실행

`--extended`를 **첫 인자**로 넣으면 한 명령이 끝날 때까지 같은 임시 DB를 유지한다. 실행기가 명령을 반복하지 않으므로 아래처럼 두 번의 [게시판 실행](../../../tools/board_ci.py)을 순서대로 묶는다. 첫 번째가 실패하면 두 번째를 시작하지 않는다. 두 실행의 화면·결과 파일은 따로 보관한다.

```sh
bash verification/database/mariadb/web.sh --extended bash -ec '
  for n in 1 2; do
    python3 -m tools.board_ci --database mariadb --home "$1" --war "$2" \
      --screenshots "build/phase9/20/screens-$n"
  done
' _ "$home" "$war"
```

- **웹 실행 전** 관리 소켓의 한 트랜잭션에서 채번과 초기 글을 수정하고 4바이트 문자 `𠀀` 50자의 제목과 한글 200자의 본문을 넣는다. 기본 키 중복(1062)과 51자 제목(1406)이 거부된 뒤에도 앞선 변경이 보이는지 확인하고 명시적으로 롤백한다. 새 연결에서 초기 글의 모든 값, 채번 115, 이력 0건을 대조한다. 이 시험은 브라우저 입력 검증이나 Spring의 예외 처리를 거치지 않는다.
- **웹 실행 후** 별도 연결로 커밋된 이력 6건을 순서대로 읽는다. 새 Tomcat JVM마다 10개 단위로 채번하므로 첫 글은 `SAMPLE-00115`, 두 번째는 `SAMPLE-00125`이고 등록 시점의 다음 채번은 각각 125·135여야 한다. 두 글 모두 한글 제목·본문 변경, 사용 여부 `Y` → `N`, 작성자 표식 유지와 삭제 직전의 값까지 확인한다. 마지막에 초기 글 한 건만 원래 내용으로 남고 다음 채번은 135여야 한다.
- 명령의 성공과 서버 검사를 모두 통과해야 한다. 예를 들어 `bash verification/database/mariadb/web.sh --extended true`는 이력이 없어 실패해야 한다. 이력은 DB 변경을 확인하는 근거이며 JVM 기동이나 브라우저 동작의 증거는 두 실행의 출력과 화면 보고서에서 따로 확인한다.

**실행기 단독 대조 · 2026-12-29** — MariaDB 11.4.14의 시험 계정으로 TCP 클라이언트에서 직접 커밋한 경우 기본 1건·확장 2건 모두 통과했다. 확장 모드에서 첫 등록부터 채번을 135로 앞당긴 경우(최종값은 정상), 초기 글 본문을 바꾼 경우, 두 글 모두 롤백한 경우, 변경 없는 `true`는 각각 종료 코드 1로 거부했다. 자식 명령의 종료 코드 37은 보존했다. 이 대조는 위의 Tomcat·Chrome 시험 횟수에 넣지 않는다.

## 격리와 정리

- 매번 `/tmp/egov-mariadb-*` 아래에 소유자 전용 디렉터리를 만들고 [시스템 테이블](https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-install-db)만 초기화한다. 데이터, 소켓, PID 파일, 서버 임시 파일은 이 디렉터리 안에 둔다. 초기화 도구·서버·관리 클라이언트 모두 `--no-defaults`와 별도 환경을 사용한다.
- JDBC·웹 시험에서만 `127.0.0.1`의 임시 포트를 사용한다. 현재 OS 사용자가 전용 유닉스 소켓으로 포트·InnoDB를 확인하고 `utf8mb4` DB와 임의의 시험 계정을 만든다. 포트 충돌 시 기존 서버로 전환하지 않는다. TCP 계정은 `127.0.0.1`에서만 접속하며 JDBC 전용 시험의 [권한](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant)은 해당 DB의 `visit` 테이블에 대한 `CREATE`, `DROP`, `SELECT`, `INSERT`, `UPDATE`, `DELETE`뿐이다.
- 인자로 받은 명령은 셸에서 다시 해석하지 않는다. JDBC 전용 시험에서는 명령과 그 자식에만 `EGOV_DB_URL`(`jdbc:mariadb://127.0.0.1:<포트>/<DB>`), `EGOV_DB_USER`, `EGOV_DB_PASSWORD`(매회 난수 32바이트의 16진 표기)를 전달한다. 같은 OS 사용자의 프로세스를 격리하는 샌드박스가 아니다. 신뢰하는 명령만 사용하고 환경 변수·디버그 로그·원본 시험 XML은 공유하지 않는다.
- 명령의 종료 코드를 반환하며 실패나 `HUP`·`INT`·`TERM`에도 직접 시작한 프로세스를 종료한 뒤 임시 디렉터리를 삭제한다. `SIGKILL`이나 전원 중단 시에는 자동 정리가 불가능하다. 잔여물이 있다면 소유자와 프로세스의 `--datadir`을 대조해 해당 임시 인스턴스만 종료하고 그 디렉터리만 삭제한다.

## 공통 JDBC 시험의 트랜잭션 해석

[공통 시나리오](../src/test/java/org/egovframe/backport/JdbcScenarios.java)는 InnoDB 테이블에서 한글 CRUD, 중복 키 예외 뒤의 변경 취소, 독립 연결의 읽기를 확인한다. 중복 키 자체가 모든 변경을 취소하는 것은 아니다. 예외가 Spring 트랜잭션 경계를 벗어나면서 앞선 수정·추가도 롤백되어야 한다. 일반 `CREATE TABLE`과 `DROP TABLE`은 [암묵적 커밋](https://mariadb.com/docs/server/reference/sql-statements/transactions/sql-statements-that-cause-an-implicit-commit)을 일으키므로 시험 전후에 별도로 실행한다.

InnoDB 기본 격리 수준은 [REPEATABLE READ](https://mariadb.com/docs/server/reference/sql-statements/transactions/set-transaction)다. 여기서는 별도 읽기 트랜잭션에만 `READ_COMMITTED`를 지정해 쓰기 커밋 전에는 `서울`, 커밋 후 새로 읽으면 `대전`인지 확인한다. 같은 트랜잭션에서의 반복 읽기, 잠금 읽기, 비트랜잭션 엔진, 운영 환경의 내구성은 검증하지 않는다.
