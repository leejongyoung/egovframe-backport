# PR 제목

[문서] README에 Spring Framework BOM에서 spring-webmvc 소스 JAR을 찾는 예시 추가

# PR 본문

## 수정 사유 Reason for modification

- [ ] 버그수정 Bug fixes
- [ ] 기능개선 Enhancements
- [ ] 기능추가 Adding features
- [X] 기타 Others — README 문서 보완

관련 이슈: [#503 eGov 자체 빌드의 변경 내역과 소스 위치 공개 요청](https://github.com/eGovFramework/egovframe-runtime/issues/503)

[주요 라이브러리 버전](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L127-L154)에서 eGov 자체 빌드의 버전을 확인한 사용자가 해당 모듈의 소스도 찾아볼 수 있도록 예시를 추가합니다. 이슈에서 요청한 내용 중 배포된 소스의 위치만 다룹니다. 빌드별 변경 내역이나 특정 수정의 반영 여부는 이 예시로 확인할 수 없습니다.

## 수정된 소스 내용 Modified source

`README.md`의 Spring Boot 설명과 ‘요구사항’ 사이에 `v5.1.0-Beta-2` 기준 예시를 추가합니다. 루트 POM에서 가져오는 Spring Framework BOM을 따라가 `spring-webmvc`의 관리 버전을 확인하고, 모듈 POM과 같은 버전의 소스 JAR을 받는 방법을 안내합니다. 애플리케이션에 실제 포함된 버전은 관리 버전과 다를 수 있음을 명시합니다.

[기존 Maven 저장소 안내](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)는 그대로 두며 코드와 POM은 변경하지 않습니다.

## JUnit 테스트 JUnit tests

- [ ] JUnit 테스트 JUnit tests
- [X] 수동 테스트 Manual testing

문서만 변경하므로 실행환경 빌드와 JUnit 테스트는 실행하지 않았습니다. 다음 항목을 수동으로 확인했습니다.

- `main`의 `89b47b26`을 기준으로 변경안을 적용하고 `README.md`만 변경되는지 확인했습니다.
- BOM의 관리 좌표와 모듈 POM의 좌표가 모두 `org.springframework:spring-webmvc:6.2.19-egov.2`이고, 같은 버전의 소스 JAR에 `DispatcherServlet.java`가 있는지 확인했습니다.

## 테스트 브라우저 Test Browser

- [ ] Chrome
- [ ] Firefox
- [ ] Edge
- [ ] Safari
- [ ] Opera
- [ ] Internet Explorer
- [X] 기타 Others — WebKit

로컬 Markdown 렌더러로 변환한 변경 전후 문서를 WebKit에서 화면 폭 900px로 비교했습니다. GitHub 미리보기나 Safari에서 확인한 결과는 아닙니다.

## 테스트 스크린샷 또는 캡처 영상 Test screenshots or captured video

캡처는 첨부하지 않았습니다. 변경 전에는 Spring Boot 설명 다음에 바로 ‘요구사항’이 표시됐고, 변경 후에는 그 사이에 예시 제목, 두 단계의 번호 목록과 주의 문구가 표시됐습니다. 추가된 링크 5개는 모두 HTTPS입니다.
