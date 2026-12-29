# 4.3.2 · Spring Security 5.8.x 공식 수정 이력

2026-12-29 기준. [신규 원장](../advisories/egov.3.csv)의 Spring Security 14건 중 `decision_43`이 `기존 BOM 백포팅 후보`인 **4건 모두 5.8.29가 상용 지원 전용**이다. 원문이 제시한 공개 수정판은 **7.1.3과 7.0.9**로, 4.3.2에서 Security만 교체할 수 있는 5.8.x 공개 수정판은 아니다. 나머지 10건은 [제품별 대조표](security.md)의 7.x 범위이며 별도 제품인 Spring Authorization Server는 합산하지 않는다.

## 지원 종료와 배포 기록

- **Spring OSS:** [Security 지원표 원자료](https://spring.io/page-data/projects/spring-security/page-data.json)의 5.8.x는 최초 2022-11, OSS 종료 2023-12다. 이후 [2024-03-01 일정 조정 공지](https://spring.io/blog/2024/03/01/support-timeline-announcement-for-spring-framework-6-0-x-and-5-3-x)는 5.8.x도 Framework 5.3.x와 함께 **2024-08-31**에 OSS 지원을 마치도록 변경했다. [Maven Central의 core 5.8.16](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/5.8.16/) 게시일은 2024-11-18이다. [공개 버전 목록](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/maven-metadata.xml)의 5.8.x 마지막 번호는 5.8.16이지만 게시일이 지원 연장일은 아니다.
- **Spring Enterprise:** 같은 지원표의 5.8.x 종료 월은 **2029-06**이다. [지원 정책](https://spring.io/support-policy)은 Boot 계열에 일정을 연결하고 마지막 부 버전의 구독 지원을 연장한다. [Enterprise 목록](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json)에 5.8.29와 5.8.30이 함께 있어도 아래 권고의 명시 수정판은 5.8.29다. 목록 공개와 [구독 저장소](https://enterprise.spring.io/lts-releases) 이용 권한, 재배포 허가는 구분한다.
- **표준프레임워크 센터:** [지원 일정 대조](../compatibility/support.md)에 기록한 [2026-11-09 공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 4.x 서비스 종료 월도 **2029-06**이다. 이는 센터의 백포팅·호환성 확인 등 서비스 일정이지 Spring 구독이나 개별 수정판 배포 약속이 아니다.

## 2026-11-19 공개분 · 4.3.2 검토 단위 4건

[실행환경 태그의 버전](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L81-L85)과 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L346-L352)에 따라 [센터 `org.springframework.security:spring-security-bom:5.8.16-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom)의 기본 버전 5.8.16을 비교했다. `-egov.2`의 수정 내용은 숫자로 판정하지 않는다. [계열별 질문](line43.md)과 [사용 조건표](security.csv)의 `(cve, line)`별로 다음 자료를 확인한다.

| Spring 원문 | 관리 모듈 | 원문 구간 → Enterprise 전용 | OSS 수정판 | 정상 기능 호환성 확인 |
| --- | --- | --- | --- | --- |
| [CVE-2026-59331](https://spring.io/security/cve-2026-59331/) | `spring-security-rsocket` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | HTTP Basic과 구분해 RSocket 인터셉터의 기본·사용자 지정 변환기 선택과 정상 연결 인증을 대조한다. |
| [CVE-2026-59273](https://spring.io/security/cve-2026-59273/) | `spring-security-web` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | 11월 23일 정정 설명을 기준으로 `ELRequestMatcher` 속성 바인딩과 고정 요청 규칙을 구분하고 업무 경로별 매칭 결과를 비교한다. |
| [CVE-2026-59400](https://spring.io/security/cve-2026-59400/) | `spring-security-oauth2-client` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | OAuth2·OIDC 등록 ID로 클라이언트를 조회하는지, 진단 서식이 `ClientRegistration` 전체 문자열에 의존하는지 확인한다. 실값·로그는 수집하지 않는다. |
| [CVE-2026-59329](https://spring.io/security/cve-2026-59329/) | `spring-security-core` | 5.8.0–5.8.28 → 5.8.29 | 7.1.3 / 7.0.9 | 동기식 `DaoAuthenticationProvider`와 리액티브 인증 관리자를 구분하고 정상 로그인 뒤 사용자와 권한 매핑을 비교한다. |

공개 배포는 Central의 [7.1.3](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/7.1.3/)·[7.0.9](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/7.0.9/)에서 확인했다. 권고별 수정판과 배포 구분은 각 원문의 `Mitigation` 표를 따른다. 네 건 모두 5.7.27과 6.5.13도 `Enterprise Support Only`이므로 Boot 기본 5.7 계열로 되돌리거나 6.5 계열로만 옮기는 것은 공개 수정판 경로가 아니다.

## 센터 조치 이력과 별도 확인분

[2026-11-17 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 2절의 [공식 이력](../history/official.csv)에서 4.3.2의 Security는 6건이다. [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)와 [보관본 대조 기록](../history/reconciliation.md)에서도 추가분 4건이 일치한다. 다음은 **CVE로 연결한 두 공급자의 기록**이며 센터가 해당 Enterprise 패키지를 사용했다는 뜻이 아니다.

| 센터 차수 | Spring 원문 | 5.8.x 수정판(Enterprise 전용) | 당시 OSS 수정판 |
| --- | --- | --- | --- |
| egov.1 | [CVE-2025-22228](https://spring.io/security/cve-2025-22228/) | 5.8.18 | 6.4.4 / 6.3.8 |
| egov.1 | [CVE-2026-22732](https://spring.io/security/cve-2026-22732/) | 5.8.24 | 7.0.4 / 6.5.9 |
| egov.2 | [CVE-2026-22746](https://spring.io/security/cve-2026-22746/) | 5.8.25 | 7.0.5 / 6.5.10 |
| egov.2 | [CVE-2026-41706](https://spring.io/security/cve-2026-41706/) | 5.8.26 | 7.0.6 / 6.5.11 |
| egov.2 | [CVE-2026-47842](https://spring.io/security/cve-2026-47842/) · [CVE-2026-59276](https://spring.io/security/cve-2026-59276/) | 5.8.28 | 7.1.1 / 7.0.7 |

[이전 권고 표본](../advisories/prior.csv) 5건과 11월 19일의 4건은 위 4.3.2 공지 목록에서 확인되지 않는다. 다른 계열의 공지나 같은 수정판 번호로 반영 여부를 추정하지 않는다.

| 이전 표본 | Spring 원문 | 5.8.x 수정판(Enterprise 전용) | 당시 OSS 수정판 |
| --- | --- | --- | --- |
| SAML | [CVE-2026-40988](https://spring.io/security/cve-2026-40988/) · [CVE-2026-41003](https://spring.io/security/cve-2026-41003/) · [CVE-2026-41694](https://spring.io/security/cve-2026-41694/) | 5.8.26 | 7.0.6 / 6.5.11 |
| X.509 | [CVE-2026-47838](https://spring.io/security/cve-2026-47838/) | 5.8.27 | 6.5.11 |
| 내장 LDAP | [CVE-2026-59270](https://spring.io/security/cve-2026-59270/) | 5.8.28 | 7.1.1 / 7.0.7 |

## 유지와 전환을 가르는 확인 자료

1. **4.3.2 유지:** [Boot 2.7.18 원본 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/2.7.18/spring-boot-dependencies-2.7.18.pom)의 Security 기본값은 5.7.11이다. 앱의 유효 POM·의존성 트리와 최종 패키지에서 [센터 BOM의 모듈별 좌표](../compatibility/bom.csv)와 실제 선택 버전을 대조한다. 센터에는 CVE별 반영 차수·배포 좌표를, 구독 공급자에는 Java 8·Framework 5.3.39-egov.2와의 혼용 지원 범위를 각각 확인한다. [원본·센터 산출물 비교](../upstream/security.md)는 출처 근거로만 쓴다.
2. **OSS 지원 계열로 전환:** 원문의 수정판과 현재 지원 조합을 구분한다. 7.0.x의 OSS 종료 월은 2026-12, 7.1.x는 2027-07이다. 비교 예인 [Boot 4.1.4 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom)은 Framework 7.0.12·Security 7.1.4를 관리한다. [4.3.2의 Java 8·javax](../compatibility/runtime.csv)에서 [Java 17 이상·외부 Servlet 6.1 이상](https://docs.spring.io/spring-boot/4.1/system-requirements.html)으로 바뀐다. [5.8 → 6](https://docs.spring.io/spring-security/reference/6.5/migration/index.html)의 `jakarta` 전환·메서드 인가의 `-parameters` 필요 여부와 [6.5 → 7](https://docs.spring.io/spring-security/reference/7.1/migration/index.html)의 [Lambda DSL](https://docs.spring.io/spring-security/reference/6.5/migration-7/configuration.html)을 단계별로 확인한다. [Boot 조합 비교](boot.md)와 위 네 기능의 정상 회귀 결과, 센터·WAS의 지원 근거를 별도로 남긴다.

이 대조는 [검토 상태](README.md)와 기존 HOLD를 변경하지 않으며, 개별 배포의 영향이나 조치 완료를 판정하지 않는다.
