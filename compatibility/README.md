# 실행환경별 의존성 기준

[2026-11-17 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 해당 태그의 POM을 대조한 비공식 검토 자료다. **관리 버전은 애플리케이션에 실제 포함된 버전이 아니다.** 이 목록은 SBOM이나 호환성·보안 조치 확인서가 아니다.

| 실행환경(`line`) | 태그별 루트 POM | 최소 Java | Servlet API 네임스페이스 |
| --- | --- | --- | --- |
| 4.3.2 | [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/v4.3.2-Final/pom.xml) | 8 | `javax` |
| 5.1.0-Beta-2 | [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml) | 17 | `jakarta` |

같은 계열을 유지하려면 [OSS·Enterprise 지원 일정](support.md)과 [구독판 접근·사용·재배포 조건](enterprise.md)을 따로 확인한다. 지원 기간 안에 있어도 구독 소스로 센터판을 다시 빌드할 수 있다는 뜻은 아니다.

## 두 목록 읽기

- [runtime.csv](runtime.csv)는 `line,project`당 한 행이다. 공지의 지원 목록(4.3.2는 11개, 5.1.0-Beta-2는 12개)에 각 Web 설정 부모 POM이 별도 관리하는 Spring LDAP만 추가했다. `source`는 버전 속성이 있는 태그별 POM의 해당 줄이다. Spring Cloud는 Boot 스타터 부모, Spring LDAP는 Web 설정 부모, 나머지는 루트 POM을 가리킨다. Jackson은 `jackson-bom` 버전 변경으로, `-egov.2` 백포팅과 구분한다.
- [bom.csv](bom.csv)는 `line,artifact`당 한 행이다. 두 루트 POM이 가져오는 Spring Framework·Security·Integration의 `-egov.2` BOM 6개만 다룬다. `bom`은 공개 Maven POM, `artifact`는 그 BOM이 관리하는 모듈의 `groupId:artifactId`, `version`은 명시된 모듈 버전이다. 같은 `line,project`로 두 목록을 연결한다. Spring Security의 `spring-security-ldap`과 Spring LDAP의 `spring-ldap-core`는 다른 모듈이다.

## 프로젝트 버전을 해석할 때

5.1.0-Beta-2의 Spring AI `1.1.8-egov.1`은 전체 모듈에 적용되지 않는다. 루트와 [Boot 스타터 부모](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/Parent/org.egovframe.boot.starter.parent/pom.xml), [Web 설정 부모](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/Parent/org.egovframe.web.config.parent/pom.xml)가 이 버전으로 지정한 모듈은 `spring-ai-commons`, `spring-ai-model`, `spring-ai-template-st`, `spring-ai-pdf-document-reader`, `spring-ai-transformers`다. Boot 부모는 `spring-ai-bom`에 `1.1.8`을 사용하며, Web 부모의 `spring-ai-client-chat`도 `1.1.8`이다. Micrometer와 Micrometer Tracing도 BOM 버전과 개별 모듈 버전을 구별해야 한다.

## 대조 및 갱신 기준

1. 공지에서 실행환경별 지원 목록을 나누고 해당 `tag`의 루트와 부모 POM을 확인한다. 베타 태그의 루트 POM 버전은 `5.1.0`이므로 버전 문자열만으로 배포판을 식별하지 않는다.
2. 각 POM의 `dependencyManagement`에서 실제로 참조하는 속성을 따라 버전을 대조한다. 세 계열은 가져온 BOM의 좌표와 `bom` URL을 확인한 뒤, BOM 원문에 있는 모듈과 버전을 누락·중복 없이 비교한다. 한 계열의 버전을 다른 모듈이나 다른 실행환경에 일괄 적용하지 않는다.
3. 실제 적용 여부는 대상 앱의 부모 POM, 활성 프로필, 유효 POM, 런타임 의존성 트리와 배포물에서 별도로 확인한다. 호환성 판단에는 해당 Java와 Servlet 환경에서의 빌드 및 회귀 검증 결과가 필요하다. 목록에 없다는 이유만으로 미사용 또는 영향 없음을 단정하지 않는다.
