# Phase 14 · 영속 DB 전환 결과와 Phase 15 결정 순서

**2026-12-29 KST · 비공개 · 4.3.2, 5.1.0-Beta-2, `egov.3` 모두 후보 진입 보류(HOLD).** 공개 Boot 4 이행판에서 기준판이 남긴 신청을 승인하고, 최초 WAR와 승인 전 백업으로 돌아가는 데 세 DB 모두 성공했다. 반면 4.3.2 원본은 MVC를 만들지 못했고, 두 계열에서 생성한 원본 JAR 중 센터와 전체 해시가 같은 파일은 **0/58**이다. 포털 전환을 더 시험할 근거는 생겼지만, 기존 계열의 원본 복원이나 배포 승인 근거가 되지는 않는다.

[Phase 13](phase13.md)의 두 포털은 각각 22/22건을 통과했고 H2에서 버전을 되돌렸다. 이번 **로컬 실측**은 새 빌드·실행을 뜻한다. **보관본 대조**는 과거 파일을 이번에 다시 읽은 결과다. Windows 및 Intel macOS에서 새로 실행한 시험은 없다. 아래 번호는 작업 번호이지 통과 건수가 아니다.

## 25–36 · 43 · 58 — 전환했다가 돌아오면 어떤 업무가 남는가

**25 PostgreSQL 17.6 · 26 MySQL 8.0.46 · 27 MariaDB 11.4.14** — 로컬 Docker에서 각각 한글 행을 저장하고 백업한 뒤 원본을 바꿨다. 각 DB의 기본 도구로 별도 DB에 복원해 원본과의 차이를 확인했다. 이어 [외부 Tomcat에 실제 WAR를 배포](../verification/transition/portal/persistent/war.md)해 아래 세 단계를 **DB마다 별도 JVM 세 번**으로 실행했다. Linux MySQL에서 기본 SQL의 `SECURED_RESOURCES`가 소문자 테이블과 맞지 않아 기동이 막혔다. 두 스타터에 실제 이름을 지정한 뒤 두 WAR를 새로 빌드해 세 DB를 모두 다시 시험했다.

| 단계 | 세 DB에서 공통으로 확인한 결과 |
| --- | --- |
| **29** 기준판에서 신청 → 이행판으로 전환 | 초기 5건에 신청 6번과 첨부를 추가했다. 이행판이 같은 `portal` DB에서 대기 중인 6번과 같은 파일을 읽었다. 승인 뒤 이력은 접수 → 첨부 → 승인, 집계는 대기 2·완료 4였다. |
| **30** 승인 전 백업 복원 | 기준판 종료 뒤 받은 백업을 새 `restored` DB에 복원했다. 앱 기동 전 업무 데이터 지문이 백업 시점과 같고 승인 후 원본과 달랐다. |
| **43** 최초 WAR와 복원 DB로 복귀 | 기준 WAR를 다시 빌드하지 않고 열었다. 6번은 대기로 돌아왔고 접수·첨부 이력과 파일은 남았다. 재승인 후 신규 신청 8번도 저장됐다. |

**복귀하면 백업 이후의 승인은 사라진다.** 이행판이 변경한 DB를 그대로 이전 판에 연결한 시험도, 이후 쓰기를 병합한 시험도 아니다. 합성 데이터와 일회용 DB를 사용했으며 운영 복구 시간이나 허용 손실량은 측정하지 않았다.

**2026-12-30 공유 DB 전환 · 장애 복귀 실측(`build/phase16/live/run-fvoum8g3`).** [포털 전환·복귀 시험](../verification/transition/portal/README.md)에서 JDK 21·25 × PostgreSQL 17.6·MySQL 8.0.46·MariaDB 11.4 여섯 조합을 각각 실행했다. 여섯 조합 모두 공유 DB 복귀 **6/6**, 배포 보류, 손실·중복 0건, 변경 1건이다. 조합별 복귀 시간(JVM 중단 → 기준판 조회)은 114.189~179.129ms다. [검토서](candidate.md)·[현황판](candidate-board.md)에 `--live-run`을 지정하면 이 관측이 반영된다. 이 시험도 판정(HOLD)을 바꾸지 않는다.

