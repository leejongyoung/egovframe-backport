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

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 같은 세 수정안으로 두 예외를 다시 관측했다. 두 스택 모두 `PreparedStatement.execute`가 포함된 `sql-execute` 분류다. SQL 준비·바인딩 오류 표식은 없었다. **과거 진단에 SQLState·공급자 번호는 없다.** 구문 오류로 확정하지 않는다. JPA·Batch는 두 실행 모두 미실행이다.

## 12차 · 두 삽입에만 진단 추가

[실제 매퍼](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/resources/META-INF/sqlmap/mappers/testcase-parametermap.xml#L6-L37)의 `empParam` 8개와 자리표시자 8개는 [HSQL 테이블](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.dataaccess/src/test/resources/META-INF/testdata/sample_schema_ddl_hsql.sql#L16-L29)의 열 순서·형식(숫자 5·문자 2·날짜 1)과 맞는다. 기본 키는 필수이고 급여 검사와 부서 외래 키가 있다. 나머지 열은 NULL을 허용한다. 두 메서드는 각각 `@Before`에서 DDL과 초기 데이터를 먼저 읽는다. 기본 DB는 메모리 HSQLDB 2.7.3이다. 이 정적 대조만으로 과거 실행 시점의 DB 상태를 알 수 없다.

[시험용 수정안](windows-sql.patch)은 `ParameterMapTest`의 두 삽입만 감싼다. `RuntimeException`부터 원인을 최대 12개 따라가 첫 `SQLException`의 SQLState(영대문자·숫자 5자리)와 부호 있는 32비트 오류 번호만 고정 메서드명과 함께 한 줄로 남기고 **같은 예외를 다시 던진다**. 조회·단언·트랜잭션·제품은 바꾸지 않는다. `insert: null`은 표식 없음, `insert` 안의 `null`은 해당 항목 미확인이다. 오류 번호 0은 미확인과 다르다. SQL·바인딩 값·예외 본문·경로를 요약에 넣지 않는다.

## 13차 · 실제 삽입 후 여덟 열 조회 비교

보관한 Windows x64 대조군과 추가 진단 ZIP을 각각 원장과 다시 대조했다. **각각 128/130, 오류 2, 종료 1**이다. 대조군에는 실행 단계가 없고 추가 진단에만 `sql-execute`가 있다. 두 자료 모두 조회 성공·SQLState·공급자 번호를 확인할 수 없다. 이번 Windows 네이티브 재실행 결과가 아니다.

선별 비교에서는 양쪽 모두 같은 `ParameterMapTest`의 초기화·삽입·키 조회와 기존 단언을 유지한다. 일반 입력은 날짜·금액을 포함해 여덟 열을 비교한다. 일부 열을 비운 입력에도 동일한 `checkResult`를 적용해 사번, 이름 `blank`, 빈 직무 문자열, 수당 `-99999`가 그대로이고 관리자·입사일·급여·부서가 NULL인지 확인한다. 이름과 수당은 NULL 대체 규칙이 아니다. 진단 사본만 삽입 예외를 계측한다. 두 사본 모두 조회 단언 뒤 사례별 표식을 남긴다. `readback: "8/8"`은 **같은 트랜잭션 안**의 대조 성공이며 커밋 후 재조회나 전체 모듈 성공은 아니다. 표식 없는 과거 XML은 `readback: null`이다.

```bash
# 2026-12-29 KST 보관 자료: 원장 ZIP 해시·시도·태그·사례·진단 분류 대조, 각각 종료 1
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data \
  --control-artifact build/phase11/hosted-NO5kPZz7/52474598740/control-windows-line43-1.zip
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data \
  --artifact build/phase11/hosted-NO5kPZz7/52477356831/diagnostic-windows-line43-1.zip

# Linux arm64 선별 비교: 같은 태그·조회 단언에서 삽입 계측 전 → 후
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data --compare
# 별도 음성 대조: 양쪽 모두 같은 트랜잭션에서 동일 삽입을 한 번 더 시도
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data --compare --duplicate
```

[기존 격리 비교와 같은 준비물](factors.md)을 사용한다. 현재는 `build/phase15/17` 아래 임시 폴더에 태그 아카이브와 시험 파일을 준비한다. 두 실행 모두 입력은 읽기 전용이며 로컬 이미지·`--pull=never --network=none`·Maven `-o -fae clean test`·JDK 8을 사용한다. `psl.dataaccess`와 선행 모듈을 빌드하되 MyBatis 클래스 하나만 지정한다. 매퍼·DDL·초기 데이터·JDBC 설정의 SHA-256을 소스와 `target/test-classes` 양쪽에서 대조한다. Maven 로그는 컨테이너 임시 공간에만 두고 XML은 비공개 파이프로 읽는다. 음성 대조의 키 중복은 Windows 원인 추정에 쓰지 않는다.

Windows는 [전용 격리 작업](../native/windows.md)의 `line43` x64에서 원본과 Maven 검증 및 `BASE/work/repo` 준비가 끝난 뒤 같은 작업 안에서만 `python -B -m verification.runtime.controls.windows_data --windows-compare`를 사용한다. 기존 `BASE/objects.git`에서 두 사본을 다시 추출하고 각자 별도 캐시·홈·임시 공간에서 WFP 격리와 바인드 차단 확인 후 오프라인으로 실행한다. 두 JVM의 OS·아키텍처·JDK 패치·UTF-8·`en_US`·`Asia/Seoul`을 대조한다. 원시 로그·XML은 반출하지 않는다. `--sql-xml <XML> --exit-code <Maven 종료 코드>`는 단건 판독용이며 독립적인 Windows 실행 증명이 아니다.

선별 진단 종료 0은 두 건 모두 통과, 1은 실패·오류·건너뜀(음성 대조도 실패 유지), 2는 입력·실행·근거 불일치다. 두 사례가 모두 있어야 하며 XML 집계·JVM·선택자·Maven 종료와 대조한다. 전체 모듈이나 다른 OS의 결과와 합산하지 않는다. **HOLD 유지.**

## 14차 · Windows x64 반복 판정

**2026-12-29 KST · 새 Windows 실행은 미실행이다.** Windows x64 러너가 없어 세 보관 ZIP을 원장과 다시 대조했다. 세 작업 각각 Data Access 128/130, 오류 2, Maven 종료 1이었다. 원본에는 사례 목록이 없어 `cases: null`이다. 대조군·추가 진단에서만 다음 오류 ID가 일치했다. `sql-execute`는 추가 진단에서만 확인됐다. 과거의 삽입 반환·8열 일치 근거는 없으며, `native_repeat: null`을 재실행 성공으로 세지 않는다.

**2026-12-30 BILLING 정정 후 재실행.** 원본 실행 52710166389(커밋 `b2c6606`)의 `line43` Windows는 과거 원본과 같은 통과 1,812/1,846·오류 2·종료 1이다. 대조군 진단 실행 52712635527(커밋 `60e0aec`)의 `line43` Windows도 과거 진단과 같은 통과 1,826/1,846·오류 1·종료 1이다. 두 조합 모두 Data Access 128/130을 유지한다. 근거 `build/phase16/16`·원장 행 추가. Windows 러너 미배정 기록은 해소됐다.

- `org.egovframe.rte.psl.dataaccess.mybatis.ParameterMapTest#testParameterMapInsert`
- `org.egovframe.rte.psl.dataaccess.mybatis.ParameterMapTest#testParameterMapInsertWithNullValue`

```bash
# 저장소 루트에서 원본 → 대조군 → 추가 진단 ZIP 순으로 지정한다. 보관본 판독 종료 1.
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data --archives \
  build/phase10/hosted-M3p5dBem/52468091367/original-windows-line43-1.zip \
  build/phase11/hosted-NO5kPZz7/52474598740/control-windows-line43-1.zip \
  build/phase11/hosted-NO5kPZz7/52477356831/diagnostic-windows-line43-1.zip

# 별도 Linux arm64 대조군. Windows 실행을 대체하지 않는다.
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data --compare --repeat
```

Windows에서는 위의 격리 작업 안에서만 `python -B -m verification.runtime.controls.windows_data --windows-compare --repeat`를 사용한다. 두 차례 각각 기본 사본과 삽입 예외 진단 사본을 새로 풀어 총 네 번 실행한다. 두 차례의 OS·아키텍처·JDK 패치와 매회 선별한 두 ID를 확인한다. `--duplicate`는 이 반복과 달리 Linux에서 중복 키를 유도한다.

- `insert_status: "returned"`는 매퍼 호출이 반환됐다는 뜻이다. 삽입 시작 뒤 반환 전 오류와 반환 뒤 조회 오류를 구분한다. 시작 표식이 없으면 `null`이다. **삽입 반환과 8개 열의 일치는 별개**다. 통과에는 호출 시작 → 반환 → `checkResult` 성공 순서가 필요하다.
- `matching_outcomes`는 한 차례 안에서 ID별 시험 상태·삽입 결과·8열 조회 결과가 두 사본 간에 같은지 표시한다. `stable`은 같은 사본의 두 차례를 비교하며 진단 사본의 SQLState·공급자 번호도 포함한다. 같은 오류가 반복돼도 종료 1이다. 네 번 모두 두 사례의 삽입과 8열 대조를 통과해야 종료 0이며, 격리·입력·근거가 맞지 않으면 종료 2다. 전체 Windows 회귀나 제출 승인은 아니다.

## 15차 · 성공한 ID까지 원본과 대조하기

전체 실행의 **Data Access·JPA·Batch**에 대해 각 `projects`의 `cases`는 Surefire XML에 실제로 있는 `모듈:클래스#메서드`와 결과다. `unreported`는 소스에 있지만 XML에 없는 ID, `skip_reasons`는 실제로 건너뛴 ID의 사유다. JUnit 조건 미충족 근거가 있으면 `assumption`, 없으면 `unverified`로 남긴다. 프로젝트 자체가 `SKIPPED`이면 사례를 만들어 넣지 않는다. `divergence`는 바뀐 ID별 `[원본, 대조군]`을 보여 주며 한쪽 XML에만 있으면 반대쪽은 `null`이다. 리액터 상태 변화도 별도 표기한다.

```bash
# 보관한 Linux arm64 전체 실행 두 건 판독. 원본 Maven 종료 1을 유지한다.
orig=build/phase9/05/original
ctl=build/phase13/13/services-90v6_vsd
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_data \
  --kind original --source "$orig/source43" --log "$orig/maven.log" --exit-code "$(<"$orig/maven.status")" \
  --control-kind services --control-source "$ctl/input/source43" \
  --control-log "$ctl/run/maven.log" --control-exit-code "$(<"$ctl/run/maven.status")"
```

위 두 실행은 Linux aarch64·JDK `1.8.0_504`에서 각각 **130 + 10 + 22 = 162건**을 통과했고 세 모듈의 ID·결과 차이는 없었다. 전체 Maven 종료는 원본 1, 서비스 대조군 0이다. `services`는 Validation 보충과 서비스가 있는 사본이며 Windows의 세 시험 수정 사본(`--control-kind native`)과 다르다. 서로 다른 소스 루트와 로그가 필요하고 OS·아키텍처·JDK가 다르면 비교를 거부한다. 두 MyBatis 메서드의 XML은 통과지만 삽입 반환·8열 대조 표식이 없어 `sql`의 두 값은 `null`이다. **과거 Windows ZIP의 128건에 성공 ID를 붙이지 않는다.**

실제 전송과 조회를 구분하려면 위의 Linux arm64 `--compare --repeat`를 쓴다. 이는 수정하지 않은 전체 실행과 달리 공통 계측 사본과 추가 진단 사본의 비교다. 태그의 시험 파일을 확인한 뒤 각 `source_sha256`이 두 사본 사이에서 다르고 같은 사본의 두 차례에는 같은지 확인한다. `divergence`는 한 차례 안에서는 `[기본, 진단]`, 반복 결과에서는 사본별 `[첫째, 둘째]` 순서다. 오류가 같은 ID에서 반복돼도 삽입 반환·조회 일치 여부가 달라지면 차이를 표시한다. 신규 Windows 근거 없이는 **HOLD**다.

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

**2026-12-30 단계 2 호스팅 재실행.** 원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)와 대조군 진단 실행 52731499380(커밋 `19374a7`)이 완료됐다. 원본 `line43` Windows는 과거 원본과 같은 통과 1,812/1,846·오류 2·종료 1이다. 원장 9행 추가(`build/phase16/stage2-zip/`). 판정 HOLD 그대로다.
