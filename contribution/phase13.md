# Phase 13 · 통합 업무 포털 결과와 Phase 14 결정 순서

**2026-12-29 KST · 비공개 · `egov.3`과 4.3.2·5.1.0-Beta-2 모두 후보 진입 보류(HOLD).** [Phase 12](phase12.md)에서 따로 시험한 스타터 네 개를 한 앱에 연결했다. 두 공개 Boot 판에서 같은 업무 시험 **각 22/22**가 통과했다. 그러나 4.3.2 원본은 여전히 MVC를 만들지 못하며, 두 계열 모두 센터와 전체 해시가 같은 JAR은 **0/58**이다. 공개판 전환 예제가 기존 계열의 복원이나 배포 허가를 대신하지 않는다.

## 21–32 · 53 — 한 앱에서 신청부터 승인까지 가능한가

**21–23** [모아 업무포털 실행·재검증](../verification/transition/portal/README.md)에서는 JDK 17과 같은 앱 소스를 사용했다. 기준판에는 Beta-2 기준 스타터를, 이행판에는 공개 Boot 4에 맞게 바꾼 사본을 넣었다. 두 판 모두 실패·오류·건너뜀은 0건이다. [개별 시험](../verification/transition/starters/README.md)의 무수정 Access·Security 컴파일 실패는 그대로다.

| 공개 Boot | 외부 Tomcat | 통합 시험 | WAR 내장 JAR | 시험 경로에만 있는 JAR |
| --- | --- | ---: | ---: | ---: |
| 3.5.16 기준 | 10.1.55 | 22/22 | 50 | 33 |
| 4.1.4 이행 | 11.0.30 | 22/22 | 60 | 36 |

- **24–25** Access와 Security의 원래 자동설정은 `Globals.Auth` 값에 따라 하나만 켜진다. Security가 인증·세션을 맡고, [앱이 등록한 Access DAO와 서비스](../verification/transition/portal/src/main/java/org/egovframe/backport/portal/StarterBindings.java)가 같은 DB에서 역할을 읽는다. Crypto는 시험 설정으로 한글 왕복을 확인했다. 신청 데이터 암호화 검증은 아니다.
- **26–28·53** 합성 계정으로 로그인·로그아웃, 역할별 메뉴와 접근 제한, JDBC 저장·조회와 트랜잭션을 시험했다. [WebKit 화면](../verification/transition/portal/screens/README.md)에서도 두 판 모두 신청 → 로그아웃 → 승인자 처리 → 신청자 재로그인·승인 확인을 마쳤다. 사용자·게시판 화면과 포트별 세션 분리도 확인했다. 기준판은 390×860, 이행판은 1366×930이다.
- **29–30** Logging의 요청 추적과 예외 후 정리를 확인했다. [Jackson 3에서 빠졌던 키](../verification/transition/jackson/)는 앱에서 명시해 [오류 응답의 `type: about:blank` 계약](../verification/transition/portal/src/test/java/org/egovframe/backport/portal/PortalErrorsTest.java)을 유지했다.
- **31–32** 외부 Tomcat에서 WAR 배포 해제 뒤 404, 재배포 뒤 이전 세션 거부를 확인했다. 별도 JVM 세 번으로 기준 → 이행 → 기준의 로그인과 클래스·설정·의존성 해시 복귀를 확인했다. **운영 DB 복원은 시험하지 않았다.**

## 33–40 — 같은 파일을 만들고 출처를 확인했는가

| 원본 반복 빌드 | 각 실행 결과 | 두 로컬 빌드 간 해시 일치 / 대상 | 센터 해시 일치 / 대조 |
| --- | --- | ---: | ---: |
| **33** [4.3.2 · JDK 8](../artifacts/reproduction43.md) | 두 번 모두 30/31 프로젝트 성공, MVC 미생성, Maven 종료 1 | 27/28 | 0/27 |
| **34** [Beta-2 · Linux arm64 독립 컴파일](../artifacts/reproduction51.md) | 두 번 모두 31개 생성, 센터와 압축 해제한 파일 내용 일치 | 31/31 | 0/31 |

**35–36** [센터와 원본 대조](../artifacts/jar-comparison.md)는 59개 중 58개만 가능했다. 별도로 **기존 macOS 원본**에 [ZIP 시각·권한·순서 기준](../artifacts/reproducibility.md)을 적용하면 세 조건을 모두 충족한 JAR은 각각 0/27·6/31이다. 새 Linux 빌드의 결과로 읽거나 내용 차이까지 ZIP 탓으로 돌릴 수 없다.

**37–40** [두 WAR의 라이브러리](../sbom/portal-dependencies.md)는 추가·제거·버전 변경 합계 57건이다. WAR별 [CycloneDX·SPDX](../sbom/portal.md)와 [독립 입력으로 재생성한 출처 관측서](../artifacts/portal-observation.md)는 모두 일치했다. 그러나 [서명 검증](../artifacts/attestation.md)에 `--statement`만 주면 서명 번들이 없어 각각 **종료 1(UNSIGNED·HOLD)**이다. 대상은 위 시험 WAR 두 개뿐이다.