[포털 업무 시험](../verification/transition/portal/README.md)은 JDK 17·H2에서 다음 동작을 확인했다. 세 DB에서 이 시험 전부를 반복한 것은 아니다.

- **28 스키마 이행** — 버전이 기록된 1판에서 2판으로 신청·권한·번호를 보존했다. 이미 이행한 DB는 다시 초기화하지 않고, 기존 데이터에 버전 정보가 없거나 필수 제약이 빠지면 기동을 막는다.
- **31 동시 접속 · 32 중복 신청과 동시 승인** — 신청자 둘과 승인자 한 명의 세션을 분리했다. 같은 제목도 별개 신청이지만 같은 신청자의 같은 `requestKey` 재사용은 409다. 두 승인이 경합해도 상태 변경과 승인 이력은 한 번만 남는다.
- **33 첨부 · 34 Excel** — 본인의 대기 건에 1 MiB 이하 파일 하나만 올릴 수 있고 승인 후에도 본인과 승인자가 내려받을 수 있다. `.xlsx`는 역할별로 내보내고 제목 1~500개를 새 신청으로 일괄 등록한다. 잘못된 행이 있으면 앞 행까지 취소한다.
- **35 정기 집계 · 36 감사** — 기본 한국 시간 자정의 예약 실행과 승인자의 수동 실행은 당일 한 행에 전체 대기·완료 건수를 갱신한다. 접수·첨부·승인과 각각의 감사 기록은 같은 트랜잭션에서 확정하거나 취소한다.

**58 [WebKit 화면 3장과 사용 순서](../verification/transition/portal/screens/README.md)** — 별도 H2 미리보기에서 이행판(1366×930)의 Excel 5건을 내려받아 새로 5건을 신청했다. 이어 신청 11번에 한글 파일을 첨부하고 승인했다. 집계는 대기 7·완료 4, 다시 받은 86바이트는 원본과 일치했다. 기준판 모바일 폭(390×860)에서도 집계를 실행했다. 두 폭 모두 가로 넘침이 없었다. 실제 휴대기기 시험이나 위 DB 복귀 화면은 아니다.

## 37–42 · 44 — 공개 Boot 4로 바꿀 수 있는 범위는 어디까지인가

**37 [전환 자동화](../verification/transition/portal/upgrade.md)** — 같은 앱 소스에 Beta-2 기준 스타터 네 개와 이행 사본 네 개를 각각 연결했다. 공통 시험 메서드는 두 판에서 같고 실패·오류·건너뜀은 모두 0건이다. [WAR 의존성](../sbom/portal-dependencies.md)은 추가 16·제거 5·버전 변경 41건이다. [스타터](../verification/transition/starters/README.md)의 Access·Security가 버전만 올리면 컴파일되지 않는다는 기존 결과는 그대로다.

