# 실행환경 README에 eGov 자체 빌드의 소스 JAR 찾는 법 안내

> 표준프레임워크센터 검토 요청 · 미제출·미게시 초안

실행환경 README의 ‘주요 라이브러리 버전’ 아래에 **`spring-webmvc` 예시 한 건**을 추가하고 싶습니다. 사용자가 버전표에서 출발해 센터가 배포한 파일을 직접 찾을 수 있도록 하는 문서 변경입니다. 코드나 의존성은 변경하지 않습니다.

1. `v5.1.0-Beta-2`의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)에서 [Spring Framework BOM 버전](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)을 확인합니다. [해당 BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)에서 `spring-webmvc`의 관리 버전은 `6.2.19-egov.2`입니다.
2. [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)의 좌표 `org.springframework:spring-webmvc:6.2.19-egov.2`를 확인한 뒤 같은 좌표의 [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)(classifier: `sources`)을 찾습니다.

관리 버전은 앱에 실제 포함된 버전과 다를 수 있고, 소스 JAR만으로는 어떤 수정 커밋이 반영됐는지 확정할 수 없습니다.

## 센터에 여쭙고 싶은 사항

1. [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 소스 위치 문의 중 배포 파일을 찾는 방법만 먼저 README PR로 제안해도 될까요? 이 모듈의 빌드 기준 태그나 커밋, 반영한 Spring 커밋 목록을 확인할 공개 링크가 있다면 함께 안내하고 싶습니다.
2. README 변경과 별개로, `5.1.0-Beta-2`의 `CVE-2026-40984`는 [적용 방법 FAQ](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)에만 보이고 [배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)에는 보이지 않습니다. 이 실행환경의 조치 이력을 인용할 때 어느 목록을 기준으로 삼으면 될까요?

Spring Boot 지원 범위는 [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 별도 논의로 남겨 두고, 이번 예시에서는 다루지 않겠습니다.
