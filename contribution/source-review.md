# 실행환경 #503 소스 위치 대조

2026-12-29 KST · 내부 검토용. [의견 초안](issue-503.md)은 그대로 둡니다. [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)은 조회 당시 열려 있었고 [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503/comments)은 0건입니다. 아래 예시는 세 요청 중 Maven 저장소 이용 방법만 보완합니다.

| 요청 | 확인한 범위 |
| --- | --- |
| 자체 빌드별 변경 내역 | 반영한 Spring 커밋과 CVE별 수정 목록은 아래 자료로 확인하지 못했습니다. |
| 포크나 패치 위치 | 소스 JAR에서 파일을 열어 볼 수 있지만, 자체 빌드의 포크·패치 위치나 빌드에 사용한 커밋을 알려 주지는 않습니다. |
| README에 Maven 주소 기재 | [main의 버전 표](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L135-L137)와 [저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L213)에 버전과 주소가 이미 있습니다. 주소를 반복하지 않고 관리 버전에서 소스 JAR까지 찾아가는 예시를 제안합니다. |

## 예시의 근거

이슈 본문은 `5.1.0`을 언급합니다. 초안은 [태그 v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/v5.1.0-Beta-2)로 한정합니다. 이 태그는 실행환경 POM의 기준이지 Spring 자체 빌드의 소스 태그가 아닙니다.

1. 루트 POM의 [버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)과 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)를 따라가면 [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)이 `org.springframework:spring-webmvc:6.2.19-egov.2`를 관리합니다. [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)의 좌표도 같습니다. SCM 주소는 [Spring 원본 저장소](https://github.com/spring-projects/spring-framework)를 가리킵니다.
2. [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)에는 `org/springframework/web/servlet/DispatcherServlet.java`가, [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar)에는 같은 경로의 `DispatcherServlet.class`가 있습니다. 바이너리의 `Implementation-Version`은 `6.2.19-egov.2`이지만 두 JAR의 매니페스트에는 소스 커밋이 없습니다. 파일명과 버전 일치만으로 이 소스에서 해당 바이너리를 빌드했다고 판단하지 않습니다.

**조회 한계:** GitHub 이슈·README·태그 POM은 당일 조회했습니다. Maven 네 파일은 웹 조회에서 HTTP 400을 받았지만 별도 HTTPS GET에서 모두 HTTP 200이었습니다. 내려받은 바이트는 [POM 기록](../artifacts/poms.csv)·[소스 기록](../upstream/sources.csv)·[바이너리 기록](../artifacts/checksums.csv)과 대조한 사본과 각각 같았습니다. 게시 전 원문 링크와 새 답변을 다시 확인합니다.
