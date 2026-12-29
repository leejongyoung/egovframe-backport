# Phase 12 · 실제 스타터 전환 결과와 Phase 13 결정 순서

**2026-12-29 KST · 비공개 · 4.3.2와 5.1.0-Beta-2 모두 후보 진입 보류(HOLD).** Beta-2 스타터 네 개를 공개 Boot 4.1.4에 맞춘 사본에서 각각 시험했다. **BOM만 바꾸면 두 개가 컴파일되지 않는다.** 필요한 변경을 적용하면 기준판과 같은 26건을 통과하지만, 네 개를 함께 쓰는 앱이나 센터 배포판의 호환성을 뜻하지 않는다. 기존 계열 유지 검토(`egov.3`)와 공개판 전환은 별개다.

## 23–34 · Boot 4.1.4로 옮길 때 필요한 변경

**23–29** [Beta-2 원본 의존성](../verification/transition/starters/inventory.md)을 기준으로 [실제 스타터 소스](../verification/transition/starters/README.md)를 JDK 17과 독립 시험 POM으로 비교했다. 가운데 열은 `test-compile`까지만 수행했다. 양쪽 시험은 모듈별 독립 실행이다.

| 스타터 | 공개 3.5.16 | 4.1.4 무수정 컴파일 | 4.1.4 이행 후 | 필요한 변경과 확인 범위 |
| --- | ---: | --- | ---: | --- |
| 24 Access | 3/3 | 실패 | 3/3 | 28 JDBC 자동설정 경로 이동. H2 역할·경로 조회와 재적재 |
| 25 Security | 2/2 | 실패 | 2/2 | 29 [분리된 `spring-security-access`](../verification/transition/access/README.md) 추가, 자동설정 순서·공급자·역할 계층·인가 API 변경. 세션과 DB 정책 |
| 26 Logging | 18/18 | 성공 | 18/18 | 새 후처리기와 등록 키 적용. 기존 17건과 등록·예외 후 정리 1건 |
| 27 Crypto | 3/3 | 성공 | 3/3 | 변경 없음. 설정 바인딩·UTF-8 왕복·DB 필드 처리만 확인 |

- **30–31** [별도 소비자](../verification/transition/README.md)에서 인증·인가·세션은 3.5.16과 4.1.4 각각 4/4, Integration 메시지 흐름은 **4.1.3과 4.1.4** 각각 6/6이다.
- **32** [Jackson 3](../verification/transition/jackson/)에서 400·405 응답 세 건의 `type` 키가 생략됐다. 기본 의미는 `about:blank`지만 키를 요구하는 기존 시험은 5/5 → **2/5**다. 생략을 명시적으로 확인한 시험과 소비자에서 키를 복원한 시험은 각각 5/5다. 기존 계약을 유지하려면 후자가 필요하다.
- **33–34** [Servlet 6.1 WAR·Tomcat 11](../verification/transition/war/README.md)은 공개 4.1.3·4.1.4에서 각 3/3이고 브라우저에서 `서울`과 404를 확인했다. [실제 Logging 스타터 복구](../verification/transition/rollback/)도 3.5.16 → 4.1.4 → 최초 3.5.16 순으로 통과했다. 운영 DB 복구는 대상이 아니다.

## 01–06 · 49 · 이번에 실행한 범위

- **01·06** [GitHub 결제·한도 문제](../verification/actions-usage.md)로 PR #11 검사 9개는 러너 배정 전에 끝났다. [이전 호스팅 작업 15개](../verification/ci-costs.md)의 누적 157분 10초를 작업별로 올리면 165분, 표준 단가 환산액은 USD 4.990이다. 이번 실행 비용이나 실제 청구액이 아니다.
- **02–03** [로컬 CI](../verification/local-ci.md)와 [Maven·Gradle 오프라인 캐시](../verification/README.md)를 구분했다. 로컬 `python3 -m tools.run_matrix --integrations --offline`은 13/13 조합, 211건 통과, 실패·오류·건너뜀 0건, 영수증 2/2와 동등성 대조 5/5다. 실행환경 전체 시험이 아니다.
- **04–05** [Catalog](../.github/workflows/catalog.yml)와 [Java](../.github/workflows/verification.yml)는 같은 PR 갱신 때 이전 최초 시도를 취소하도록 설정했다. 재시도는 구분한다. [장기 대조](../verification/retention.md)는 실행·시도별 영수증과 별도 기록한 해시를 사용한다. 호스팅에서의 절감 효과는 미측정이다.
- **49** [세 OS 비교](../verification/runtime/native/comparison.md)에서 [이전 원본·대조군·추가 진단](phase11.md) ZIP 15개의 해시·실행 정보·추출 파일을 다시 대조해 모두 일치함을 확인했다. 이는 보관본 검사다. 당시 전체 Maven 성공은 원본 0/6·1차 대조군 1/6, 별도 진단 0/3이었다. 이번에 호스팅 세 OS를 재실행하지 못했다. 아래 Linux·macOS arm64 결과는 Windows나 Intel macOS의 결과가 아니다.