| 공개 Boot | 외부 Tomcat / Servlet | 공통 시험 | WAR 내장 / 시험 경로 전용 JAR | 기동(ms) | RSS 전 → 후(KiB) | 목록 응답 중앙값(ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 3.5.16 기준 | 10.1.55 / 6.0 | 54/54 | 63 / 33 | 1,153.418 | 292,560 → 293,120 | 2.528 |
| 4.1.4 이행 | 11.0.30 / 6.1 | 54/54 | 74 / 36 | 1,112.127 | 287,056 → 287,184 | 2.498 |

- **38 [JDK 17·21·25](../verification/transition/portal/jdks.md)** — 두 판의 별도 기동·로그인 6/6이다. 21·25에서 전체 회귀나 DB 전환을 반복한 결과는 아니다.
- **39 [Jakarta](../verification/transition/portal/jakarta.md)** — 판마다 앱·스타터·프레임워크와 컨테이너에서 선별한 클래스 94개를 읽었다. WAR 쪽 Jakarta 참조 타입은 같은 13종, 구 API 참조는 0개다. Java SE의 `javax.sql`은 전환 대상이 아니다.
- **40 Spring Security · 41 Jackson 2·3** — 로그인 시 세션 교체, CSRF, 권한 회수 후 기존 세션의 작업 거부를 확인했다. [응답 대조](../verification/transition/portal/src/test/java/org/egovframe/backport/portal/PortalErrorsTest.java)에서는 세션·공지·신청·이력의 공개 필드, 한글과 정수 ID, 오류의 `type: about:blank`를 확인했다.
- **42 외부 배포** — 두 Tomcat에서 [실제 WAR를 내린 뒤 404, 재배포 뒤 이전 세션 거부](../verification/transition/portal/src/test/java/org/egovframe/backport/portal/ExternalWarTest.java)를 확인했다. DB 복귀 판정에는 이 시험 외에 43번 기록이 필요하다.
- **44 [기동·메모리·응답](../verification/transition/portal/measure.md)** — 표의 마지막 세 열은 외부 WAR가 아니라 macOS arm64·JDK 17·내장 Tomcat·H2에서 기준 → 이행 순으로 JVM을 한 번씩 띄운 값이다. 첫 조회 후와 추가 5회 후의 RSS, 예열을 뺀 순차 조회 5회의 중앙값이다. 운영 부하나 두 판의 성능 우열을 판정하지 않는다.

## 07–14 · 45–48 — 원본에서 같은 JAR을 만들었는가

**2026-12-30 미착수 그룹 재실행.** 그룹 09~13을 각 문서 명령 그대로 다시 돌렸다: [Ant 릴리스](../verification/runtime/validation/ant/release.md) `build/phase16/09/run-kgC4UQO7`(원본 Ivy 중단·사본 JAR 생성, 클래스 209/418·리소스 3/10), [입력 대조](../verification/runtime/validation/ant/inputs.md) `build/phase16/10/run-y9rNakE8`(조건별 변경 0·418·333·335·418개), [전체 검사](../verification/runtime/fieldchecks/README.md) `build/phase16/11/full-jkYY64np`(검사 통과·테스트 7건 OK), [MVC 리액터](../artifacts/fieldchecks.md) `build/phase14/12/run-zym7gdjn`(원본 종료 1·복원본 5/5), [읽기 전용 재현](../artifacts/mvc-delta.md) `build/phase16/13/run-HI7ceqJC`(HOLD·클래스 9개·메서드 3개). 판정은 HOLD 그대로다.

**14 [4.3.2 독립 반복 빌드](../artifacts/reproduction43.md)** — 새 macOS 원본 두 번 모두 MVC 미생성·종료 1이다. 누락 클래스를 독립 조립해 넣은 파생본 두 번은 모두 종료 0이다. 파생본은 **빌드 장애를 좁힌 대조군**이지 원본을 대체하지 않는다.

| 비교 대상 | A ↔ B 전체 해시 일치 / 대상 | 센터와 전체 해시 일치 / 생성 | 센터와 ZIP 표준화 후 일치 / 생성 |
| --- | ---: | ---: | ---: |
| 4.3.2 원본 | 27/28 | 0/27 | 0/27 |
| 4.3.2 Validation 보충본 | 28/28 | 0/28 | 0/28 |
| Beta-2 macOS 전체 빌드 보관본 | 31/31 | 0/31 | 0/31 |
| Beta-2 [Phase 13 Linux 독립 컴파일](../artifacts/reproduction51.md) 보관본 | 31/31 | 0/31 | 31/31 |

- **07 [Validation 구성](../artifacts/validation-sources.md) · 08 [조립 경로](../verification/runtime/validation/README.md)** — Git 모듈에는 POM과 리소스 10개만 있다. 센터 클래스 418개의 `SourceFile`을 Java 314개에 연결했다. 생성 표시 11개는 ANTLR 3개·JavaCC 8개다. 보관 원본은 418개 누락, 조립본은 경로·major 418개 일치, 바이트 일치 209개다. 파일명만으로 원본 소스 개정판은 확정할 수 없다.
- **09 [Ant 릴리스 절차](../verification/runtime/validation/ant/release.md)** — 새 Docker 실행에서 원본은 Ivy `resolve` 등록 중 종료 1이었다. 공통 타깃을 바꾼 사본은 일반 246·tiger 67·마지막 1개 순으로 컴파일해 JAR을 만들었다. 센터와 클래스 209/418·리소스 4/10만 같았다.
- **10 [컴파일러·JDK·디버그 옵션](../verification/runtime/validation/ant/inputs.md)** — 새 여섯 조건을 두 번씩 측정해 각 조건 안에서는 결과가 같았다. 기준 `javac -g` 대비 실행 JDK만 바꾸면 0개, ECJ로 바꾸면 418개가 달랐다. 지역변수·행 번호·소스 파일명 정보를 각각 빼면 333·335·418개가 달랐다. 이전 `javac 1.8.0_514`의 `-g`·기본·`-g:none`은 센터와 각각 209·84·0개 일치했다. 센터의 실제 도구·명령은 미확인이다.
- **11 [FieldChecks 의존성](../verification/runtime/fieldchecks/README.md) · 12 [MVC 리액터](../artifacts/fieldchecks.md)** — 참조를 따라 Validation 클래스 5개와 외부 JAR 11개를 연결하고 `validWhen`의 참·거짓 경로를 실행했다. JDK 8 `clean package -am`은 원본 종료 1, 재구성 사본 종료 0이다.
- **13 [MVC 클래스](../artifacts/mvc-delta.md)** — 세 대조군끼리는 29/29가 같고 센터와는 29/29가 달랐다. 공개·보호 선언 차이는 없었다. 명령을 정규화해도 2개 클래스의 3개 메서드에서 중복 `checkcast`와 합성 `$values()` 처리 차이가 남았다.
- **45 [포장 도구](../artifacts/build-environment.md) · 47 [매니페스트·Maven 정보](../artifacts/metadata.md)** — 센터 59개에 Maven JAR Plugin 3.4.1·JDK 규격 17이 표기됐다. 비교 가능한 원본 A·B 각각 내장 POM·속성 파일은 58/58, 매니페스트는 4.3.2 0/27·Linux Beta-2 31/31이 일치했다. Linux Beta-2는 압축 데이터 809/809도 같다. Maven 본체나 압축기 버전은 특정하지 못했다.
- **46 [ZIP 표준화](../artifacts/reproducibility.md) · 48 [독립 환경 대조](../artifacts/jar-comparison.md)** — 표의 마지막 열은 양쪽의 순서·시각·권한을 사후 통일한 계산값이다. 원본을 고치지 않았다. 별도로 Linux 빌드 **전** 복사 권한을 맞춘 기록과 macOS의 원본을 각각 두 벌씩 비교하면 네 벌 일치는 27/28·31/31이다. 이전 Linux 입력은 0/28·0/31이며 이미지 등도 달라 권한만의 효과로 볼 수 없다. Linux Beta-2 별도 컴파일과 재포장 간 31/31 일치는 독립 빌드 횟수에 더하지 않는다.

## 15–24 — 회귀 시험은 어디까지 다시 실행했는가

**2026-12-30 미착수 그룹 재실행.** 그룹 15·22·23·24를 각 문서 명령 그대로 다시 돌렸다: [서비스 대조](../verification/runtime/tests43.md) `build/phase16/15/run-ohPSgUXf`(통과 1,953건·종료 1), [오프라인 대조](../verification/runtime/controls/offline-io/README.md) `build/phase16/22/run-JtuJOnfc`(191개 ID·변경 1건), [세 OS 사례](../verification/runtime/native/cases.md) `build/phase16/23/run-uwT8hocF`(strict 종료 1·HOLD), [Beta-2 재집계](../verification/runtime/beta-coverage.md) `build/phase16/24/run-95PzWknR`(통과 3,099/3,104·서비스 37/37). 판정은 HOLD 그대로다.

| 새 Linux arm64 격리 실행 | 실제 통과 / XML 사례 | 남은 조건 |
| --- | ---: | --- |
| **15** [4.3.2 서비스 대조군](../verification/runtime/tests43.md) | 1,953/1,957 | Phase 13과 사례 ID·결과 일치. Windows 전용 `Assume` 4건 생략, 엄격 대조 종료 1 |
| **24** [Beta-2 기본](../verification/runtime/beta-coverage.md) | 3,099/3,104 | Windows 전용 5건 생략. 실행 ID·XML·사례 대조 일치, `--verify` 종료 1 |
| **24** [Beta-2 별도 서비스 사본](../verification/runtime/beta-services/README.md) | 37/37 | MongoDB·Redis·Cassandra 연동. 기본 시험의 분모 밖 |

**16–21의 Windows·Intel macOS 신규 시험은 미실행이다.** 아래 왼쪽은 과거 호스팅 작업의 원본 → 대조군 → 진단 순서다. 오른쪽의 다른 OS 결과로 미실행을 채우지 않았다.

**2026-12-30 호스팅 재실행 시도 기록.** 원본(`96f9c04`)·대조군(`20bfeca`) 빈 커밋 push와 재시도(시도 2)·재프로브(`d9c40d3`)까지 네 번 모두 **러너 미배정**(단계 0개·로그 없음·수초 내 실패)이다. 그룹 01의 결제 실패·지출 한도 차단과 같은 패턴으로 BILLING 정정이 필요한 상태다. 과거 호스팅 산출물 15개 ZIP은 원장 SHA-256과 전부 일치함을 다시 확인했다(`build/phase10/hosted-M3p5dBem`·`build/phase11/hosted-NO5kPZz7`). BILLING 해소 후 브랜치 push로 즉시 재실행할 수 있다.

**2026-12-30 BILLING 정정 후 재실행.** 원본 실행 52710166389(커밋 `b2c6606`, 6개 작업, 14분 17초)과 대조군 진단 실행 52712635527(커밋 `60e0aec`, 3개 진단 작업)이 완료됐다. 원본 6개 작업 모두 Maven 종료 1(기대 동작)이고 Windows 두 조합은 과거와 통과 수 일치, macOS 두 조합도 과거와 일치하며 Linux line43만 XML 138(과거 156)이다. 대조군 진단 중 두 Windows 조합은 과거 진단과 정확히 일치(4.3.2 1826/1846, Beta-2 3095/3104)하고 macOS line51은 과거와 달리 전체 통과(3099/3104, 종료 0)다. 원장 9행 추가(`build/phase16/16`)·판정(HOLD) 변화 없음.

**2026-12-30 BILLING 해소 확인.** 이후 푸시 실행 8건(커밋 `5dfe219`~`724c07e`)에서 Catalog·Java 검증이 배정·완료되고 있다. 최근 Java 검증 52728763707은 작업 9개 중 8개 통과·실패 0개다. 그룹 60 단계 2의 전제 조건인 호스팅 러너 배정이 해소됐다. Windows·Intel macOS 원본 반복(단계 2)과 공개판 전환 쓰기 정책(단계 3)은 각각 별도 결정이 필요하다.

**2026-12-30 단계 2 원본·대조군 실행 완료.** 원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)와 대조군 진단 실행 52731499380(커밋 `19374a7`)이 러너에 배정·완료됐다. 원본 6개 작업은 전부 Maven 종료 1(기대 동작)이고 시험 집계가 과거 원장과 전부 일치한다 — Linux line43 1878건(1848 통과·실패 2·오류 24·XML 156), Linux line51 2827건(2821·0·1·XML 326), macOS line43 1878건(원본과 동일), macOS line51 2710건(2697·1·7·XML 301), Windows line43 1846건(1812·2·27·XML 138), Windows line51 2827건(2816·1·2·XML 326). 대조군 진단은 과거 진단 두 OS와 정확히 일치(Windows 4.3.2 1826/1846, Beta-2 3095/3104)하고 macOS line51은 전체 통과(3099/3104, 종료 0). ZIP 아티팩트 9개를 내려받아 해시를 계산했고 원장에 9행을 추가했다(`build/phase16/stage2-zip/`, 커밋). 판정 HOLD는 그대로다.

