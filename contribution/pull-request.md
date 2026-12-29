# docs: README에 eGov 자체 빌드의 POM과 소스 JAR 조회 예시 추가

> **검토용 초안 · 미제출** — 아래는 [공식 PR 양식](https://github.com/eGovFramework/egovframe-runtime/blob/main/.github/pull_request_template.md)에 맞춘 문안입니다. 업스트림 변경이나 승인 기록이 아닙니다. [기여 절차](https://github.com/eGovFramework/egovframe-runtime#기여하기)에 따라 #503에서 먼저 범위를 논의하고, 합의한 문안을 포크의 별도 브랜치에 적용한 뒤 필요한 테스트를 작성하고 전체 테스트 통과를 확인합니다. 제출자가 실제 결과와 공개 범위를 검토·승인한 뒤에만 PR을 제출합니다.

## 수정 사유 Reason for modification

- [ ] 버그수정 Bug fixes
- [ ] 기능개선 Enhancements
- [ ] 기능추가 Adding features
- [X] 기타 Others — README 문서 보완

[#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 요청 중 사용자가 센터 Maven 저장소에서 배포 파일을 찾는 방법만 다룹니다. 변경 커밋 공개 요청을 종결하거나 [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 Spring Boot 지원 범위에 답하는 변경은 아닙니다.

## 수정된 소스 내용 Modified source

[루트 README의 ‘주요 라이브러리 버전’](https://github.com/eGovFramework/egovframe-runtime#주요-라이브러리-버전)에서 Spring Boot 설명 다음, ‘요구사항’ 직전에 다음 문단만 추가하는 안입니다. 코드·POM·배포 파일은 변경하지 않습니다.

```markdown
**eGov 자체 빌드의 배포 파일 확인 예시**

`v5.1.0-Beta-2`의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)이 가져오는 [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)에서 `spring-webmvc`의 관리 버전을 확인할 수 있습니다.
[표준프레임워크 Maven 저장소](https://maven.egovframe.go.kr/maven/)에서 같은 좌표 `org.springframework:spring-webmvc:6.2.19-egov.2`의 [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)과 [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)을 받을 수 있습니다.

관리 버전은 애플리케이션에 실제 포함된 버전과 다를 수 있습니다. 파일명만으로 개별 수정의 반영 여부를 판단하지 말고, 실행환경별 [배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [적용 방법 FAQ](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)를 구분해 확인하세요.
```

**검토 근거** — 2026-12-29 사전 대조(Phase 2)에서 예시 GAV의 POM과 소스 JAR을 확인했습니다. 수정 커밋, 재배포 조건, 동일 바이너리 재현 여부는 확인하지 않았습니다. Micrometer `CVE-2026-40984`는 4.3.2에서 공지와 FAQ 양쪽에 있지만 5.1.0-Beta-2에서는 FAQ에만 있어, README에 조치 목록을 합쳐 싣지 않는 안입니다.

## JUnit 테스트 JUnit tests

- [ ] JUnit 테스트 JUnit tests
- [ ] 수동 테스트 Manual testing

초안 단계로 미실행입니다. 기존 파일 조회는 이 PR의 테스트 결과가 아닙니다. 문안 적용 후 다음 항목을 확인합니다.

1. GitHub 미리보기에서 기존 버전표와 Spring Boot 설명이 유지되고 예시가 ‘요구사항’ 앞의 별도 문단으로 보이는지 확인합니다.
2. 루트 POM의 `spring.framework.version`부터 BOM의 `spring-webmvc` 항목까지 따라가서 모듈 POM의 GAV와 소스 파일명 `spring-webmvc-6.2.19-egov.2-sources.jar`를 대조합니다.
3. 공지 링크는 게시물 1972, FAQ 링크는 0944로 각각 연결되는지 확인합니다.

## 테스트 브라우저 Test Browser

- [ ] Chrome
- [ ] Firefox
- [ ] Edge
- [ ] Safari
- [ ] Opera
- [ ] Internet Explorer
- [ ] 기타 Others

브라우저 검토 전입니다. 실제 사용한 브라우저만 표시합니다.

## 테스트 스크린샷 또는 캡처 영상 Test screenshots or captured video

변경 전후 캡처는 없습니다. 문안 적용 후 같은 화면 폭에서 버전표 하단부터 ‘요구사항’까지 비교하고, 공개 가능한 README 영역만 캡처합니다.