## 07–13 — 4.3.2 원본에서 무엇이 빠졌는가

- **07–08** [Validation 차이 209개](../verification/runtime/validation/options.md)를 16종으로 나눴다. 175개 클래스의 메서드 634개와 나머지 34개 클래스 수준의 차이다. [Ant·JDK·옵션 7쌍](../verification/runtime/validation/ant/inputs.md)에서 418개 경로를 대조했다. `-g` 대비 기본값은 333개, `-g:none`은 418개가 바뀌었다. 센터의 컴파일러를 특정한 결과는 아니다.
- **09–10** [FieldChecks 5개 클래스만 담은 JAR](../verification/runtime/fieldchecks/README.md)으로 호출에 성공했고 제거하면 실패했다. [JDK 8 MVC 빌드](../artifacts/fieldchecks.md)는 원본 종료 1, 센터 JAR과 부분 JAR을 각각 공급한 대조군은 종료 0이다. 대조군끼리는 MVC 클래스 29개가 같지만 센터 MVC와는 29개 모두 다르다.
- **11–12** Linux arm64에서 [MyBatis](../verification/runtime/controls/windows-data.md) 일반·일부 NULL 입력은 두 사본 모두 같은 트랜잭션에서 8개 열이 일치했다. `23505`·`-104`는 중복을 유도했을 때만 나왔다. [VFS](../verification/runtime/controls/windows-vfs.md)는 일반·절대 경로로도 파일이 생겼으나 URI만 인증 객체를 유지해 엄격 검사 종료 1이다. Windows 오류 원인은 미확인이다.
- **13** 새 Linux arm64 [서비스 대조군](../verification/runtime/services/README.md)은 **1,953/1,957**, Windows 조건부 4건 생략이다. 직전 실행과 클래스 1,411개·사례 ID 1,957개 및 결과가 같지만 두 실행 모두 불완전해 엄격 검사 종료 1이다. 원본 전건 통과가 아니다.

## 14–20 — Beta-2에서 어떤 시험이 실제로 실행됐는가

- **14–15** [Windows Batch](../verification/runtime/controls/windows-batch.md)는 과거 원본·대조군·추가 진단에서 각각 169·169·170/171이었다. 새 Linux 경로 예시는 양쪽 6/6이지만 URI 문자열과 일반 경로가 다른 파일을 가리켰다. [writer 독립 시험](../verification/runtime/controls/batch-close/README.md)은 6/6으로 성공·실패 뒤 핸들이 닫혔다. 기존 재시도 시험 두 경우의 미정리 핸들은 `finally`에서 닫혔다.
- **16–17** [Intel macOS Mockito 계측](../verification/runtime/controls/premain/README.md)은 보관본만 대조했다. arm64에서 Intel 재실행 요청은 종료 2로 거부됐다. [AI Core](../verification/runtime/controls/macos-ai.md)는 새 macOS arm64 세 번 모두 134/134였으나 이전 Intel 시간 초과 원인은 미확인이다.
- **18–19** [로컬 스트림 대조군](../verification/runtime/controls/offline-io/README.md)은 단독 6/6이다. [이전 선별 실행](../verification/runtime/ai-integrations/README.md)에서 원본 AI 251건은 통과했지만 `testIOUtils`의 외부 주소 해석 오류로 Excel·MVC는 실행되지 않았다. Excel 65/65·MVC 212/212와 서비스 37/37은 각각 다른 사본의 결과다.
- **20** 새 Linux [기본 대조군](../verification/runtime/beta-coverage.md)은 **3,099/3,104**, Windows 조건부 5건 생략으로 엄격 검사 종료 1이다. [별도 서비스 사본](../verification/runtime/beta-services/README.md)의 37/37은 기본 분모 밖이다. 사례 ID 대조 성공으로 미실행을 채우지 않는다.

## 01–06 · 52 — 로컬 결과가 호스팅을 대신하는가

