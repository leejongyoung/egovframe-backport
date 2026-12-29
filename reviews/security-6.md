# 실행환경 5.1.0-Beta-2의 Spring Security 6.5 수정 이력

2026-12-29 대조. **검토 대상 4건 모두 Spring이 명시한 6.5 수정판은 구독 전용 `6.5.13`이다.** 공개 수정판은 7.x에 있다. [센터의 Beta-2 배포](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)는 Boot 3.5.16·Framework 6.2.19-egov.2·Security **6.5.11-egov.2** 조합이다. 7.x 모듈 하나를 이 조합에 끼워 넣는 것은 같은 계열의 업데이트가 아니다.

## 어느 지원 일정이 적용되는가

- **Spring OSS:** [Security 지원표](https://spring.io/projects/spring-security#support)와 [원자료](https://spring.io/page-data/projects/spring-security/page-data.json)에서 6.5.x 최초 공개는 2025-05, OSS 종료는 **2026-06**이다. [6.5.11 공개일](https://spring.io/blog/2026/06/09/spring-security-releases-2026-06)은 2026-06-09다. 이 날짜나 Boot의 종료일을 Security 지원 종료일로 쓰지 않는다.
- **Spring Enterprise:** 6.5.x 종료 월은 **2032-06**이다. [지원 정책](https://spring.io/support-policy/)은 관련 프로젝트 일정을 Boot에 맞추고, 3.5 같은 메이저의 마지막 마이너에 구독 지원 5년을 추가한다. [공개 문서 목록](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json)에 6.5.13·6.5.14가 있어도 OSS 배포나 재배포 허가를 뜻하지 않는다. 계약상 제공 버전과 센터판 혼용 시 지원 범위를 공급자에게 확인한다.
- **표준프레임워크센터:** [2026-11-09 공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 [5.x 서비스 종료 월](../compatibility/support.md)도 **2032-06**이다. 이후 백포팅·호환성 확인 등은 종료하고 기술 문의·전환 안내는 계속한다. Beta-2 개별 수정 일정이나 Spring 구독 자격은 이 공지로 알 수 없다.

## 2026-11-19 공개분 중 Beta-2 검토 대상

[공개 원장](../advisories/egov.3.csv)의 `Spring Security` 14건에서 `decision_51`이 `기존 BOM 백포팅 후보`인 4건을 [계열별 대조표](line51.md#spring-security--4건)와 [조건표](security.csv)의 `(cve, 5.1.0-Beta-2)`에 연결했다. [태그 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L74)이 지정한 [센터 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom)의 **기본 버전 숫자**를 비교했다. 모듈은 모두 `org.springframework.security` 그룹이다.

| Spring 권고 | 관리 모듈 | 6.5 범위 → Enterprise 전용 | OSS 수정판 | 배포 명세와 설정에서 대조할 항목 |
| --- | --- | --- | --- | --- |
| [CVE-2026-59331](https://spring.io/security/cve-2026-59331/) | [`spring-security-rsocket`](../compatibility/bom.csv#L117) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | RSocket 접속 정책과 기본 Basic 인증 변환기 사용 여부. HTTP Basic과 구분한다. |
| [CVE-2026-59273](https://spring.io/security/cve-2026-59273/) | [`spring-security-web`](../compatibility/bom.csv#L121) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | 11월 23일 정정된 설명을 기준으로 `ELRequestMatcher` 속성 바인딩과 실제 매칭 규칙을 대조한다. |
| [CVE-2026-59400](https://spring.io/security/cve-2026-59400/) | [`spring-security-oauth2-client`](../compatibility/bom.csv#L113) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | OAuth2·OIDC 등록 명세와 `ClientRegistration` 출력 서식을 확인한다. 실제 로그·비밀값은 수집하지 않는다. |
| [CVE-2026-59329](https://spring.io/security/cve-2026-59329/) | [`spring-security-core`](../compatibility/bom.csv#L108) | 6.5.0–6.5.12 → 6.5.13 | 7.1.3 / 7.0.9 | 로그인 경로의 인증 관리자 타입을 확인한다. 동기식 폼 로그인과 리액티브 인증을 구분한다. |

나머지 **10건**은 [제품별 대조](security.md#두-기준선에서-제외한-10건)에서 7.x만 명시한다. 11월 19일 2건의 OSS 수정판은 각각 [7.1.3·7.0.9](https://spring.io/security/cve-2026-59330/), [7.1.3](https://spring.io/security/cve-2026-59333/)이다. 12월 17일 8건은 모두 [7.2.1·7.1.4·7.0.10](https://spring.io/security/cve-2026-59458/)이다. 7.x로 전환할 때는 이 10건도 다시 대조한다. 별도 제품 Spring Authorization Server는 이 집계에 넣지 않았다.

## 같은 6.5 계열의 이전 수정과 센터 이력

- **6월 9일:** [이전 표본](../advisories/prior.csv)의 SAML 3건과 X.509 1건은 [Spring의 6.5.11 공개 수정 목록](https://spring.io/blog/2026/06/09/spring-security-releases-2026-06)에 있다. 네 건의 6.5 범위는 6.5.10까지다. 이를 11월 권고의 조치 근거로 쓰지 않는다.
- **8월 20일:** 아래 5건에 Spring이 명시한 6.5 범위는 6.5.0–6.5.11, 수정판은 구독 전용 **6.5.12**와 OSS **7.1.1·7.0.7**이다. 센터는 [11월 17일 공지 1972 1절](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)에서 이를 두 차수로 나눠 발표했다.
  - 이전 `egov.1` 3건: [CVE-2026-59270](https://spring.io/security/cve-2026-59270/)은 이전 표본에도 있다. 나머지는 [CVE-2026-41707](https://spring.io/security/cve-2026-41707/)·[CVE-2026-47841](https://spring.io/security/cve-2026-47841/)이다.
  - 추가 `egov.2` 2건: [CVE-2026-47842](https://spring.io/security/cve-2026-47842/)·[CVE-2026-59276](https://spring.io/security/cve-2026-59276/). [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)와도 일치한다.

[공지 원장](../history/official.csv)과 [FAQ 원장](../history/faq.csv)은 [보관한 센터 본문을 대조하는 방식](../history/reconciliation.md)으로 확인했다. 두 목록 모두 11월 19일 검토 대상과 겹치는 번호는 **0건**이다. 공지가 이틀 앞서므로 누락을 미조치로 해석하지 않는다.

## 유지 또는 전환 전 확인

1. **센터판 유지:** [원본과 센터 배포물의 차이](../upstream/security.md)를 참고해 실제 선택된 모듈의 좌표·해시를 확인한다. 센터 후속 공지에서 각 번호와 대상 빌드·BOM을 연결할 수 있는지 확인한다. `-egov.2`와 Spring의 6.5.12·6.5.13을 등가로 보지 않는다.
2. **OSS 전환:** 권고가 지목한 [7.0.9](https://github.com/spring-projects/spring-security/releases/tag/7.0.9)·[7.1.3](https://github.com/spring-projects/spring-security/releases/tag/7.1.3)은 수정 이력이지 전환 목표가 아니다. 7.0.x는 2026-12가 OSS 종료 월이다. [Boot 4.1.4 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom)의 Framework 7.0.12·Security 7.1.4(보안 모듈 OSS 종료 2027-07), [4.2.1 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)의 Framework 7.1.1·Security 7.2.1(2027-12)은 비교용 공개 조합이다. 센터 지원 조합은 별도 확인한다.
3. **호환성:** [Boot 전환 기준](boot.md)으로 Java 17 이상·외부 WAR의 Servlet 6.1 이상과 부모 POM·스타터를 확인한다. Security 7은 [Lambda DSL](https://docs.spring.io/spring-security/reference/6.5/migration-7/configuration.html)이 필요하다. [매처 변경 지침](https://docs.spring.io/spring-security/reference/6.5/migration-7/web.html)에 따라 `AntPathRequestMatcher`·`MvcRequestMatcher` 사용처를 찾고 `PathPatternRequestMatcher`의 컨텍스트 경로를 뺀 절대 경로로 비교한다. 격리 환경에서 정상 기동·로그인·업무별 인가·복구를 확인하기 전에는 배포 호환성을 판단하지 않는다.

이 대조는 [검토 상태](coverage.md)와 HOLD를 변경하지 않으며 개별 배포의 사용 여부·영향·수정 반영을 판정하지 않는다.