| 항목 | 대상 OS 보관본 | 이번 로컬 대조와 한계 |
| --- | --- | --- |
| **16** [Windows MyBatis](../verification/runtime/controls/windows-data.md) | 세 번 모두 128/130. 진단에만 `sql-execute`, 원본 메서드 ID 없음 | Linux 4회 모두 2/2 반환·8열 확인. Windows 원인 미확인 |
| **17** [Windows VFS](../verification/runtime/controls/windows-vfs.md) | 진단 `resolve` 477행, 종료 1 | Linux에서 일반·절대 경로 실패, URI만 통과 |
| **18** [Windows Batch 경로](../verification/runtime/controls/windows-batch.md) | 169 → 169 → 170/171 | Linux 7개 읽기. Windows UNC 미실행으로 `--require-unc` 종료 1 |
| **19** [Batch 핸들 해제](../verification/runtime/controls/batch-close/README.md) | 위 Batch와 같은 기록 | Linux 원본 5/5·재시도 1/1·독립 8/8. Step의 14바이트 커밋·15바이트 초과 롤백 뒤 모두 해제. 별도 재시도 예외 경로에서는 열린 핸들을 `finally`로 정리 |
| **20** [Intel macOS Mockito](../verification/runtime/controls/premain/README.md) | 진단 Reactive 16/16·Boot Logging 17/17·Excel 65/65지만 전체 Maven 종료 1 | arm64에서 Intel 실행 조건 미충족으로 종료 2. 세 모듈을 함께 바꾼 과거 결과로 단독 효과를 확정할 수 없음 |
| **21** [Intel macOS AI Core](../verification/runtime/controls/macos-ai.md) | 133/134 → 134/134 → 133/134. 진단에서 링크 55행 3초 초과 | arm64 보관 두 묶음은 각 3회 134/134. 새 Intel 실행 요청은 종료 2 |

