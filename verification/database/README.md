# Spring JDBC 트랜잭션 검증

기본 13개 검증 조합에는 H2·HSQLDB만 포함된다. 서버 DB는 아래 절차로 별도 검증한다. 두 경우 모두 [공통 시나리오](src/test/java/org/egovframe/backport/JdbcScenarios.java)로 한글 CRUD, 중복 키 롤백, 독립 트랜잭션의 커밋 전후 가시성을 확인한다.

## 메모리 DB

[공통 회귀 시험](../README.md)과 분리한 [Maven 프로젝트](pom.xml)다. 프로필 하나를 실행하면 두 메모리 DB에서 [같은 동작](src/test/java/org/egovframe/backport/DatabaseTest.java)을 각각 확인한다. 외부 DB 주소·계정·서버는 필요 없다.

| 프로필 | 실행환경 | Maven·시험 JVM | Spring JDBC | HSQLDB |
| --- | --- | --- | --- | --- |
| `line43` | 4.3.2 | JDK 8 | [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-jdbc/5.3.39-egov.2/spring-jdbc-5.3.39-egov.2.jar) | [2.7.3 `jdk8`](https://repo.maven.apache.org/maven2/org/hsqldb/hsqldb/2.7.3/hsqldb-2.7.3-jdk8.jar) |
| `line51` | 5.1.0-Beta-2 | JDK 17 | [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-jdbc/6.2.19-egov.2/spring-jdbc-6.2.19-egov.2.jar) | [2.7.4](https://repo.maven.apache.org/maven2/org/hsqldb/hsqldb/2.7.4/hsqldb-2.7.4.pom) |

두 계열 모두 [공통 POM](../pom.xml)과 같은 [H2 2.2.224](https://repo.maven.apache.org/maven2/com/h2database/h2/2.2.224/h2-2.2.224.pom)를 쓴다. HSQLDB 버전은 [웹 예제 두 태그의 비교 기록](../web-sample/README.md)을 참고해 시험용으로 고정했다. 실행환경의 필수 DB나 지원 버전이라는 뜻은 아니다.

## 실행

저장소 루트에서 Maven 3.9.16과 해당 JDK의 `JAVA_HOME`·`PATH`를 설정하고 한 번에 하나씩 실행한다. 의존성은 Maven Central과 표준프레임워크 공개 저장소에서 받는다.

```sh
# JDK 8
mvn -B -ntp -f verification/database/pom.xml -Pline43 clean test
```

```sh
# JDK 17
mvn -B -ntp -f verification/database/pom.xml -Pline51 clean test
```

프로필 누락·동시 선택, JDK 불일치, 시험 미발견은 실패다. 다음 `clean` 전에 `verification/database/target/surefire-reports/TEST-org.egovframe.backport.DatabaseTest.xml`에서 계열별로 **6건, 실패·오류·건너뜀 각 0건**인지 확인한다. 로컬 경로가 들어가는 원본 XML은 게시하지 않는다.

## 임시 PostgreSQL·MariaDB

[PostgreSQL 17](postgresql/README.md)과 [MariaDB 11.4](mariadb/README.md)는 각각 설치된 실행 파일만 사용한다. 실제 서비스나 사용자 DB에 연결하지 않는다. 저장소 루트에서 계열에 맞는 JDK를 지정하고 한 명령씩 실행한다.

```sh
set -eu
for pair in line43:8 line51:17; do
  profile=${pair%:*}
  JAVA_HOME=$(python3 -m tools.jdks --home "${pair#*:}")
  export JAVA_HOME
  for engine in postgresql mariadb; do
    PATH="$JAVA_HOME/bin:$PATH" bash "verification/database/$engine/run.sh" \
      mvn -B -ntp -f verification/database/pom.xml -P"$profile,$engine" clean test
  done
done
```

[서버 시험](src/test/java/org/egovframe/backport/ServerDatabaseIT.java)은 임시 서버가 제공한 루프백 주소만 받는다. PostgreSQL JDBC 42.7.15 또는 MariaDB Connector/J 3.5.11로 제품명·연결된 DB·트랜잭션 지원을 대조한다. 각 조합은 내장 DB 시험을 대체하는 별도 3건이다. 준비된 시험 테이블이 이미 있으면 덮어쓰지 않고 실패한다. 연결 정보·원시 XML은 공개하지 않는다.

## 웹 게시판에서 서버 DB 검증

JDBC 전용 시험과 달리 이 경로는 **브라우저 → Tomcat 10.1 → 5.1 개발본의 MVC·MyBatis → 임시 DB**를 통과한다. [웹 실행 준비](../web-sample/weekly.md#로컬에서-같은-순서로-실행하기)의 JDK 17·Chrome·Playwright와 같은 `home`, `war` 변수를 사용한다. [PostgreSQL](postgresql/README.md)과 [MariaDB](mariadb/README.md) 실행 조건을 갖춘 뒤 한 번에 한 서버씩 실행한다.

```sh
set -eu
for engine in postgresql mariadb; do
  out="build/phase8/web-$engine"
  bash "verification/database/$engine/web.sh" python3 -m tools.board_ci \
    --database "$engine" --home "$home" --war "$war" --screenshots "$out/screens"
  python3 -m tools.board_report --screenshots "$out/screens" --output "$out/board.html"
done
```

[변환기](../../tools/board_database.py)는 원본 설정을 대조한 **임시 배포 사본**에서만 HSQL 드라이버와 데이터 소스를 교체한다. JDBC 드라이버는 Maven Central의 [PostgreSQL 42.7.15](https://repo.maven.apache.org/maven2/org/postgresql/postgresql/42.7.15/) 또는 [MariaDB 3.5.11](https://repo.maven.apache.org/maven2/org/mariadb/jdbc/mariadb-java-client/3.5.11/)와 SHA-256이 같아야 한다. 연결 정보는 WAR나 보고서에 넣지 않는다. MyBatis SQL과 원본 웹 코드는 바꾸지 않는다.

Chrome이 확인한 글의 등록·재조회·수정·삭제와 서버가 직접 확인한 변경 이력은 별개다. **바깥쪽 실행기까지 성공한 뒤에만** [화면 보고서](../web-sample/report.md)를 사용한다. 보고서의 WAR 해시는 변환 후 실행한 사본을 가리킨다. 원본과 달리 배포용이 아니며 내장 DB 또는 일반 JDBC 시험의 통과 건수에 합산하지 않는다.
### 동일한 웹 개발본으로 확인한 결과 · 2026-12-29

입력은 커밋 `6e2493d4854118c4e36887424a53c361cc6a77f5`의 내장 DB WAR(`a9754f0b8855c4a18002f839635e3aefeb77f4339cbbc1b3caae87bbdeabe75f`)다. 서버 DB별 실행은 원본에 직접 쓰지 않는다. 스키마와 채번 시작값이 다르기 때문에 두 시험의 ID는 서로 다르다.

| 서버 | 등록·변경·삭제한 ID | 별도 연결로 확인한 최종 상태 | 실행한 임시 WAR SHA-256 |
| --- | --- | --- | --- |
| PostgreSQL 17.12 | `SAMPLE-00002` | 초기 1건만 유지, 다음 채번 12 | `79b16b79f27bdb7c113893900a5219146db6883d5cd98502e3e1980f84521c37` |
| MariaDB 11.4.14 | `SAMPLE-00115` | 초기 1건만 유지, 다음 채번 125 | `915f4c19da0b10146be864f579156ed379baa89187d9f94a17e455a9d14e5828` |

두 서버에서 각각 대조용으로 변경 없이 성공하는 명령(`true`)을 넘겼을 때도, 변경 이력이 없어 바깥 실행기는 실패했다. Chrome이 낸 종료 코드만으로 서버 연동을 통과 처리하지 않는다.
## 2026-12-29 실행 결과

| 엔진 | 4.3.2 · JDK 8 | 5.1.0-Beta-2 · JDK 17 |
| --- | ---: | ---: |
| H2 | 3/3 | 3/3 |
| HSQLDB | 3/3 | 3/3 |
| PostgreSQL 17.12 | 3/3 | 3/3 |
| MariaDB 11.4.14 · InnoDB | 3/3 | 3/3 |

실패·오류·건너뜀은 없었다. 내장 DB 12건은 통합 검증에 포함된 결과이고, 서버 DB 12건만 별도 실행이다. 두 임시 서버 모두 시험 명령이 실패하거나 실행기에 TERM이 전달됐을 때 종료 코드(37·143)가 보존되고 리스닝 포트가 닫혔다. 두 서버 프로필 동시 선택과 루프백 이외 주소는 거부됐다.

## 기대값

시험 JVM의 Java 규격과 로드한 Spring JDBC 버전을 대조한다. 각 시험마다 고유한 이름의 DB를 만들고 JDBC 메타데이터에서 제품명·버전과 `jdbc:h2:mem:` 또는 `jdbc:hsqldb:mem:` 주소를 확인한다. 시험 뒤에는 DB를 종료한다.

- **등록·조회·수정·삭제**: `김하늘`의 방문지를 `서울`로 등록하고 `대전`으로 바꾼다. 각 변경은 한 행에만 적용되고 삭제 뒤에는 조회 결과가 비어야 한다.
- **롤백**: 기존 방문지를 수정하고 두 번째 행을 추가한 뒤 첫 번째 키를 다시 넣으면 `DuplicateKeyException`이 발생해야 한다. 트랜잭션 종료 후 기존 `서울` 행만 남아야 한다.
- **격리**: 수정한 트랜잭션에서는 `대전`, 별도의 `READ_COMMITTED` 트랜잭션에서는 `서울`이 보여야 한다. 커밋 뒤 새로 읽으면 `대전`이어야 한다. HSQLDB는 이 시험에서만 [MVCC](https://hsqldb.org/doc/2.0/guide/sessions-chapt.html)를 명시해 쓰기 잠금이 풀릴 때까지 기다리지 않고 이전 값을 읽는다.

운영 DB의 잠금 정책, 파일 영속성, 외부 연결 풀, 다른 드라이버나 보안 조치의 효과는 확인하지 않는다.
