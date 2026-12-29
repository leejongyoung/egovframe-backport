# Spring Boot 지원 경로와 전환 조건

2026-12-29 기준 두 실행환경의 Boot 기준판은 모두 해당 계열의 마지막 OSS 릴리스다. **같은 계열을 유지하려면 센터의 별도 조치 근거나 계약에 따른 지원 범위를 확인해야 한다.** Spring이 공개한 다른 계열의 수정판은 전환 검토 자료이지 표준프레임워크에서 지원하는 대체 버전이 아니다.

## 실행환경별 선택지

| 기준과 공개 지원 종료 근거 | 현행 실행환경 유지 | 같은 계열의 상용 지원 | OSS 지원 계열로 전환 |
| --- | --- | --- | --- |
| [4.3.2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/v4.3.2-Final/pom.xml#L85) · [2.7.18 종료 발표](https://spring.io/blog/2023/11/23/spring-boot-2-7-18-available-now) 2023-11-23 | Java 8·`javax.servlet` 기준을 유지할 때는 신규 8건과 이전 4건의 사용 조건 및 센터 반영 내역을 대조한다. | 2.7.x 지원표상 2029-06까지. 신규 11월분은 2.7.36, 12월분은 2.7.37이 권고에 표시된 동일 계열 수정판이다. | Java 17·Jakarta 이행부터 별도 계획한다. Boot 3은 전환 단계이며 3.5.16에서 멈춰도 OSS 지원은 재개되지 않는다. |
| [5.1.0-Beta-2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L93) · [3.5.16 종료 발표](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now) 2026-06-25 | Java 17·`jakarta.servlet` 기준으로 신규 11건을 대조한다. 특히 #505의 두 권고를 구분한다. | 3.5.x 지원표상 2032-06까지. 11월분은 3.5.18, 12월분은 3.5.19다. 3.5.18도 12월 두 건의 범위에 든다. | Java 17만으로 충분하지 않다. Framework 7·Servlet 6.1·스타터 변경을 포함해 Boot 4 대응 실행환경을 확인한다. |

[Spring 지원 정책](https://spring.io/support-policy/)상 Boot 마이너 계열의 지원 기간은 OSS 최소 13개월, 구독 시 최소 25개월이다. 메이저의 마지막 마이너(2.7·3.5 등)에 추가되는 5년은 **Enterprise 전용**이다. [Boot 지원표](https://spring.io/projects/spring-boot#support)와 [공개 데이터](https://spring.io/page-data/projects/spring-boot/page-data.json)의 `ossSupportEnd`·`enterpriseSupportEnd`는 계열별 종료 월이지 특정 패치나 센터 조합의 보장 기한이 아니다. 2.7.x의 OSS 종료 월은 2023-06으로 표시되지만 실제 종료를 명시한 2.7.18 발표는 11월이다.

## 5.1.0-Beta-2에서 3.5.16 이후 경로 선택

**OSS 지원이 필요하면 4.0.x에서 전환을 끝내지 않는다.** 3.5.16 발표 당시에는 4.0.x·4.1.x를 안내했지만, [4.0.11 발표](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)는 2026-12-17에 4.0.x의 OSS 종료와 4.1.x·4.2.x 전환을 안내했다.

| 계열 | OSS 종료 월 | Enterprise 종료 월 | 선택 조건 |
| --- | --- | --- | --- |
| 3.5.x | 2026-06 | 2032-06 | 센터 기준을 유지하면 권고별 반영 공지·배포 좌표를 확인한다. 상용 경로는 계약 자격과 `-egov.N` 혼용 시 지원 범위를 공급자에게 확인한다. |
| 4.0.x | 2026-12 | 2027-12 | 4.0 전환 지침에 따라 변경점을 분리해 시험하는 단계로 쓴다. 운영 중인 4.0을 유지하려면 별도 지원 근거가 필요하다. |
| 4.1.x | 2027-07 | 2028-07 | [4.1.4 발표](https://spring.io/blog/2026/12/17/spring-boot-4-1-4-available-now) 기준으로 아래 조합을 비교한다. OSS 기간 안에 다음 계열로 갈 수 있는지 함께 검토한다. |
| 4.2.x | 2027-12 | 2028-12 | [4.2.1 발표](https://spring.io/blog/2026/12/17/spring-boot-4-2-1-available-now)도 비교 대상이다. 4.1 시험 결과를 그대로 적용하지 않는다. |

3.5.x 유지 근거가 없으면 담당자·재검토일·미확인 권고를 기록하고 전환 시험을 병행한다. 상용판 번호는 공개 권고에서만 대조하며 상용 소스·바이너리·비공개 자료를 반입하거나 재배포하지 않는다. 11월 권고의 4.0.10·4.1.3은 당시 수정판이다. 4.1.4와 4.2.1 발표에는 12월 권고 4건이 실렸다. 채택 시점에 지원표와 해당 계열의 최신 패치 공지를 다시 확인한다.

### 부모 POM과 실행 조건 비교

[센터 스타터 부모](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/Parent/org.egovframe.boot.starter.parent/pom.xml)는 `spring-boot-starter-parent:3.5.16`을 상속하고 [Spring 버전을 재정의](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/Parent/org.egovframe.boot.starter.parent/pom.xml#L70-L75)한다. **Boot 버전만 바꾸면 안 된다.** 아래 4.x 두 열은 Spring 원본 BOM의 관리값이며 센터의 대체 BOM이 아니다.

| 항목 | 센터 5.1 Beta 2 | [4.0.11 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.0.11/spring-boot-dependencies-4.0.11.pom) | [4.1.4 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) |
| --- | --- | --- | --- |
| Framework / Security | 6.2.19-egov.2 / 6.5.11-egov.2 | 7.0.12 / 7.0.10 | 7.0.12 / 7.1.4 |
| Batch / Integration | 5.2.6-egov.2 / 6.5.10-egov.2 | 6.0.7 / 7.0.9 | 6.0.7 / 7.1.4 |
| Spring Data BOM | 2025.0.13 | 2025.1.10 | 2026.0.4 |
| 최소 Java / 외부 Servlet 컨테이너 | [3.5 기준 17 / 5.0 이상](https://docs.spring.io/spring-boot/3.5/system-requirements.html) | [17 / 6.1 이상](https://docs.spring.io/spring-boot/4.0/system-requirements.html) | [17 / 6.1 이상](https://docs.spring.io/spring-boot/4.1/system-requirements.html) |

- Servlet 행은 Boot 자체의 요구 조건이다. 내장 Tomcat 기준은 3.5의 10.1에서 4.0·4.1의 11.0으로 바뀐다. Java 17과 `jakarta.servlet`이 같아도 Servlet 6.0 전용 WAS는 4.x 요건을 충족하지 않는다.
- Cloud 사용 시 [센터의 2025.0.3](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/Parent/org.egovframe.boot.starter.parent/pom.xml#L37)을 그대로 가져가지 않는다. [Spring Cloud 호환표](https://spring.io/projects/spring-cloud)는 3.5에 2025.0.x, 4.0에 2025.1.x를 연결하며 4.1은 2025.1.2부터 표시한다.
- [4.0 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)에 따라 이용 가능한 최신 3.5.x에서 폐기 예정 API를 정리한다. Jakarta EE 11과 모듈 분리에 맞춰 MVC 앱의 `spring-boot-starter-webmvc`, `spring-boot-starter-webmvc-test`, 보안 시험의 `spring-boot-starter-security-test` 등 실제 필요한 의존성과 자동 설정을 대조한다. [4.1 변경 사항](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.1-Release-Notes)에 따라 4.0에서 폐기 예고 후 삭제된 API·속성, 이미지 빌드의 `layertools` 사용도 확인한다.

## 권고 대조표 읽기

[boot.csv](boot.csv)는 [신규](../advisories/egov.3.csv)와 [이전 선별분](../advisories/prior.csv)에서 제품이 `Spring Boot`인 19건을 한 건당 한 행으로 대조한다. `_43`은 4.3.2, `_51`은 5.1.0-Beta-2다. 각 기준 버전의 `decision`과 일치한 `range`·`fixes`만 원장에서 옮겼다. 범위 밖이면 두 칸을 비운다. `oss_fixes`는 다른 계열도 포함한 원문 공개 수정판, `check`는 설정·빌드 명세에서 볼 조건, `advisory`는 Spring 원문이다. 대상 모듈은 원장의 계열별 `modules`를 본다. Boot BOM이 관리하는 다른 제품과 [핵심 후보](README.md)는 합산하지 않는다.

- 신규 15건 중 공통 8건, 3.5.16만 3건, 양쪽 범위 밖 4건이다. 마지막 4건도 Boot 4 전환 시 다시 대조한다. 이전 4건은 모두 2.7.18에서만 반영 여부 확인 대상이다. [센터 공지 원장](../history/official.csv)에 제품명이 Spring Boot인 행은 0건이다. 이는 미조치 또는 실제 노출 판정이 아니다.
- [CVE-2026-59411](https://spring.io/security/cve-2026-59411/)은 두 기준 중 3.5.16만 해당한다. Cloud Foundry·Servlet·Actuator와 기본 웹 보안의 결합을 확인한다. 즉시 전환이 어렵다면 원문의 자체 보안 구성 대안을 검토하되 적용 전 정상 인가 동작을 검증한다.
- [CVE-2026-59414](https://spring.io/security/cve-2026-59414/)는 두 기준 모두 해당한다. `EndpointRequest`·`PathRequest` 사용과 경로 처리 기준이 관건이다. 앞 권고의 자체 보안 구성 대안을 이 건에 적용된 조치로 보지 않는다.

## 센터와 확인할 경계

[실행환경 #408의 2026-09-20 답변](https://github.com/eGovFramework/egovframe-runtime/issues/408#issuecomment-5748071038)은 3.5.16 상향 제안을 차기 버전에 반영할 수 있도록 검토한다는 내용이다. 실제 기준은 위 태그의 POM으로 확인한다. [#181의 답변](https://github.com/eGovFramework/egovframe-runtime/issues/181#issuecomment-3230577867)은 센터 스타터와 예제 안내다. 어느 쪽도 Boot 4 호환이나 후속 보안 조치를 승인한 답변은 아니다.

- [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503) (2026-12-20)은 `-egov.N`별 변경 내역·상위 커밋·소스 위치·Maven 저장소 안내 요청이다. Framework·Security에 붙은 `-egov.2`를 Boot의 반영 근거로 쓰지 않는다.
- [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505) (2026-12-22)는 위 두 Critical 권고의 반영 여부, 3.5.18 상당 백포트 계획과 일정, Boot 4 지원 여부를 묻는다. 확인일 현재 두 이슈 모두 공개 댓글이 없다. 제안 본문의 5.1.0 표기를 이 검토의 Beta 2 태그와 동일시하거나 일정을 추정하지 않는다.

## 전환 승인 전 확인 사항

4.3.2에서 출발하면 먼저 [Boot 3 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)에 따라 Java 17 이상·Framework 6·Jakarta API로 옮기고 `javax.servlet` 의존성과 외부 WAS를 점검한다.

1. **기준 기록:** 실제 앱의 동일 프로필에서 변경 전후 `mvn help:effective-pom`과 `mvn dependency:tree` 결과를 [기준 조합](../compatibility/runtime.csv)·배포물·SBOM과 대조한다. 센터 재정의가 남거나 사라진 모듈마다 이유와 대체 근거를 남긴다. Maven 플러그인·Buildpacks는 빌드 설정에서도 확인한다.
2. **회귀 시험:** 운영 대상 JDK·컨테이너에서 앱을 다시 빌드하고 실제 배포 형태(실행 JAR 또는 외부 WAR)로 기동한다. 센터 스타터의 빈 등록, MVC 응답과 JSON 형식, 역할별 허용·거부, Actuator 관리 범위, 사용 중인 JPA 트랜잭션·배치 재시작 결과를 기준판과 비교한다. 기대값과 다른 결과나 미실행 경로를 남긴다.
3. **운영 판단:** 이전 산출물·설정 복구와 필요 시 데이터 복원을 시험한다. 회귀나 복구 실패 시 전환을 보류한다. 시험이 통과해도 센터의 조합 지원 근거와 공급자의 권고별 수정 내역은 따로 확인한다. 기존 [API 검증](../verification/README.md)만으로는 전환을 승인할 수 없다.
