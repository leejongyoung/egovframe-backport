# 실행환경 #505 댓글 대조 근거

**2026-12-29 · 미게시** — [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)는 열려 있고 [공개 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/comments)은 0건입니다. 원문은 두 권고의 조치 여부, 백포트 일정과 Boot 4 지원 계획을 이미 묻습니다. [댓글 문안](issue-505.md)은 권고별 임시 대응의 차이와 외부 WAS를 포함한 전환 조합에 초점을 맞춥니다. 이 대조표는 게시하지 않습니다.

## POM에서 확인한 범위

- [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)에서 [루트의 Maven 버전](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L5-L8)은 `5.1.0`입니다. 이 문자열을 정식 릴리스의 근거로 쓰지 않습니다. [Boot 전용 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L92-L93)과 [같은 태그의 스타터 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L5-L25)는 모두 `3.5.16`을 지정합니다.
- [조회 당시 main의 README](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L152)는 루트에서 스타터용 아티팩트만 개별 관리한다고 설명합니다. 한편 [센터의 스타터 부모](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/Parent/org.egovframe.boot.starter.parent/pom.xml#L5-L25)가 상속하는 [Spring의 배포 POM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-starter-parent/3.5.16/spring-boot-starter-parent-3.5.16.pom)은 다시 `spring-boot-dependencies:3.5.16`을 상속합니다. 루트 속성과 앱의 부모 상속 경로를 구분합니다.
- [센터 저장소의 부모 POM](https://maven.egovframe.go.kr/maven/org/egovframe/boot/egovframe-boot-starter-parent/5.1.0/egovframe-boot-starter-parent-5.1.0.pom)은 처음 웹 조회에서 HTTP 400을 반환했지만, 별도 HTTPS GET에서 받은 17,307바이트는 위 스타터 부모 원문과 일치했습니다(SHA-256 `2da57d81e234c8ce1de1def3970299d71d5d49712bcd3fb6bb02d52052c46c34`). 앱별 버전과 적용 조건은 실제 의존성·구성에서 확인해야 합니다.

## 수정판과 지원 계열의 차이

| 구분 | Spring 공개 근거 | 댓글에서 구분할 점 |
| --- | --- | --- |
| 3.5.x 유지 | [3.5.16 발표](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now) · [지원표](https://spring.io/projects/spring-boot#support)와 [원자료](https://spring.io/page-data/projects/spring-boot/page-data.json) · [지원 정책](https://spring.io/support-policy/) | OSS 종료는 2026-06입니다. 2032-06은 Enterprise 종료 월로, 센터의 지원 기간이나 상용 수정판 이용 자격을 뜻하지 않습니다. |
| 11월 두 권고 | [CVE-2026-59411](https://spring.io/security/cve-2026-59411/) · [CVE-2026-59414](https://spring.io/security/cve-2026-59414/) | 두 건 모두 3.5.0–3.5.17이 범위에 들고 3.5.18은 상용 전용입니다. 전자의 자체 보안 구성 대안을 후자의 요청 매처 문제에도 유효한 것으로 안내하지 않습니다. |
| OSS 전환 | [4.0.11 종료 발표](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now) · [4.1.4](https://spring.io/blog/2026/12/17/spring-boot-4-1-4-available-now) · [4.2.1](https://spring.io/blog/2026/12/17/spring-boot-4-2-1-available-now) · [전환 가이드](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) | 두 권고의 OSS 수정판은 4.0.10·4.1.3입니다. 12월 17일에는 4.0.x OSS 지원이 끝났고 4.1.4·4.2.1이 정식 발표됐습니다. Spring의 전환 안내는 센터의 Framework 7·Servlet 6.1 조합 지원 확인과 별개입니다. |

게시 직전 [이슈와 답변](https://github.com/eGovFramework/egovframe-runtime/issues/505), Spring의 지원 계열, 센터의 공지를 다시 대조합니다. 이미 안내된 질문은 빼고 [문서별 검토](reviews.md)와 [제출 승인](approval.md)을 별도로 확인합니다.