**22 [오프라인 대조](../verification/runtime/controls/offline-io/README.md)** — 보관본 191개 ID 중 `testIOUtils` 하나만 주소 해석 오류에서 통과로 달라졌다. 새 Linux 네트워크 차단 선별 시험은 6/6이다. **23 [세 OS 사례 ID](../verification/runtime/native/cases.md)** — 과거 15개 작업 XML 집계 36,869건 중 메서드 기록은 122건뿐이다. 세 OS 대조군에 공통으로 남은 기록은 4.3.2 16개(결과 동일 12개), Beta-2 0개다. 36,747건이 미보관이므로 전체 동일성은 미확인이다.

## 01–06 — 호스팅과 로컬 검증을 구별할 수 있는가

- **01 [Actions 제한](../verification/actions-usage.md)** — 비공개 PR #13과 병합 후 `main`의 실행 4개를 다시 조회했다. 작업 20개 중 결제 실패 또는 지출 한도로 배정 전 차단 19개, 조건상 생략 1개, 러너 실행 0개다. 청구액은 미확인이며 설정 변경·재시도는 하지 않았다.
- **02 [로컬 CI](../verification/local-ci.md)** — 저장소 루트에서 `mise exec python@3.12.16 -- python -B -m tools.local_ci --check-parity`는 Catalog 명령 20개와 업로드 경로 7개만 대조한다. 옵션 없이 실행하면 20단계, `--integrations`는 Java까지 21단계다. 새 사본에서 전체 `passed`·종료 0을 확인하고 `--verify`로 같은 입력과 산출물을 대조한다. 명령 일치만으로 실행 통과를 기록하지 않는다.
- **03 [격리 자체 러너](../verification/runner-options.md)** — 워크플로 13개·작업 정의 16개 중 현재 배정 가능 0개다. 러너를 등록하지 않았다.
- **04 [오프라인 캐시](../verification/README.md)** — Maven 7,974개·Gradle 155개 파일의 크기와 SHA-256을 대조했다. `build/verification/run-xitezqam`에서 13개 조합의 211건이 모두 통과했고, 영수증 2/2와 Maven·Gradle 공통 시험 JAR 5쌍이 일치했다. 위 실행환경 전체 회귀와 다른 시험이다.
- **05 [복구](../verification/retention.md) · 06 [OS별 통합 보고](../verification/runtime/native/comparison.md)** — ZIP 15개·영수증 3개로 복구·재검증에 성공했고 추출본 15/15가 같았다. 당시 Maven 성공은 원본 0/6·대조군 1/6·진단 0/3이며 유일한 성공인 Linux Beta-2도 5건을 건너뛰었다.

