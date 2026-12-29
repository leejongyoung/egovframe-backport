문의하신 `spring-webmvc`를 예로 들어, [README에 안내된 Maven 저장소](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)에서 소스 JAR을 찾는 방법을 공유합니다.

실행환경 `v5.1.0-Beta-2`의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)이 [가져오는](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514) [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)에서 `spring-webmvc`의 관리 버전은 `6.2.19-egov.2`입니다. 같은 버전의 [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)과 [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)을 확인했고, 소스 JAR에는 `DispatcherServlet.java` 등이 들어 있습니다.

다만 이 파일들만으로는 [배포 바이너리](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar)를 빌드할 때 사용한 소스의 태그나 커밋, 반영한 Spring 커밋 목록을 확인하기 어려웠습니다. 이를 확인할 수 있는 공개 링크가 있다면 안내해 주실 수 있을까요?

우선 README에 위 예시로 관리 버전과 소스 JAR을 찾는 방법만 추가하는 PR을 제안해도 될까요?
