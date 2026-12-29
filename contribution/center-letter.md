# 실행환경 5.1 자체 빌드 문의: spring-webmvc 6.2.19-egov.2의 소스와 배포본 확인 방법

표준프레임워크센터 담당자님께,

안녕하세요. [실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)에서 논의 중인 자체 빌드의 변경 내역과 소스 위치에 관해 한 가지 예로 문의드립니다. 사용자가 배포 파일을 직접 찾고, 어떤 소스로 빌드했는지는 센터의 공개 자료를 근거로 확인할 수 있도록 안내하고 싶습니다.

실행환경 `v5.1.0-Beta-2`의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)이 가져오는 [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)에서 `spring-webmvc`의 관리 버전은 `6.2.19-egov.2`입니다. 센터 Maven 저장소에서 `org.springframework:spring-webmvc:6.2.19-egov.2`의 [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom), [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar), [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar)을 찾았습니다. 다만 모듈 POM의 소스 저장소 주소는 Spring Framework 원본을 가리켜, 이 배포본의 수정 이력까지는 확인하기 어려웠습니다.

1. **소스와 배포본의 관계** — 위 소스 JAR이 바이너리 빌드에 사용한 소스에 해당하나요? 이 버전의 기준 태그와 반영한 수정 커밋 또는 패치 목록을 확인할 수 있는 공개 주소가 있다면 부탁드립니다. 별도 자료가 없다면 소스 JAR을 어디까지 근거로 인용해도 되는지 알려 주시면 감사하겠습니다.
2. **README 안내 범위** — 기존 [Maven 저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)을 반복하지 않고, ‘주요 라이브러리 버전’ 아래에 위 예시로 관리 버전과 소스 JAR을 찾는 방법만 추가하는 문서 PR을 제안해도 될까요? 가능하다면 #503에서 대상 브랜치와 문서 확인 방법을 먼저 협의하겠습니다.

파일 이름이나 버전만으로 특정 수정의 반영 여부를 판단하지 않겠습니다. 기존 안내가 있다면 해당 링크만 알려 주셔도 충분합니다.

감사합니다.