## 07–14 · 4.3.2 복원과 남은 차이

- **07–09** [Ant와 `javac -g` 입력](../verification/runtime/validation/ant/inputs.md)을 대조한 결과 센터와 다른 209/418개 경로가 같다. [209개 분류](../verification/runtime/validation/options.md)는 선언 26·명령 33·기타 속성 5·상수 풀 항목 93·배치 38·디버그 표만 14개다. [FieldChecks 조립 JAR과 클래스 5개 추출본](../verification/runtime/fieldchecks/README.md)으로 만든 MVC 두 클래스는 바이트가 같고 양쪽 호출 모두 성공했다. 원본 MVC JAR 복원은 아니다.
- **10–11** 이전 Windows 진단에서 [MyBatis](../verification/runtime/controls/windows-data.md)는 `PreparedStatement.execute`, [VFS](../verification/runtime/controls/windows-vfs.md)는 `resolveFile`에서 실패했다. 이번 Linux arm64에서는 HSQL 정상 삽입이 두 사본 모두 2/2였다. `23505`·`-104`는 중복을 유도한 대조에서만 나왔다. VFS는 경로와 URI 모두 파일을 만들었지만 URI만 인증 객체를 보존했다. Windows의 SQL 원인과 URI 변경 효과는 미확인이다.
- **12–14** 새 Linux arm64 [서비스 대조군](../verification/runtime/services/README.md)은 **1,953/1,957**, Windows 조건부 4건 건너뜀으로 엄격 검사 종료 1이다. 이전 서비스 실행과 클래스 1,411개 및 사례별 결과가 같고 서비스 정리를 확인했다. [JPA 10·Batch 22건](../verification/runtime/jpa-batch/README.md)의 사례 ID도 대조했다. [전체 회귀 집계](../verification/runtime/tests43.md)에 별도 재실행이나 이전 Windows 통과분을 더하지 않는다.

## 15–22 · Beta-2에서 실제로 실행된 시험

- **15–16** 이전 Windows Batch 진단은 170/171이었다. 이번 Linux arm64 [경로 예시](../verification/runtime/controls/windows-batch.md)는 두 사본 모두 6/6이지만 일반 경로만 의도한 파일을 가리켰다. [writer 종료](../verification/runtime/controls/batch-close/README.md)는 양쪽 모두 롤백 직후 0 B·재시도 커밋 7 B·예외 후 0 B였다. 원래 시험에 남은 열린 핸들은 `finally`에서 닫혔다.
- **17–18** [Mockito 시작 계측](../verification/runtime/controls/premain/README.md) 후 Reactive 16/16·Logging 17/17·Excel 65/65는 **이전 Intel 진단**이다. 당시 AI core는 3초 초과로 133/134였다. 이번 [macOS arm64 반복](../verification/runtime/controls/macos-ai.md)은 세 번 모두 134/134, 시간 초과 0건이다. Intel 재현 여부는 남아 있다.
- **19–20** 네트워크를 끈 Linux arm64에서 원본 [LangChain4j 57·Spring AI 60건](../verification/runtime/ai-integrations/)은 모두 통과했다. 선행 파일 시험의 `commons.apache.org` 해석 실패로 Excel·MVC는 미실행, Maven 종료 1이었다. 선행 시험의 URL 입력만 바꾼 **별도 실행**에서 [Excel 65/65·MVC 212/212](../verification/runtime/excel-mvc.md)가 통과했고 조건부 파일 시험 5건은 건너뛰었다.
- **21–22** 새 [MongoDB·Redis·Cassandra 격리 실행](../verification/runtime/beta-services/README.md)은 서비스 네 모듈 XML 6개에서 **37/37**, Maven 종료 0이며 정리 표시를 확인했다. [기존 기본 실행 재집계](../verification/runtime/beta-coverage.md)는 **3,099/3,104**로 조건부 5건을 건너뛰었다. 기본 설정에서 꺼진 서비스 시험은 이 분모 밖이다.

## 35–42 · 같은 파일을 만들었는가, 사용할 수 있는가

