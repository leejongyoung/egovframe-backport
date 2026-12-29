# [실행환경 #505](https://github.com/eGovFramework/egovframe-runtime/issues/505) 댓글 초안 · 미게시

안녕하세요. 실행환경 5.x 사용자가 **Spring Boot 3.5.x를 유지할 때 받을 수 있는 보안 조치**와 **OSS 지원 계열로 전환할 때 센터가 지원하는 조합**을 구분해 안내해 주실 수 있을까요?

2026-12-29 기준, [실행환경 v5.1.0-Beta-2의 루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73-L93)에서 `spring.boot.version`은 `3.5.16`입니다. 이 태그의 설정을 5.x 전체에 일반화하거나, Spring Framework·Security의 `-egov.2` 표기만으로 Boot 권고의 반영 여부를 판단하기는 어렵습니다.

- **3.5.x 유지:** [3.5.16 발표(2026-06-25)](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now)에 따르면 이 버전이 3.5.x의 마지막 OSS 릴리스입니다. [Spring 지원표](https://spring.io/projects/spring-boot#support)의 2032년 6월은 [상용 지원](https://spring.io/support-policy/) 종료 시점으로, 센터의 지원 기한이나 일반 사용자의 수정판 이용 권한을 뜻하지 않습니다.
- **권고별 차이:** [CVE-2026-59411](https://spring.io/security/cve-2026-59411/)은 Cloud Foundry에서 Actuator와 기본 웹 보안을 쓰는 Servlet 애플리케이션, [CVE-2026-59414](https://spring.io/security/cve-2026-59414/)는 `EndpointRequest`·`PathRequest`의 경로 처리와 관련됩니다. 두 권고 모두 `3.5.16`을 영향 버전 범위에 포함하며, `3.5.18`은 상용 지원 전용 수정판입니다. [12월](https://spring.io/security/cve-2026-59463/) [후속 권고](https://spring.io/security/cve-2026-59464/)에는 `3.5.18`도 영향 범위에 들어가므로 이후 권고를 어떻게 검토하는지도 궁금합니다.
- **OSS 계열 전환:** 두 권고에 기재된 OSS 수정판은 `4.0.10`과 `4.1.3`이지만, Spring은 [4.0.11 발표(2026-12-17)](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)에서 4.0.x의 OSS 지원 종료와 4.1.x 또는 4.2.x로의 전환을 안내했습니다. [Boot 4 전환 가이드](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)는 Spring Framework 7과 Servlet 6.1을 요구하고 스타터 변경도 설명합니다. 이 안내만으로 현 실행환경에서 Boot 버전만 바꾸는 조합이 지원된다고 보기는 어렵습니다.

이에 다음 세 가지를 여쭙습니다.

1. 두 권고 각각에 대해 센터가 확인한 **대상 실행환경 버전·적용 조건·조치 여부**와 근거 공지가 있나요? 조치 전이라면 권고별로 안내할 수 있는 임시 대응이 있을까요?
2. 3.5.x를 유지하는 사용자를 위해 **`3.5.18`의 두 수정 사항에 상응하는 백포트**를 검토하고 계신가요? 이후 Boot 권고의 선정 기준과 지원 기간, 배포 계획이 있다면 공개 가능한 일정도 부탁드립니다.
3. **Boot 4.x를 공식 지원하는 실행환경**이 있거나 준비 중인가요? 대상 실행환경과 Boot·센터 스타터·JDK·외부 WAS의 지원 조합, 단계별 전환 지침을 확인할 곳이 있으면 안내 부탁드립니다. 일정이 미정이라면 검토 결과를 공지할 채널만 알려 주셔도 도움이 되겠습니다.
