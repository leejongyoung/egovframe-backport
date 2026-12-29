# Phase 11 · 공식 수정판 적용 판단과 Phase 12 계획

**2026-12-29 KST · 비공개 · 4.3.2와 5.1.0-Beta-2 모두 보류(HOLD).** 공개 Boot 4.1.3·4.1.4로 의존성만 바꾸면 기존 소비자는 컴파일되지 않습니다. 코드를 바꾼 사본에서는 두 판 모두 기존 27건이 통과했습니다. **기존 계열의 수정판을 적용한 결과가 아니라, 별도 전환안을 검토할 근거**입니다. `egov.3`은 검토 차수이며 채택·제출·배포 승인이 아닙니다.

## 01–08 · 4.3.2에서 복원한 범위

- **01–03** [Ant 1.7.0·JDK 8 재구성](../verification/runtime/validation/README.md)에서 validation 클래스 418개 모두 경로·클래스 버전이 같았습니다. 센터와 바이트가 같은 209개, 다른 209개의 집합은 기존 `javac -g`와 같습니다. [차이 분류](../verification/runtime/validation/options.md)상 디버그 표만 다른 것은 14개입니다. [FieldChecks 조립 절차](../verification/runtime/fieldchecks/README.md)는 조립 영수증과 MVC 두 클래스의 출력을 연결합니다. 센터의 실제 빌드 명령은 미확인입니다.
- **04–05** 아래 1차 대조군에서 [Windows 조건부 4건](../verification/runtime/windows/line43.md)은 **4/4 통과**했습니다. 같은 파일 모듈에 다른 오류 1건과 건너뜀 5건이 남았습니다. [데이터 접근](../verification/runtime/controls/windows-data.md)은 128/130으로, MyBatis `ParameterMapTest` 96·120행에서 `BadSqlGrammarException` → `HsqlException`이 발생했습니다.
- **06** [같은 14건에서 하나씩 변경](../verification/runtime/controls/factors.md)하자 XSD는 12건, 홈 경로와 외부 스트림은 각각 1건만 통과로 바뀌었습니다. 원본과 세 사본 모두 다른 실패가 남아 Maven 종료 1이었습니다.
- **07–08** [Linux arm64 서비스 대조군 두 번](../verification/runtime/services/README.md)의 사례 ID 1,957개와 결과가 같았습니다. 각각 31개 프로젝트 성공, **1,953건 통과·Windows 조건부 4건 건너뜀**입니다. [기본 메서드 614개](../verification/runtime/tests43.md) 중 XML에 없는 수는 Git 원본 79 → validation 보충본 26 → 시험 세 곳 수정·서버 네 종류까지 포함한 사본 0입니다. Windows 통과분을 더해 전체 통과로 바꾸지 않습니다.

## 09–16 · 45 · 격리한 전체 시험의 전후 비교