- **35–37** [4.3.2 Foundation 부분 재컴파일](../artifacts/reproduction43.md)은 두 빌드끼리 7/7, 센터와 0/7이다. [Beta-2 기존 컴파일 출력 재포장](../artifacts/reproduction51.md)은 서로 31/31, 센터와 0/31이다. [원본 전체 반복 기준](../artifacts/reproducibility.md)에서 4.3.2는 MVC 미생성, Beta-2는 로컬 반복 조건 충족이다. 두 계열 원본의 센터 전체 해시 일치는 여전히 **0/58**이다.
- **38–40** [Maven·Gradle 시험 의존성](../verification/gradle/trees.md)은 4.3.2 JAR 23개·경로 58개, Beta-2 25개·63개가 도구 간 일치했다. 기준·이행 스타터 JAR 8개에서 [CycloneDX·SPDX 생성과 역대조](../sbom/trial.md), [출처 진술 생성·대조](../artifacts/attestation.md)는 성공했다. 서명 검증은 미서명 8개를 모두 거부했다. 배포용 SBOM이나 서명된 출처가 아니다.
- **41–42** [관리 모듈 322개](../upstream/permissions.md)의 원장 해시는 일치했다. 이번 분류는 35묶음(4.3.2 84개·Beta-2 99개·이전 태그 전용 139개)이며 현행 39개부터 확인한다. 권리 충족 **0/322**다. [핵심 권고](../reviews/coverage.md)는 같은 계열 구독판 사용 권한이 미확인이다. 공개 수정판 번호와 BOM·모듈·지원 조건이 맞는 것은 4.1.3에서 54건, 4.1.4에서 15건이다. 조치 실적이 아니며 독립 승인 **0/69**다.

## 43–48 · 50–51 · 외부 기여와 후보 판정

**43–46** [#497](review-497.md)·[#508](review-508.md)은 리뷰 대기, [#503](source-review.md)·[#505](boot-review.md)는 새 공개 답변을 확인하지 못했다. [README 제안](readme-change.md)은 제출 보류다. **47–48** [센터 문의](supplier.md)는 MVC의 소스·빌드 이력, [권리 문의](rights-request.md)는 고지와 재배포 근거를 구분한다. 두 문안 모두 미승인·미발송이다.

**50–51** [현황판](candidate-board.md)과 [후보 검토서](candidate.md)에 이번 오프라인 13개 조합과 스타터 12단계 결과를 입력했다. 두 명령 모두 보고서를 작성하고 `--strict`에서 **종료 1(HOLD)**을 반환했다. 입력 오류(종료 2)가 아니다. 무수정 Access·Security 컴파일 실패는 Beta-2에만 적용했고 이행 후 통과로 지우지 않았다. 현황판의 중복을 제외한 보류 사유는 **근거 확인 7건·별도 결정 5건**이다.

| 계열 | 센터 대조 / 대상 | 전체 해시 일치 / 대조 | 권고 독립 승인 | 현행 권리 충족 |
| --- | ---: | ---: | ---: | ---: |
| 4.3.2 | 27/28 | 0/27 | 0/31 | 0/84 |
| 5.1.0-Beta-2 | 31/31 | 0/31 | 0/38 | 0/99 |

## 52 · Phase 13 결정 순서

1. **유지안의 근거부터 확보한다.** 4.3.2(Java 8·Boot 2.7.18)와 Beta-2(Java 17·Boot 3.5.16)별로 센터 수정 커밋·도구·빌드 명령·배포 해시와 사용 권한을 연결한다. [문안 검토](reviews.md)와 [승인](approval.md) 전에는 외부로 보내지 않는다.
2. **같은 OS에서 실패 조건을 분리한다.** 호스팅 결제·한도 해결 후 Windows SQL·VFS·Batch와 Intel macOS 계측·AI 시간을 한 조건씩 대조한다. 네트워크 격리와 기존 단언을 유지하고 미실행 프로젝트까지 기록한다.
3. **공개 전환은 하나의 앱에서 결정한다.** 4.1.4에 네 스타터를 함께 올려 설정 순서·세션·DB 정책·오류 응답 계약과 원복을 검증한다. 4.3.2 앱은 Java 17·Jakarta 전환 수용 여부를 먼저 판단한다.
4. **동일한 후보 파일로 재판정한다.** 누락과 해시 차이를 해소한 뒤 해당 파일의 SBOM·서명된 출처·권리와 권고별 독립 검토를 대조한다. 엄격 검사 통과와 채택·외부 전달·배포 승인은 별개다.
