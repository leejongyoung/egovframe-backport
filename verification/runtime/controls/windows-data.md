# 4.3.2 · Windows Data Access 오류 2건

**원인 미확정 · HOLD.** [원본 실행 #52468091367, 시도 1](../../../contribution/phase10.md)의 `line43`은 같은 [태그 `34c80d0f`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9), Temurin 8·Maven 3.9.16·x64에서 `-o -fae clean test`를 실행했다. 세 실행 모두 Maven 종료 1이다. 아래는 각 프로젝트의 **통과 / XML 사례 (XML 수)**다.

| OS | `psl.dataaccess` | `psl.data.jpa` | `bat.core` |
| --- | ---: | ---: | ---: |
| Windows Server 2025 | 128 / 130 (46) | SKIPPED (0) | SKIPPED (0) |
| Ubuntu 24.04 | 130 / 130 (46) | 10 / 10 (5) | 22 / 22 (13) |
| macOS 15 Intel | 130 / 130 (46) | 10 / 10 (5) | 22 / 22 (13) |

Windows의 `test-issues`는 **실패 0, 오류 2, 건너뜀 0**이다. 원본 `result.json`에는 클래스·메서드·예외가 없다. 같은 수의 XML은 같은 오류 지점이라는 증거가 아니다. Beta-2의 Windows 133/133은 Java 17·다른 소스의 결과다.

## 대조군에서 특정한 오류

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서도 Windows만 128/130이었다. 두 건은 모두 MyBatis의 [`ParameterMapTest`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/java/org/egovframe/rte/psl/dataaccess/mybatis/ParameterMapTest.java#L91-L124)다. `testParameterMapInsert` 96행과 `testParameterMapInsertWithNullValue` 120행에서 `BadSqlGrammarException` → `org.hsqldb.HsqlException`이 관측됐다. 두 시험 모두 스키마 준비를 지난 뒤 [같은 `insertEmpUsingParameterMap` 호출](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/resources/META-INF/sqlmap/mappers/testcase-parametermap.xml#L17-L37)에서 중단됐다. 조회나 null 단언 단계가 아니다. 출력 핸들러와 LOB를 이 두 오류의 원인으로 지목하지 않는다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 같은 세 수정안으로 두 예외를 다시 관측했다. 두 스택 모두 `PreparedStatement.execute`가 포함된 `sql-execute` 분류다. SQL 준비·바인딩 오류 표식은 없었다. 이 근거로 HSQL의 세부 오류 코드나 잘못된 SQL 구문까지 단정하지 않는다. 다음 대조에서는 같은 사본에서 해당 두 메서드의 SQLState·공급자 오류 번호와 입력 스키마를 대조한다. 전체 SQL·바인딩 값은 수집하지 않는다. JPA·Batch는 두 실행 모두 미실행이다.

## 어느 단계에서 달라지는가

- [기본 DB](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/resources/META-INF/spring/jdbc.properties#L1-L2)는 `jdbc:hsqldb:mem:testdb`다. `TestBase.setDBMSType`과 각 `@Before`의 HSQL 스크립트를 먼저 구분한다. Spring 초기화·DDL·매퍼 호출 중 어느 단계인지, 같은 원인 예외가 여러 메서드에서 반복됐는지 확인한다. 외부 DB를 켜거나 WFP를 해제할 근거는 없다.
- **출력 관련 사례일 때만:** `schema.properties`의 `outResultFile.txt` 하나를 두 prototype 빈이 `src/test/resources/META-INF/testdata/` 아래에서 삭제·재생성한 뒤 연다. [FileWritingRowHandler.init](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/java/org/egovframe/rte/psl/dataaccess/rowhandler/FileWritingRowHandler.java#L29-L40)과 [FileWritingResultHandler.init](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/java/org/egovframe/rte/psl/dataaccess/resulthandler/FileWritingResultHandler.java#L40-L51)은 삭제 반환값을 확인하지 않는다. [iBATIS 시험](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/java/org/egovframe/rte/psl/dataaccess/ibatis/RowHandlerTest.java#L64-L80)은 닫은 뒤 38,416건, [MyBatis 시험](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/java/org/egovframe/rte/psl/dataaccess/mybatis/ResultHandlerMapperTest.java#L69-L90)은 닫기 호출이 주석이고 76,832건을 기대한다. 둘 다 길이 > 1,000,000을 확인하지만 **태그의 기존 파일부터 6,369,223바이트**다. 크기만으로 새 쓰기·닫기 성공을 판정하지 않는다. 쓰기·닫기의 `IOException`은 핸들러가 출력만 하므로 `init`의 예외, 행 수 단언 실패, 자원 경로 해석 오류를 구분한다. 순서와 파일 공유 거부 근거 없이 잠금으로 단정하지 않는다.
- **`ibatis.LobTypeTest` 또는 `mybatis.LobTypeTest`일 때:** 두 `makeVO`는 클래스 경로의 PDF를 `getFile()`로 읽고 HTML은 기본 문자셋으로 읽어 줄마다 LF를 붙인다. `target/test-classes` 복사본의 해시, 시험 JVM의 `file.encoding`, 파일 접근과 `insertLobTest`·`selectLobTest` 중 최초 오류 지점을 구분한다. HTML 입력 줄바꿈과 JDBC 왕복 후 문자열 비교는 별개다. 다른 메서드라면 이 파일 가설을 적용하지 않는다.

## 실행하지 않고 대조하기

세 시험 수정안을 쓴 [호스팅 대조군](../native/README.md)은 원본과 별도다. 같은 실행·시도·검증 커밋, `line43` 태그·OS, 패치 해시, `stage=report`를 확인한 뒤 **해당 작업 하나의** `cases.json`에서 다음을 추린다. `result.json`의 모듈별 `errors`·`failures`·`skipped`와 각각 맞춰 본다. `issues`는 통과 목록이 아니다. 예외 형식·원인·행이 비어 있으면 미확인으로 둔다. 대조군에서 두 건이 다시 관측돼도 과거 원본의 메서드로 소급하지 않는다.

```bash
jq '.issues[] | select(.module == "org.egovframe.rte.psl.dataaccess" or
    .module == "org.egovframe.rte.psl.data.jpa" or .module == "org.egovframe.rte.bat.core") |
    {module,classname,name,status,type,cause,line}' "$work/cases.json"
```

[읽기 전용 진단기](windows_data.py)는 로그와 XML이 **실행 당시 위치에 남아 있을 때**만 쓴다. 전체 리액터와 `clean` 순서, 세 프로젝트의 로그·XML·메서드, 두 핸들러의 `Running` 순서, Maven이 복사한 시험 입력 세 개의 태그 SHA-256, 실행 뒤 출력의 크기·LF 수와 태그 일치 여부를 대조한다. 시험을 실행하거나 파일을 삭제·이동하지 않는다. 저장소 루트에서 [기존 Linux 원본](../tests43.md)을 읽는 예다.

```bash
run=build/phase9/05/original
"$(mise where python@3.12.16)/bin/python3" -B -m verification.runtime.controls.windows_data \
  --kind original --source "$run/source43" --log "$run/maven.log" \
  --exit-code "$(<"$run/maven.status")"
```

Linux arm64 원본에서 세 프로젝트가 각각 130/130·10/10·22/22였다. MyBatis → iBATIS 순서였고 입력 3개는 태그와 같았다. 실행 뒤 출력은 6,369,154바이트·LF 38,416개로 태그와 달랐다. 마지막 파일은 앞선 쓰기의 완전성을 입증하지 않는다. 전체 Maven 실패를 유지해 진단 종료도 1이었다. 종료 2는 입력 대조 오류다. 종료 0도 전체 시험의 엄격 판정은 아니다.

[Windows 격리 작업](../native/windows.md)에서만 사본을 정리하기 전 `--kind native --source <시험 루트> --log <work/test.log> --exit-code <result.json의 exit_code>`로 같은 항목을 확인할 수 있다. 시험 JVM의 실제 JDK 패치·UTF-8·`en_US`·`Asia/Seoul`, 모듈 기준 상대 경로 일치, 드라이브 내 경로 길이·읽기 전용 속성, 첫 오류 단계와 실행 순서를 같은 작업에서 대조한다. 출력 파일을 지워 보거나 기존 DB에 연결하지 않는다. 원시 로그·XML·경로·파일 내용은 반출하지 않는다. 요약 JSON만 남은 작업에서 이 정보는 복원되지 않는다.

## 후속 두 모듈의 판정

[JPA POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.data.jpa/pom.xml#L27-L31)과 [Batch POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Batch/org.egovframe.rte.bat.core/pom.xml#L32-L35)은 각각 Data Access에 직접 의존한다. 두 `reactor-skipped`는 **프로젝트 미실행**이다. 32건을 Windows 시험 건너뜀·실패·통과 어느 쪽에도 더하지 않는다.

- **JPA:** 같은 Windows 전체 실행에서 선행 성공 뒤 `CrudTest` 4, `SimpleTest` 3, 조회·관계·페이징 각 1의 XML 5개·10건을 확인한다. 누락이나 HSQL 초기화 오류는 별도 기록한다.
- **Batch:** 같은 조건에서 기본 XML 13개·22건을 확인한다. 인덱스 파일 입출력과 `EgovShellScriptStepTest`의 작업 설정(기본 Unix 명령, Windows 예시는 주석)을 개별 사례로 구분한다. 기본 선택 밖의 `*Tests.java` 19개나 Beta-2 결과를 포함하지 않는다. 각 모듈의 성공은 자체 리액터 성공과 누락·실패·오류·건너뜀 0이 함께 필요하다.