- **01–03** [PR #12와 병합 후 main](../verification/actions-usage.md)의 실행 4개·작업 18개 모두 결제 또는 한도 문제로 러너 배정 전에 중단됐다. [Catalog](../verification/local-ci.md)의 명령 20개·업로드 패턴 7개를 로컬과 대조했지만 호스팅 결과 비교는 불가능하다. [자체 러너](../verification/runner-options.md) 도입도 보류다.
- **04–06** [Maven·Gradle 캐시를 쓴 로컬 오프라인 Java](../verification/README.md)는 13/13 조합·211건 통과다. [선택 실행](../verification/ci-selection.md)은 문서만 바뀐 것으로 확인된 PR에서만 Java를 생략하며, 미확정 변경과 `main`은 전체를 유지한다. [복구 연습](../verification/retention.md)은 과거 ZIP 15개·영수증 3개로 만든 복구본 6개 모두 일치했다.
- **52** [세 OS 보관본](../verification/runtime/native/comparison.md) ZIP 15개가 모두 일치했다. 당시 Maven 전체 성공은 Linux Beta-2 1차 대조군 하나뿐이다. 이번 호스팅 신규 실행은 **0건**이다. Linux와 macOS arm64의 새 실측은 Windows·Intel macOS 재실행이 아니다.

## 41–46 — 공식 지원과 배포 권한이 확인됐는가

- **41–43** [우선 39개](../upstream/permissions.md)(4.3.2 38개·Beta-2 1개)를 포함해 [35묶음의 관리 모듈](../upstream/rights.md) 권리 충족은 **0/322**다. [일부 클래스의 소스 경로가 미확인인 14개](../upstream/notice-audit.md) 중 NOTICE 저작권 행은 기본 JAR에만 8개, 양쪽 미발견 4개, 양쪽 동일 2개다. 고지 일치만으로 소스 대응을 인정하지 않는다.
- **44** [Spring 20계열 60개 값과 센터 공지](../compatibility/support.md)를 대조했다. 센터 지원 종료는 4.x 2029년 6월·5.x 2032년 6월이며 이후에도 기술 문의와 상위 전환 안내는 계속된다. 11월 26일 안내는 17일 배포 설명으로 정식판 출시나 Boot 4 지원 선언이 아니다.
- **45–46** [핵심 권고의 계열별 69행](../reviews/coverage.md)에서 공급자 공개 릴리스 명시는 전체 51·일부 2·없음 16행이다. 센터별 릴리스 언급은 0행이며 배포본 반영은 모두 미확인, 독립 승인 **0/69**다. [Broadcom 공개 조건](../compatibility/enterprise.md)만으로 실제 계약상 사용·재배포 권한을 확인할 수 없다.

## 47–51 · 54–55 — 외부 전달과 후보 진입 판정

**47–49** [#497](review-497.md)·[#508](review-508.md)은 리뷰 대기이며 공식 검사 결과가 없다. [#508 포크 3차](ci-508.md)는 53개 성공·4개 취소, 전체 실패다. [#503](source-review.md)·[#505](boot-review.md)는 모두 열린 상태로 댓글 0건이다.

**50–51** [README 패치와 문안](readme-change.md)은 공식 `main` 사본에서 README 7행 추가·삭제 0행, 다른 1,654개 파일 불변을 확인했다. 사전 검사는 통과했지만 제출은 보류다. [기술 문의](supplier.md)는 소스·빌드 근거, [권리 문의](rights-request.md)는 사용·고지·재배포 근거를 별도로 요구한다. 새 `build/phase13/51/submission.zip`은 검증 종료 0이다. 과거 `build/phase5/submission.zip`은 #503·#505 해시가 달라 보존만 하고 재사용하지 않는다. [문서별 동의](reviews.md)와 [외부 전달 승인](approval.md) 없이 제출·발송하지 않는다.

**54–55** [현황판](candidate-board.md)과 [후보 검토서](candidate.md)에 `--portal`로 같은 스타터 실행에 연결된 두 WAR와 업무 시험을 입력했다. 두 명령 모두 **`--strict` 종료 1(HOLD)**이다. WebKit 1280·390px에서 현황판의 두 해시와 각각 22/22를 확인했고, 필터로 12건 → 7건 → 0건 → 초기화 12건을 확인했다. 포털 결과는 Beta-2에만 적용한다. 통합 통과로 무수정 컴파일 실패나 센터 대조·권리·독립 승인 미충족을 지우지 않는다.

## 56 — Phase 14에서 보류를 다시 판단할 순서

1. **원본과 배포본을 연결한다.** 4.3.2는 누락된 Validation 입력·MVC 빌드 명령을, Beta-2는 센터의 포장 도구·시각·권한·순서를 확보한다. 대체 JAR 없이 두 번 빌드하고 모듈별 내용과 전체 해시를 각각 대조한다.
2. **미실행을 같은 OS에서 해소한다.** 실행 여건이 갖춰지면 Windows SQL·VFS·Batch와 Intel macOS 계측·AI를 원본과 한 조건만 바꾼 사본으로 비교한다. 전체 사례 ID, 생략된 프로젝트, 종료 코드를 한 실행 단위로 남긴다.
3. **유지와 전환을 따로 결정한다.** 기존 계열은 우선 39개의 소스·고지·계약부터 확인하고 권고별로 배포 파일과 독립 검토를 연결한다. 공개 Boot 4 전환은 Java 17·Jakarta 수용 여부와 영속 DB를 포함한 이행·복원 결과로 판단한다.
4. **동일한 후보 파일로 재판정한다.** 후보 해시에 연결된 SBOM·출처·서명을 독립 검증하고 두 엄격 판정을 다시 실행한다. 검사 통과, 채택, 외부 전달, 배포는 각각 별도 결정이다.
