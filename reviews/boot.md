# Spring Boot 지원 경로와 전환 조건

2026-12-29 기준 **센터가 안내한 실행환경 5.1 베타의 Boot는 3.5.16이고, Spring의 OSS 지원이 남은 계열은 4.1.x와 4.2.x다.** [센터의 4.3.2 → 5.1.0 전환 가이드](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=75&bbsId=3&nttId=1824)도 Java 17·Boot 3.5.16·Framework 6.2.19-egov.2를 기준으로 한다. 이 가이드를 따라도 Boot의 OSS 지원은 재개되지 않는다. 반대로 Spring의 Boot 4 전환 안내는 센터의 조합 지원 근거가 아니다.

## 실행환경별 선택지

| 기준과 공개 지원 종료 근거 | 현행 실행환경 유지 | 같은 계열의 상용 지원 | OSS 지원 계열로 전환 |
| --- | --- | --- | --- |
| [4.3.2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L85) · [2.7.18 종료 발표](https://spring.io/blog/2023/11/23/spring-boot-2-7-18-available-now) 2023-11-23 | Java 8·`javax.servlet` 기준으로 신규 8건과 이전 4건의 사용 조건 및 센터 반영 내역을 대조한다. | 2.7.x 종료 월은 2029-06. 신규 권고 중 2.7.18에 해당하는 11월분은 2.7.36, 12월분은 2.7.37이 동일 계열 수정판이다. | Java 17·Jakarta 이행과 Boot 4 전환을 나눠 검토한다. |
| [5.1.0-Beta-2 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L92-L93) · [3.5.16 종료 발표](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now) 2026-06-25 | Java 17·`jakarta.servlet` 기준으로 신규 11건을 대조한다. #505의 두 권고에 대한 답변만으로 나머지를 판정하지 않는다. | 3.5.x 종료 월은 2032-06. 3.5.16에 해당하는 11월분의 수정판은 3.5.18, 12월분은 3.5.19다. | Framework 7·Servlet 6.1·스타터 변경을 포함해 센터가 지원하는 조합이 있는지 확인한다. |

[Spring 지원 정책](https://spring.io/support-policy/)상 Boot 마이너 계열의 지원 기간은 OSS 최소 13개월, 구독 시 최소 25개월이다. 메이저의 마지막 마이너(2.7·3.5 등)에 추가되는 5년은 **Enterprise 전용**이다. [Boot 지원표](https://spring.io/projects/spring-boot#support)와 [공개 데이터](https://spring.io/page-data/projects/spring-boot/page-data.json)의 `ossSupportEnd`·`enterpriseSupportEnd`는 계열별 종료 월이지 특정 패치나 센터 조합의 보장 기한이 아니다. 2.7.x의 OSS 종료 월은 2023-06으로 표시되지만 실제 종료를 명시한 2.7.18 발표는 11월이다.

## 5.1.0-Beta-2에서 3.5.16 이후 경로 선택

3.5.16 발표 당시 Spring은 4.0.x·4.1.x를 안내했지만, [2026-12-17의 4.0.11 발표](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)에서 4.0.x의 OSS 종료와 4.1.x·4.2.x 전환을 안내했다. **권고의 OSS 수정판과 현재 지원 중인 계열을 구분한다.**

| 계열 | OSS 종료 월 | Enterprise 종료 월 | 선택 조건 |
| --- | --- | --- | --- |
| 3.5.x | 2026-06 | 2032-06 | 센터 경로는 권고별 반영 공지와 배포 좌표가 필요하다. [Enterprise](https://enterprise.spring.io/lts-releases/) 경로는 구독 자격과 `-egov.N` 혼용 시 지원 범위를 공급자에게 확인한다. |
| 4.0.x | 2026-12 | 2027-12 | #505에서 언급한 4.0.10도 OSS 지원이 끝난 계열이다. 4.0 전환 지침은 변경점 파악에 쓰며, 이 계열로 운영 배포할 필요가 있다는 뜻이 아니다. |
| 4.1.x | 2027-07 | 2028-07 | [4.1.4 발표](https://spring.io/blog/2026/12/17/spring-boot-4-1-4-available-now) 기준으로 아래 조합과 다음 전환 시점을 검토한다. |
| 4.2.x | 2027-12 | 2028-12 | [4.2.1 발표](https://spring.io/blog/2026/12/17/spring-boot-4-2-1-available-now) 기준으로 Framework·Security·Batch 등 4.1과 다른 조합을 별도 시험한다. |

2026-12-29 [Maven Central의 `org.springframework.boot:spring-boot` 목록](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot/maven-metadata.xml)에서 각 계열의 마지막 정식 버전은 순서대로 `3.5.16`·`4.0.11`·`4.1.4`·`4.2.1`이었다. [Enterprise 공개 목록](https://enterprise.spring.io/page-data/projects/spring-boot/page-data.json)의 `3.5.19`는 Central의 3.5.x에서 확인되지 않는다. 상용 소스·바이너리·비공개 자료는 반입하거나 재배포하지 않는다.

**채택 판단:** 센터 지원이 필요한 5.1 베타 앱에서는 3.5.16을 비교 기준으로만 두고, 현재 자료만으로 3.5.x 유지나 Boot 4 운영 전환을 승인하지 않는다. 센터와 구독 공급자의 지원 범위는 각각 확인한다.

- **3.5.x 유지가 필요한 경우:** 센터 공지의 권고별 대상 모듈·반영 버전과 앱 배포물의 좌표를 맞춘다. 구독 경로라면 공급자가 실제 혼용 조합을 지원하는지와 센터가 해당 교체를 지원하는지를 따로 기록한다. 임시 조치에 의존할 때는 담당자·재검토일·미확인 권고와 조치 종료 조건을 남긴다.
- **OSS 지원이 필수인 경우:** 3.5.x와 4.0.x는 제외한다. 센터와 WAS가 모두 허용하는 후보 중 4.2.1은 OSS 잔여 기간이 더 길고, 4.1.4는 4.2 조합을 지원하지 않는 연동 제품이 있을 때 비교할 대상이다. 지원 조합이 확인되지 않으면 격리된 전환 시험과 운영 채택을 구분한다. 외부 WAS가 Servlet 6.0까지만 지원하면 두 후보 모두 WAS 전환이 먼저다.

### 부모 POM과 실행 조건 비교

[FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 5.1 Boot 예시는 `org.egovframe.boot:egovframe-boot-starter-parent:5.1.0`을 쓴다. [Beta 2의 이 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L5-L24)는 `spring-boot-starter-parent:3.5.16`을 상속하고 [Spring 버전을 재정의](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L70-L75)한다. 루트의 `spring.boot.version`만으로 앱의 실제 의존성을 판단할 수 없다. 아래 4.x 두 열은 비교용 Spring 원본 BOM이며 센터의 대체 BOM이 아니다.

| 항목 | 센터 5.1 Beta 2 | [4.1.4 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | [4.2.1 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom) |
| --- | --- | --- | --- |
| Framework / Security | 6.2.19-egov.2 / 6.5.11-egov.2 | 7.0.12 / 7.1.4 | 7.1.1 / 7.2.1 |
| Batch / Integration | 5.2.6-egov.2 / 6.5.10-egov.2 | 6.0.7 / 7.1.4 | 6.1.1 / 7.2.1 |
| Spring Data BOM | 2025.0.13 | 2026.0.4 | 2026.1.1 |
| 최소 Java / 외부 Servlet 컨테이너 | [3.5 기준 17 / 5.0 이상](https://docs.spring.io/spring-boot/3.5/system-requirements.html) | [17 / 6.1 이상](https://docs.spring.io/spring-boot/4.1/system-requirements.html) | [17 / 6.1 이상](https://docs.spring.io/spring-boot/4.2/system-requirements.html) |

- Servlet 행은 Boot 자체의 요구 조건이다. 내장 Tomcat 기준은 3.5의 10.1에서 4.1·4.2의 11.0으로 바뀐다. Java 17과 `jakarta.servlet`이 같아도 Servlet 6.0 전용 WAS는 두 후보의 요건을 충족하지 않는다.
- Cloud 사용 시 [센터의 2025.0.3](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L37)도 별도 대조한다. [Spring Cloud 호환표](https://spring.io/projects/spring-cloud)는 Boot 3.5에 2025.0.x, 4.1에 2025.1.2부터의 2025.1.x를 연결한다. [Cloud 2026.0.1 발표](https://spring.io/blog/2026/12/18/spring-cloud-2026-0-1-has-been-released/)는 Boot 4.2.1 기반임을 명시한다.
- [4.0 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)에 따라 이용 가능한 최신 3.5.x에서 폐기 예정 API를 정리한다. Jakarta EE 11과 모듈 분리에 맞춰 MVC·보안 스타터와 테스트 의존성, 자동 설정을 대조한다. [4.1](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.1-Release-Notes)에서는 `layertools` 삭제에 따른 이미지 빌드 변경을, [4.2](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)에서는 `RestTemplate` 지원의 폐기 예고와 전달 헤더 설정 변경을 확인한다.

## 권고 대조표 읽기

[boot.csv](boot.csv)는 [신규](../advisories/egov.3.csv)와 [이전 선별분](../advisories/prior.csv)에서 제품이 `Spring Boot`인 19건을 한 건당 한 행으로 대조한다. `_43`은 4.3.2, `_51`은 5.1.0-Beta-2다. 각 기준 버전의 `decision`과 일치한 `range`·`fixes`만 원장에서 옮겼다. 범위 밖이면 두 칸을 비운다. `oss_fixes`는 다른 계열도 포함한 원문 공개 수정판, `check`는 설정·빌드 명세에서 볼 조건, `advisory`는 Spring 원문이다. 대상 모듈은 원장의 계열별 `modules`를 본다. Boot BOM이 관리하는 다른 제품과 [핵심 후보](README.md)는 합산하지 않는다.

- 신규 15건 중 공통 8건, 3.5.16만 3건, 양쪽 범위 밖 4건이다. 마지막 4건도 Boot 4 전환 시 다시 대조한다. 이전 4건은 모두 2.7.18에서만 반영 여부 확인 대상이다. [센터 공지 원장](../history/official.csv)에 제품명이 Spring Boot인 행은 0건이다. 이는 미조치 또는 실제 노출 판정이 아니다.
- [CVE-2026-59411](https://spring.io/security/cve-2026-59411/)은 두 기준 중 3.5.16만 해당한다. Cloud Foundry·Servlet·Actuator와 기본 웹 보안의 결합을 확인한다. 즉시 전환이 어렵다면 원문의 자체 보안 구성 대안을 검토하되 적용 전 정상 인가 동작을 검증한다.
- [CVE-2026-59414](https://spring.io/security/cve-2026-59414/)는 두 기준 모두 해당한다. `EndpointRequest`·`PathRequest` 사용과 경로 처리 기준이 관건이다. 앞 권고의 자체 보안 구성 대안을 이 건에 적용된 조치로 보지 않는다.

위 두 권고의 3.5.x 범위는 3.5.0–3.5.17이고, 3.5.18은 Enterprise 전용이다. 당시 OSS 수정판은 4.0.10·4.1.3이다. **3.5.18도** 12월의 [CVE-2026-59463](https://spring.io/security/cve-2026-59463/)·[CVE-2026-59464](https://spring.io/security/cve-2026-59464/) 범위에 들어간다. 이 두 건의 수정판은 3.5.19(Enterprise)와 4.0.11·4.1.4·4.2.1(OSS)이다. 11월 두 건의 반영 여부와 구분해 확인한다.

## 센터 지원 근거의 범위

[11월 17일 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [11월 26일 베타 안내](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1975)는 5.1 베타의 Boot 3.5.16 지원을 명시한다. [#408 답변](https://github.com/eGovFramework/egovframe-runtime/issues/408#issuecomment-5748071038)은 상향 제안 검토, [#181 답변](https://github.com/eGovFramework/egovframe-runtime/issues/181#issuecomment-3230577867)은 스타터와 예제 안내다. 어느 쪽도 후속 권고의 조치 내역이나 Boot 4 지원 일정은 아니다.

[#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)는 실행환경 5.x 전반을 묻지만, [추가 문의](../contribution/boot-review.md)는 5.1 베타 스타터를 쓰는 앱의 유지·전환 판단에 필요한 내용으로 좁힌다. [센터 공지](https://egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6)나 [기술지원 답변](https://www.egovframe.go.kr/home/sub.do?menuNo=69)이 있으면 [Beta 2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)와 후속 배포를 구별해 적용한다. 부모 POM의 `5.1.0`은 정식판의 증거가 아니며, 다른 모듈의 `-egov.2` 표기는 Boot 조치 근거가 아니다. [표준프레임워크 5.x 지원 종료 월](../compatibility/support.md)도 Boot 4 지원 개시일이나 3.5.x 패치 제공 기한이 아니다.

## 전환 승인 전 확인 사항

4.3.2에서 출발하면 먼저 [Boot 3 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)에 따라 Java 17 이상·Framework 6·Jakarta API로 옮기고 `javax.servlet` 의존성과 외부 WAS를 점검한다.

1. **기준 기록:** 실제 앱의 동일 프로필에서 변경 전후 `mvn help:effective-pom`과 `mvn dependency:tree` 결과를 [기준 조합](../compatibility/runtime.csv)·배포물·SBOM과 대조한다. 센터 재정의가 남거나 사라진 모듈마다 이유와 대체 근거를 남긴다. Maven 플러그인·Buildpacks는 빌드 설정에서도 확인한다.
2. **회귀 시험:** 운영 대상 JDK·컨테이너에서 앱을 다시 빌드하고 실제 배포 형태(실행 JAR 또는 외부 WAR)로 기동한다. 센터 스타터의 빈 등록, MVC 응답과 JSON 형식, 역할별 허용·거부, Actuator 관리 범위, 사용 중인 JPA 트랜잭션·배치 재시작 결과를 기준판과 비교한다. 기대값과 다른 결과나 미실행 경로를 남긴다.
3. **운영 판단:** 이전 산출물·설정 복구와 필요 시 데이터 복원을 시험한다. 회귀나 복구 실패 시 전환을 보류한다. 시험이 통과해도 센터의 조합 지원 근거와 공급자의 권고별 수정 내역은 따로 확인한다. 기존 [API 검증](../verification/README.md)만으로는 전환을 승인할 수 없다.
