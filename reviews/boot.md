# Spring Boot 지원 경로와 전환 조건

2026-12-29 기준 두 실행환경의 Boot 기준판은 모두 해당 계열의 마지막 OSS 릴리스다. **같은 계열을 유지하려면 센터의 별도 조치 근거나 계약에 따른 지원 범위를 확인해야 한다.** Spring이 공개한 다른 계열의 수정판은 전환 검토 자료이지 표준프레임워크에서 지원하는 대체 버전이 아니다.

## 실행환경별 선택지

| 기준과 공개 지원 종료 근거 | 현행 실행환경 유지 | 같은 계열의 상용 지원 | OSS 지원 계열로 전환 |
| --- | --- | --- | --- |
| [4.3.2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/v4.3.2-Final/pom.xml#L85) · [2.7.18 종료 발표](https://spring.io/blog/2023/11/23/spring-boot-2-7-18-available-now) 2023-11-23 | Java 8·`javax.servlet` 기준을 유지할 때는 신규 8건과 이전 4건의 사용 조건 및 센터 반영 내역을 대조한다. | 2.7.x 지원표상 2029-06까지. 신규 11월분은 2.7.36, 12월분은 2.7.37이 권고에 표시된 동일 계열 수정판이다. | Java 17·Jakarta 이행부터 별도 계획한다. Boot 3은 전환 단계이며 3.5.16에서 멈춰도 OSS 지원은 재개되지 않는다. |
| [5.1.0-Beta-2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L93) · [3.5.16 종료 발표](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now) 2026-06-25 | Java 17·`jakarta.servlet` 기준으로 신규 11건을 대조한다. 특히 #505의 두 권고를 구분한다. | 3.5.x 지원표상 2032-06까지. 11월분은 3.5.18, 12월분은 3.5.19다. 3.5.18도 12월 두 건의 범위에 든다. | Java 17만으로 충분하지 않다. Framework 7·Servlet 6.1·스타터 변경을 포함해 Boot 4 대응 실행환경을 확인한다. |

[Spring 지원 정책](https://spring.io/support-policy/)의 마지막 마이너 계열 연장 기간은 **Enterprise**에 해당한다. 종료 월은 [Boot 지원표](https://spring.io/projects/spring-boot#support)와 [공개 데이터](https://spring.io/page-data/projects/spring-boot/page-data.json)의 `enterpriseSupportEnd` 기준이며 계약별 제공 범위·권리나 특정 패치의 보장 기한이 아니다. 2.7.x의 `ossSupportEnd`는 2023-06으로 표시되지만 실제 2.x 종료를 명시한 2.7.18 발표는 위와 같이 11월이다. 상용판 번호는 공개 권고에서만 대조한다. 계약 자격·제공 좌표·조합 지원은 공급자에게 확인하며 상용 소스·바이너리·비공개 자료를 반입하거나 재배포하지 않는다.

**현재 공개 경로:** 3.5.16 발표 당시에는 4.0.x·4.1.x를 안내했지만, 2026-12-17 [4.0.11 발표](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)는 4.0.x의 OSS 종료와 4.1.x·4.2.x 전환을 안내한다. 같은 날 [4.1.4](https://spring.io/blog/2026/12/17/spring-boot-4-1-4-available-now)와 [4.2.1](https://spring.io/blog/2026/12/17/spring-boot-4-2-1-available-now) 발표에는 12월 Boot 권고 4건이 실렸다. 지원표의 OSS 종료 월은 각각 2027-07·2027-12다. 11월 권고에 나온 4.0.10·4.1.3은 당시 수정판이지 현재 목표 버전이 아니다.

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

1. **사용 근거:** 실제 애플리케이션의 유효 POM·의존성 해석 결과와 배포 명세에서 Boot 버전, 스타터, Actuator, 보안 구성을 확인한다. Maven 플러그인·Buildpacks는 운영 JAR이 아닌 빌드와 시험 설정에서도 확인한다.
2. **호환성:** [Boot 3 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)에 따라 2.7에서 Java 17 이상·Framework 6·Jakarta API로 옮길 때 기존 `javax.servlet` 의존성과 외부 WAS를 함께 점검한다. [Boot 4 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)은 사용 가능한 최신 3.5.x부터 시작한다. Framework 7·Jakarta EE 11·Servlet 6.1 요구와 모듈 분리를 반영해 [기준 조합](../compatibility/runtime.csv)의 Framework 5.3/6.2, Security 5.8/6.5, Spring Cloud 및 센터 스타터를 다시 대조한다. Boot 속성만 덮어쓰지 않는다.
3. **승인 근거:** 대상 실행환경·JDK·컨테이너·Boot 조합에 대한 센터 지원 근거와 공급자 수정 내역을 확보한다. 변경 전후 의존성·SBOM 차이, 애플리케이션 기동·정상 인가·관리 기능·WAR 배포 등 해당 경로의 회귀 결과와 복구 절차를 기록한다. 근거가 부족하면 공식 지원 조합으로 채택하지 않고 확인을 보류한다. 기존 [API 검증](../verification/README.md)만으로는 전환을 승인할 수 없다.