## 49–57 · 59 — 왜 후보 진입을 계속 막는가

- **49 [CycloneDX·SPDX](../sbom/portal.md) · 50 [출처와 서명](../artifacts/attestation.md)** — 실제 WAR의 의존 관계 63개·74개를 두 명세에서 대조했다. 출처 관측서에는 두 WAR와 스타터·명세·세 DB 복귀 기록을 연결했다. 실제 두 판 모두 서명 번들이 없어 검증 종료 1, 서명 확인 **0/2**다. 시험용 명세와 관측서는 서명된 배포 근거가 아니다.
- **51 [배포 차단](candidate.md)** — 지정한 원본 대조표에서 4.3.2는 MVC 누락 1개·전체 해시 불일치 27개, Beta-2는 불일치 31개다. **59개 좌표 모두 차단**, 검토서 `--strict` 종료 1이다. 이번 반복 빌드와도 결론은 같지만 보관된 원본 대조표를 새 실행으로 교체한 것은 아니다.
- **52 [우선 39개](../upstream/permissions.md) · 53 [35개 권리 묶음](../upstream/rights.md)** — 4.3.2 38개·Beta-2 1개의 POM·기본 JAR·소스 JAR이 원장과 같아도 두 배포 형태 78행은 모두 보류다. 부모 선언 4건을 다시 대조하고 24묶음 228개 좌표에 파일별 질문 2,673건을 정리했다. 네 태그 전체에서 소스 대응·라이선스·재배포 근거를 모두 갖춘 좌표는 **0/322**다.
- **54 [공식 지원](../compatibility/support.md) · [상용 계약](../compatibility/enterprise.md)** — Spring 20계열 60개 값과 상용판 예시 8개를 대조했다. 두 계열이 관리하는 원본 Spring 8개 계열은 OSS 지원 종료 시점을 지났다. 센터 원문은 HTTP 400으로 [사무국 공지](https://open.egovframe.org/oc/support/noticeItem.do?nttId=21217)에서 4.x 2029년 6월·5.x 2032년 6월을 재확인했다. 센터 지원과 구독판 사용·재배포 자격은 별개다.
- **55 [기존 공개 권고](../reviews/coverage.md)** — 기존 번호 38개의 계열별 69행 중 Spring 릴리스 명시는 전체 51·일부 2·없음 16행이다. 대조한 센터 공지·FAQ·릴리스 언급은 0행이다. 배포본 반영 여부는 미확인, 독립 승인 **0/69**다.
- **56 [공식 #497](review-497.md)·[#508](review-508.md)** — 22:49–22:51 KST 공개 상태는 모두 `REVIEW_REQUIRED`·`BLOCKED`, 공식 검사 0건이다. [#508 포크 3차](ci-508.md)는 성공 53·취소 4, 전체 실패다. **57 [공식 #503](source-review.md)·[#505](boot-review.md)** — 22:50 KST 모두 열림·댓글 0건이다. 저장소에서 [센터 문의](supplier.md)의 접수·회신 근거를 찾지 못했다. 비공개 메일은 확인하지 않았고 외부 제출·발송도 하지 않았다.
- **59 [후보 현황판](candidate-board.md)** — [검토서](candidate.md)와 같은 `--input build/verification/run-xitezqam`, `--starters build/phase12/starters/run-8f2mgjx7`, `--portal "$RUN" --persistence "$DB_RUN"`을 지정했다. `build/phase14/review/`의 두 결과 모두 **`--strict` 종료 1(HOLD)**이다. WebKit 1280·390px에서 두 WAR 각각 54/54, 같은 해시에 연결된 DB 복귀 3/3, 계열별 JAR 차단 28개·31개와 필터 12건 → 7건 → 0건 → 초기화 12건을 확인했다. 포털은 Beta-2 전환 근거에만 해당하며 누락·부분 실행을 복귀 성공으로 세지 않는다.

### 같은 실행의 전환 기록 다시 읽기

저장소 루트에서 아래 두 입력을 한 쌍으로 쓴다. `phase13/portal`은 기존 빌드 경로를 재사용한 **이번 새 실행**이다. 두 WAR의 SHA-256 앞 12자리는 각각 `a0fc3ddd9c25`·`9c76e30ae798`이다. 원래 경로의 사본·캐시·로그가 필요하며, 아래 명령은 JVM이나 DB를 새로 기동하지 않는다. 기대값은 종료 0·`RESTORED`다.

```sh
RUN=build/phase13/portal/run-8y3z6062
DB_RUN=build/phase14/persistent/run-i9r3ee_o
mise exec python@3.12.16 -- python -B -m verification.transition.portal.upgrade \
  --run "$RUN" --persistent-run "$DB_RUN" --verify build/phase14/37/upgrade.json
```

**2026-12-30 미착수 그룹 재실행.** 그룹 37을 새 실행 쌍으로 다시 돌렸다: 네 스타터를 현재 소리로 빌드(`build/phase12/starters/run-f6s2z0ho`)하고 포털 두 판을 새로 만들었다(`build/phase13/portal/run-k54h0p73`, 시험 68건씩 통과). 세 DB 전환·복귀 시험을 다시 돌려 종료 0을 받았다(`build/phase14/persistent/run-gx30pomd`). 통합 영수증을 새 쌍으로 생성(`build/phase16/37/upgrade-1798623811.json`)하고 `--verify`도 종료 0이다. 공통 시험 68건·WAR 의존성 변경 62건·DB 복원 `RESTORED`, 판정(HOLD)은 그대로다.

## 60 — Phase 15에서 보류를 다시 판단할 순서

1. **기존 계열 유지: 공급자 기록으로 원본을 다시 만든다.** 4.3.2는 Validation 소스 개정판·생성 입력·컴파일러와 MVC 조립 명령, Beta-2는 게시 시점별 커밋과 포장 명령을 먼저 확보한다. 대체 파일 없이 두 번씩 빌드해 28개·31개 모두 생성되고 원본 그대로 센터 해시와 일치하는지 판정한다. 사후 ZIP 표준화는 원인 분석에만 쓴다.
2. **두 경로 공통: 실제 대상 OS에서 빈칸을 채운다.** 승인된 격리 환경에서 Windows SQL·VFS·UNC·Batch와 Intel macOS 계측·AI를 원본과 한 조건만 바꾼 사본으로 반복한다. 성공 사례를 포함한 전체 ID·생략 사유·리액터 미실행·종료 코드를 같은 실행에 보관한다. 실행 여건이 없으면 미확인을 유지한다.
3. **공개판 전환: 백업 이후의 쓰기를 처리할 수 있는지 결정한다.** 전환 중 신청·첨부·승인을 중단할지, 기록해 복원 뒤 재적용할지 먼저 정한다. 세 DB에서 장애 시점을 달리해 누락·중복·이력 순서와 복구 시간·손실량을 대조한다. JDK 21·25는 로그인에 그치지 않고 선택한 운영 조합의 전체 업무 시험과 외부 WAR 복귀까지 확인한다.
4. **실제 후보 파일로 승인 조건을 다시 대조한다.** 우선 39개부터 파일별 권리 판단을 받고 적용 대상 전체로 넓힌다. 기존 권고는 공급자 조치와 배포 파일을 연결해 독립 검토한다. 같은 후보 해시로 배포 SBOM과 서명된 출처를 검증한 뒤 검토서와 현황판을 모두 엄격 모드로 다시 판정한다. 후보 채택·[외부 전달](approval.md)·배포는 각각 별도 결정이다.
