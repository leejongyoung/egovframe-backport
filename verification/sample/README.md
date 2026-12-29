# 공식 웹 예제의 페이지 이동 표시 검증

[eGovFramework/egovframe-web-sample](https://github.com/eGovFramework/egovframe-web-sample)의 렌더러 한 파일을 계열별로 골라 공개 MVC JAR의 `PaginationInfo`와 렌더링 코드로 실행한다. **원본 예제가 선언한 버전과 다른 조합의 비공식 호환성 시험**이다. 예제의 POM·스크립트는 실행하지 않는다.

| 프로필 | 예제 태그와 원래 선언 | 이 시험의 실행환경 기준 | 실제 `org.egovframe.rte` 의존성 | Spring Framework / Servlet API |
| --- | --- | --- | --- | --- |
| `line43` | [v4.3.0 POM](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/pom.xml) · 실행환경 4.3.0 | [4.3.2](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml) · JDK 8 | `org.egovframe.rte.ptl.mvc:4.3.2` | `5.3.39-egov.2` / `javax.servlet` 4.0.1 |
| `line51` | [v5.0.0 POM](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/pom.xml) · Web 설정 부모 5.0.0 | [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/pom.xml) · JDK 17 | `egovframe-rte-ptl-mvc:5.1.0` | `6.2.19-egov.2` / `jakarta.servlet` 6.0.0 |

`5.1.0-Beta-2`는 비교 기준 태그다. 이 태그의 MVC 모듈은 부모에서 `5.1.0`을 상속한다. 조회한 [공개 부모 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-root/5.1.0/egovframe-rte-root-5.1.0.pom)의 SHA-256은 [해당 태그의 루트 POM](../../artifacts/releases.csv)과 같다. 이것만으로 `5.1.0` JAR의 빌드 커밋을 확정할 수 없으므로 아래 바이너리 해시로 시험 입력을 구분한다.

## 실행

저장소 루트에서 Maven 3.9.16을 사용한다. 아래 두 명령은 각각 JDK 8과 17로 `JAVA_HOME`과 `PATH`를 맞춘 뒤 실행한다. 프로필을 동시에 선택하지 않는다.

```sh
# JDK 8
mvn -B -ntp -f verification/sample/pom.xml -Pline43 clean test
# JDK 17
mvn -B -ntp -f verification/sample/pom.xml -Pline51 clean test
```

처음에는 Maven Central, [표준프레임워크 저장소](https://maven.egovframe.go.kr/maven/), `raw.githubusercontent.com`에 HTTPS로 접속한다. 별도 인증이나 서버는 필요 없다. 개인 미러가 있다면 [빈 Maven 설정 사용법](../README.md#공개-저장소와-캐시)을 따른다. `clean`은 선택한 `target/line43/` 또는 `target/line51/`을 지운다. 소스와 의존성이 남아 있으면 `clean test` 대신 `-o test`로 다시 검사할 수 있다.

[독립 POM](pom.xml)은 실제 컴파일 경로의 MVC JAR과 내려받은 원본 파일의 SHA-256을 컴파일 전에 검사한다. **불일치 시 중단**하며, 다른 버전이나 새 해시로 자동 대체하지 않는다. 해시를 대조한 파일만 프로필별 `target/…/sample/`에 원문 그대로 복사한다. `target/…/surefire-reports/TEST-*.xml`에서 해당 클래스의 시험 2건과 실패·오류·건너뜀 여부를 확인한다.

- `ImagePaginationTest`: 한 페이지일 때 이동 링크가 없는지 확인한다. 121건을 10건씩, 페이지 번호를 5개씩 표시할 때 7쪽에서 처음·이전 묶음·다음 묶음·마지막 이동 대상이 각각 1·5·11·13쪽인지, 버튼 이미지가 `/board` 컨텍스트 경로를 쓰는지 검사한다.
- `KrdsPaginationTest`: 같은 렌더러에서 한국어 기본 문구와 영어 메시지를 바꿔 첫 쪽의 이전 링크와 마지막 쪽의 다음 링크가 비활성화되는지 확인한다. 13쪽 중 7쪽에서는 처음·끝과 가운데 번호, 강조 표시와 두 생략 부호를 검사한다.

두 시험은 Spring 웹 컨텍스트에 공식 렌더러를 빈으로 등록하고 `MockServletContext`를 사용한다. MVC JAR의 전이 의존성은 제외하고 필요한 API만 선택한다. 전체 예제 빌드, 컨테이너 배포, JSP·브라우저의 화면 동작, 데이터베이스 연동이나 보안 조치 효과를 판정하지 않는다.

## 원본과 권리 표시

| 입력 | SHA-256 |
| --- | --- |
| [v4.3.0 · EgovImgPaginationRenderer.java](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/java/egovframework/example/cmmn/web/EgovImgPaginationRenderer.java) | `d07f6a1081e00167e71a96165d14f51b5b51ae6ec46f801cf4d9539e6868da7a` |
| [v5.0.0 · EgovKrdsPaginationRenderer.java](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/src/main/java/egovframework/example/cmmn/web/EgovKrdsPaginationRenderer.java) | `7825ef1b5bc8ae12cdc069b38317f190893e4119839f58b35f735007ec81513d` |
| [MVC 4.3.2 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2.jar) | `400383d531467c826bf5a411a273fae92d0180e276f5734056952f8d6610882b` |
| [MVC 5.1.0 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.jar) | `6b7bd0bbfd2a32aea4eba0a1e229873bbb4ac378b41b2e8fac408eb94449f512` |

공식 예제 두 파일은 Apache License 2.0([v4.3.0](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/LICENSE) · [v5.0.0](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/LICENSE))을 표시한다. `Copyright 2008-2009 the original author or authors.` 및 `Copyright (C) by MOPAS All right reserved.`를 포함한 원본 고지를 유지한다. 위 MVC 모듈 POM도 Apache License 2.0을 선언한다. 이 저장소에는 원본 소스나 JAR을 넣지 않으며, 내려받은 파일과 빌드 결과를 게시하지 않는다.
