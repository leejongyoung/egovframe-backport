센터의 2026년 11월 17일 보안 패치 배포 공지와 같은 날의 FAQ 「표준프레임워크 보안 백포팅 버전 적용 방법 (v5.1 beta 2, v4.3.2) 및 취약점 해결 목록」에 본문의 `CVE-2026-47884`와 `CVE-2026-47890`이 모두 실행환경 5.1 베타 2의 Spring Framework `-egov.2` 조치 항목으로 나옵니다.

본문의 `spring-webmvc`는 [README에 안내된 Maven 저장소](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)에서 다음과 같이 찾을 수 있습니다.

1. 실행환경 `v5.1.0-Beta-2`의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)이 [가져오는](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514) [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)에서 `org.springframework:spring-webmvc`의 관리 버전은 `6.2.19-egov.2`입니다.
2. [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)과 같은 디렉터리의 [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)에서 `DispatcherServlet.java`를 볼 수 있습니다. 파일명은 `-egov.2`를 포함한 버전 뒤에 `-sources.jar`를 붙입니다.

다만 조치 목록과 소스 JAR만으로는 [같은 버전의 배포 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar)을 어떤 소스로 빌드했는지 알기 어렵습니다. 이 JAR과 기준 Spring 커밋·센터 패치를 연결한 공개 기록이 있다면 안내해 주실 수 있을까요?

우선 README에 위 예시로 관리 버전과 소스 JAR을 찾는 방법만 추가하는 PR을 제안해도 될까요?