[10차 원본 #52468091367](phase10.md) → [비공개 1차 대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서 **Maven 성공은 0/6 → 1/6**입니다. 검증 커밋 `5c039e6f5f0d9a9e0f9d8dd20c14854052443c33`의 [ZIP 6개 해시](../verification/runtime/native/runs.csv)를 대조했습니다. [세 OS의 루트 시험](../verification/runtime/native/README.md)에서 4.3.2는 시험 세 곳만, Beta-2는 외부 URL 입력만 바꿨습니다. validation 보충과 서비스 추가는 없습니다.

| 계열 | OS · x64 | 원본 통과 / 기록 | 1차 대조군 통과 / 기록 | 1차 실패 / 오류 / 건너뜀 |
| --- | --- | ---: | ---: | ---: |
| 4.3.2 | Windows Server 2025 | 1,812 / 1,846 | 1,826 / 1,846 | 1 / 14 / 5 |
| 4.3.2 | Ubuntu 24.04 | 1,848 / 1,878 | 1,888 / 1,904 | 1 / 11 / 4 |
| 4.3.2 | macOS 15 Intel | 1,848 / 1,878 | 1,888 / 1,904 | 1 / 11 / 4 |
| Beta-2 | Windows Server 2025 | 2,816 / 2,827 | 3,094 / 3,104 | 1 / 1 / 8 |
| Beta-2 | Ubuntu 24.04 | 2,821 / 2,827 | **3,099 / 3,104** | **0 / 0 / 5** |
| Beta-2 | macOS 15 Intel | 2,697 / 2,710 | 3,092 / 3,104 | 0 / 7 / 5 |

분모는 해당 실행의 XML 사례 수입니다. 선행 실패로 생략한 프로젝트는 분모에 없습니다. [여섯 쌍의 비교기](../verification/runtime/native/comparison.md)는 같은 OS·계열끼리만 대조합니다. **원본·1차 대조군·추가 진단은 합산하지 않으며** 원본 집계에 없는 오류 지점을 대조군에서 소급하지 않습니다.

- **09–11** Beta-2에서 [UTF-8 메모리 입력](../verification/runtime/controls/beta-offline-io.md)을 쓰자 [파일 모듈](../verification/runtime/controls/windows-files.md)의 실패·오류는 세 OS 모두 0건이었습니다. 건너뜀은 Windows 8건, 나머지 각 5건으로 OS 조건과 일치했습니다. [Windows Batch](../verification/runtime/controls/windows-batch.md)는 169/171로 쓰기 재시도 시험의 오류와 구분자 파일 안내문 시험의 실패가 남았습니다.
- **12–15** macOS Intel의 [AI core](../verification/runtime/controls/macos-ai.md)는 134/134였지만 [Reactive](../verification/runtime/controls/macos-reactive.md) 1건·[Boot Logging](../verification/runtime/controls/macos-logging.md) 5건·Excel 1건에서 오류가 났습니다. [Excel·MVC·AI 연동 두 모듈](../verification/runtime/beta-coverage.md)은 Windows와 Linux 각 394/394, macOS 393/394입니다. AI core의 원본 실패가 해결됐다는 뜻은 아닙니다.
- **16** [별도 Linux arm64 격리 실행](../verification/runtime/beta-services/README.md)에서 기본 사본은 3,099/3,104였습니다. Windows 조건부 5건 외에 POM에서 시험을 끈 프로젝트가 4개입니다. 이를 켠 서비스 사본에서는 선행 시험 163건을 제외한 네 모듈이 **37/37** 통과했습니다.

### 추가 진단에서 확인한 원인

[비공개 진단 #52477356831 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 **세 작업 모두 Maven 실패**입니다. [원본 6개·시험 대조군 6개·추가 진단 3개의 ZIP과 커밋](../verification/actions.md)을 구분했습니다. 제품 코드나 네트워크 허용 범위는 바꾸지 않았습니다.

| 별도 실행 | 통과 / 기록 | 무엇이 남았나 |
| --- | ---: | --- |
| Windows 4.3.2 | 1,826 / 1,846 | 조건부 4/4 통과. MyBatis 두 건은 `PreparedStatement.execute` 단계, VFS는 `resolveFile` 단계입니다. HSQL의 세부 원인은 미확정입니다. |
| Windows Beta-2 | 3,095 / 3,104 | writer를 닫은 뒤 Batch 170/171로 재시도 오류가 사라졌습니다. 안내문의 `file:./inputs/csvData.csv`를 일반 경로로 해석하며 콜론에서 `InvalidPathException`이 났습니다. |
| macOS Intel Beta-2 | 2,981 / 2,987 | Mockito 시작 계측 후 Reactive 16/16·Boot Logging 17/17·Excel 65/65입니다. AI core는 `linkPatternsAreLinear` 55행에서 3초를 초과해 133/134였습니다. 연동 두 프로젝트는 실행되지 않았습니다. |

## 17–24 · 유지보수와 공개 전환의 선택

**17–22** 4.3.2 / Beta-2 순으로 [Framework 5.3](../reviews/framework-53.md)·[6.2](../reviews/framework-62.md)는 16/19건, [Security 5.8](../reviews/security-5.md)·[6.5](../reviews/security-6.md)는 4/4건, [Integration 5.5](../reviews/integration-5.md)·[6.5](../reviews/integration-6.md)는 11/15건입니다. 동일 계열 수정판은 구독용으로 접근·사용 권한이 확인되지 않았습니다.

**23** [계열별 검토 단위 69건](../reviews/coverage.md) 중 공개 수정판 번호가 [Boot가 가져오는 제품 BOM](../compatibility/upgrade.md)과 정확히 같고 대상 모듈·지원 기간 조건을 만족한 것은 4.1.3에서 **54건**(24+30), 4.1.4에서 **15건**(7+8)입니다. 두 판을 합친 조치 실적이 아닙니다. 더 높은 버전의 반영 근거는 따로 확인해야 합니다. [Boot 자체 권고](../reviews/boot.md)도 별도입니다.

**24** [기존 공통 소비자](../verification/transition/README.md)는 두 공개판 모두 `SecurityTest.java` 60·61·67행의 `check` 호출에서 컴파일 실패했습니다. [별도 사본](../verification/transition/public-api.patch)에서 `authorize`로 옮기고 버전·네임스페이스 단언을 조정하자 같은 ID **각 27/27**이 통과했습니다.

## 25–32 · 실제로 바꿔야 하는 것

| 작업 | 실측과 적용 범위 |
| --- | --- |
| 25 · 26 세대 전환 | [4.3.2 Framework 시험](../verification/transition/java/)은 Java 8·17에서 각 7/7이지만 공개판 Spring Core의 클래스 버전 61은 Java 8에서 컴파일·실행할 수 없습니다. [제품 소스](../compatibility/servlet-migration.md)에서 4.3.2의 `javax.servlet` 참조 파일은 25개, Beta-2의 `jakarta.servlet` 참조 파일은 27개입니다. |
| 27 외부 WAR | [Servlet 6.1 WAR](../verification/transition/war/README.md)는 4.1.3·Tomcat 11.0.27과 4.1.4·Tomcat 11.0.30에서 각 1/1, 정상·없는 경로 200/404였습니다. 4.1.4는 브라우저에서도 `서울`을 확인했습니다. |
| 24 · 28–31 새 소비자 | [기동·버전 2건, JDBC 자동설정 이동 2건, Security Access 3건, 인증·인가 2건, 메시지 흐름 3건](../verification/transition/README.md)이 공개판별 **12/12** 통과했습니다. 기존 인가 클래스를 유지하려면 [별도 의존성](../verification/transition/access/README.md)이 필요합니다. 센터 스타터 전체를 이식한 결과는 아닙니다. |
| 32 복구 | [공개 Boot 3.5.16 → 4.1.4 → 3.5.16](../verification/transition/rollback/) 세 단계에서 최초 실행 파일·설정 복구와 이력 연속성을 확인했습니다. 센터판이나 운영 DB 복구 시험은 아닙니다. |

## 33–40 · 재빌드와 공급망

- **33–35** [4.3.2 `fdl.logging`](../artifacts/reproduction43.md)은 JDK 17 재컴파일로 클래스 5개가 모두 센터와 같아졌습니다. [Beta-2 재포장](../artifacts/reproduction51.md)은 매니페스트 31/31 일치, ZIP 외부 속성 차이 1,115 → 15개였습니다. [시각·권한·순서·생성 정보 분리](../artifacts/jar-delta.md)는 진단입니다. **원본 재빌드와 센터의 전체 SHA-256 일치는 0/58**이며 4.3.2 MVC 미생성은 분모 밖입니다.
- **36–38** [Maven·Gradle](../verification/gradle/trees.md)의 공통 시험 의존 경로는 58개·63개로 도구 간 차이 0건입니다. 로컬과 보관한 Actions의 [CycloneDX·SPDX 대조](../sbom/pair.md)에서 계열별 JAR 23개·25개의 추가·제거·버전 변경·해시 충돌은 없었습니다. 시험용 명세이며 [재빌드 관측서](../artifacts/attestation.md)는 두 건 모두 미서명입니다.
- **39–40** [네 태그 관리 모듈 322개](../upstream/permissions.md)를 근거별 25묶음으로 분류했습니다. [소스 JAR의 NOTICE 미발견 319개와 JPA 제목 버전 차이](../upstream/notice-audit.md)는 [공급자 확인 사항](rights-request.md)입니다. 위반 판정이 아니며 소스 대응·라이선스·재배포 세 항목 충족은 **0/322**입니다.

## 41–44 · 46–47 · 기여와 후보 진입

**41–44** 공식 [#497](review-497.md)·[#508](review-508.md)은 리뷰 대기입니다. [#503 문안](issue-503.md)은 소스와 수정 기록의 연결을, [#505 문안](issue-505.md)은 앱용 부모와 스타터를 구분해 지원 조합을 묻습니다. [README 제안](readme-change.md)은 `main`의 `89b47b26`에서 한 파일 7줄 추가, 나머지 1,654개 파일 불변을 확인했습니다. [센터 문의](supplier.md)는 #503과 중복 발송하지 않습니다. [문서별 동의](reviews.md)와 [최종 승인](approval.md) 전에는 제출·발송하지 않습니다.

**46–47** [현황판](candidate-board.md)과 [내부 후보 판정](candidate.md)에 같은 원본 재빌드·공통 시험·권리 자료와 공개판 전환 실측을 지정했습니다. 두 `--strict` 명령 모두 **종료 1(보류)**이었습니다. 현황판에서 중복을 뺀 사유는 11건(근거 확인 6·별도 결정 5)입니다. 여섯 OS·계열 조합의 전후 비교는 별도 표시하며 후보 판정을 바꾸지 않습니다. 아래 [원본 기준](phase10.md)의 누락·불일치나 독립 승인을 시험 사본으로 대신할 수 없습니다.

| 계열 | 센터 대조 / 대상 JAR | 전체 해시 일치 / 대조 | 핵심 권고 독립 승인 | 해당 태그 권리 충족 |
| --- | ---: | ---: | ---: | ---: |
| 4.3.2 | 27/28 | 0/27 | 0/31 | 0/84 |
| 5.1.0-Beta-2 | 31/31 | 0/31 | 0/38 | 0/99 |

## 48 · Phase 12 결정 순서

1. **유지할 조합을 먼저 정합니다(01–03·17–23·39–44).** 4.3.2는 Java 8·Boot 2.7.18, Beta-2는 Java 17·Boot 3.5.16을 기준으로 센터 수정 커밋·빌드 명령·배포 해시와 사용 권한을 연결합니다. 근거가 없는 수정판은 반입하지 않습니다.
2. **시험 변경과 제품 변경을 분리합니다(04–16·45).** Windows의 매퍼·파일 경로·Batch, Intel macOS의 AI·시험 계측을 각각 한 조건씩 대조합니다. 같은 태그·OS에서 사례 ID, 오류, 미실행, 건너뜀을 함께 비교합니다. 네트워크 격리와 기존 단언을 유지하고 다른 실행의 통과분으로 빈칸을 채우지 않습니다.
3. **공개 전환은 Beta-2 스타터 한 곳부터 판단합니다(24–32).** 한 Boot BOM을 고정해 JDBC 설정 이동과 인가 의존성을 실제 스타터에 적용한 사본에서 기동·인증·메시지·WAR·복구를 다시 확인합니다. 4.3.2는 Java 17과 Servlet 6.1을 수용할 앱만 별도 전환 대상으로 검토합니다.
4. **같은 후보 파일로 다시 판정합니다(33–40·46–47).** 원본 누락과 해시 차이를 해소하고 후보의 SHA-256·SBOM·서명된 출처, 권고별 독립 승인과 파일별 권리를 대조합니다. 미확인 항목이 있으면 보류합니다. 엄격 검사를 통과해도 이식 차이·회귀의 독립 검토와 채택·외부 전달·배포 결정은 각각 별도입니다.
