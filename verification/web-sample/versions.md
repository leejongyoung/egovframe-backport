# 공식 웹 예제 5.0.0과 5.1.0 개발본 비교

두 예제의 `pom.xml`에서 Servlet API의 버전과 범위는 모두 생략돼 있다. **부모 POM까지 보면 5.0.0은 `compile`, 5.1.0 개발본은 `provided`다.** 버전은 둘 다 5.0.0이고, 개발본의 6.0.0은 Surefire가 시험을 실행할 때만 쓴다. 아래는 원본 소스와 POM을 대조한 결과이지 빌드·시험·배포 결과가 아니다.

## 비교 기준

| 구분 | v5.0.0 태그 | 5.1.0 개발 커밋 (정식 릴리스 아님) |
| --- | --- | --- |
| 웹 예제 원본 | [158daeb · pom.xml](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/pom.xml) | [6e2493d · pom.xml](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/pom.xml) |
| `egovframework` 그룹의 WAR 좌표 | `egovframe-web:5.0.0` | `egovframe-web-sample:5.1.0` |
| `org.egovframe.web:egovframe-web-config-parent` | [5.0.0 · Maven 배포 POM](https://maven.egovframe.go.kr/maven/org/egovframe/web/egovframe-web-config-parent/5.0.0/egovframe-web-config-parent-5.0.0.pom) | [5.1.0 · 실행환경 89b47b26의 소스 POM](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/Parent/org.egovframe.web.config.parent/pom.xml) |
| 부모 POM 원문 SHA-256 | `dfe323dd8e7b857b078ed40d9ac62c907f7cce7184b2b199162ba5a6d1d44938` | `4a3ec428d6572a457a0640b3b225ef3e11980ab74a8459f0da3b395184da5531` |
| JDK · 컴파일 `release` | 17 · 17 | 17 · 17 (부모 설정 상속) |
| Compiler / Surefire / WAR | 3.14.0 / 3.5.2 / 3.4.0 | 3.16.0 / 3.6.0 / 3.5.1 |
| Javadoc / PMD | 3.11.2 / 3.26.0 | 3.12.0 / 3.28.0 |

5.1.0의 [웹 부모](https://maven.egovframe.go.kr/maven/org/egovframe/web/egovframe-web-config-parent/5.1.0/egovframe-web-config-parent-5.1.0.pom)와 [MVC 모듈](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.pom)은 최초 웹 조회에서 HTTP 400을 반환했다. 2026-12-29 별도 HTTPS GET으로 받은 두 POM과 실행환경 루트 POM은 [고정한 실행환경 소스](../../upstream/runtime.md)와 각각 일치했다. [센터 관측값](center.csv)은 소스에서 직접 만든 JAR과 구분한다.

## 직접 의존성의 버전과 범위

5.0.0 부모는 실행환경 모듈과 `spring-test` 버전을 직접 관리한다. 5.1.0 부모는 [`egovframe-rte-root:5.1.0`](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml)을 BOM으로 가져온다. 이 루트가 [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)과 [JUnit BOM](https://repo.maven.apache.org/maven2/org/junit/junit-bom/5.12.2/junit-bom-5.12.2.pom)을 가져오며, Jakarta API 등은 **웹 부모의 직접 관리 항목이 우선**한다. 루트 POM의 버전만으로 웹 예제의 버전을 판단하면 안 된다.

범위가 양쪽 모두 없으면 Maven 기본값 `compile`로 읽었다. `—`는 예제에서 직접 선언하지 않는다는 뜻이며 전이 의존성이나 WAR에서의 부재를 뜻하지 않는다.

| 직접 선언 (`artifactId`) | v5.0.0 · 범위 | 5.1.0 개발본 · 범위 |
| --- | --- | --- |
| `egovframe-rte-` 접두사: `ptl-mvc`, `psl-dataaccess`, `fdl-idgnr`, `fdl-property`, `ptl-reactive` | 5.0.0 · `compile` | 5.1.0 · `compile` |
| `jakarta.servlet-api` | 5.0.0 · `compile` | 5.0.0 · `provided` |
| `jakarta.servlet.jsp-api` | 4.0.0 · `provided` | 3.0.0 · `provided` |
| `jakarta.servlet.jsp.jstl-api` / `jakarta.servlet.jsp.jstl` | 3.0.2 / 3.0.1 · `compile` | 2.0.0 / 2.0.0 · `compile` |
| `jakarta.validation-api` / `hibernate-validator` | 3.1.1 / 8.0.3.Final · `compile` | 3.0.2 / 7.0.5.Final · `compile` |
| `hsqldb` | 2.7.4 · `compile` | 2.7.4 · `runtime` |
| `antlr4` / `yasson` / `org.glassfish:jakarta.json` | 4.13.2 / 3.0.4 / 2.0.1 · `compile` | — |
| `lombok` | 1.18.42 · `provided` | 1.18.48 · `provided` |
| `spring-test` | 6.2.11 · `test` | 6.2.19-egov.2 · `test` |
| `junit-jupiter-api` / `selenium-java` | 5.12.1 / 4.38.0 · `test` | 5.12.2 / 4.44.0 · `test` |
| `org.glassfish:jakarta.el` / `hamcrest` / `assertj-core` | — | 4.0.2 / 3.0 / 3.27.7 · `test` |

- `spring-webmvc`는 `spring-test`와 달리 [기존 MVC 모듈](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.0.0/egovframe-rte-ptl-mvc-5.0.0.pom)과 [개발 MVC 모듈](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/Presentation/org.egovframe.rte.ptl.mvc/pom.xml)을 통해 참조한다. 실제 선택 버전과 경로는 아래 트리에서 확인한다.
- 두 예제 모두 `ptl-mvc` 경로에서 `commons-logging`을 제외하고 개발본은 `fdl-property` 경로에서도 제외한다. `ptl-reactive`는 `SampleVO`의 `@EgovNullCheck`에 쓰인다. 해당 모듈 선언이 리액티브 웹 서버를 뜻하지 않는다.
- 개발본은 Lombok을 컴파일러의 애너테이션 처리 경로에도 명시한다. AssertJ 버전은 BOM이 아니라 예제의 `assertj.version`이다. 두 예제 모두 Javadoc `jar`를 연결하므로 `javadoc`이 있는 JDK를 쓴다.

## 시험 선택과 실행 클래스 경로

두 POM의 Surefire 규칙은 `**/*Test.java`를 포함하고 `**/Abstract*.java`, `**/*Suite.java`를 제외한다. 아래 숫자는 [태그 시험 소스](https://github.com/eGovFramework/egovframe-web-sample/tree/158daebd2bfdab951e90ad526c3d2a6b6b42513b/src/test/java)와 [개발본 시험 소스](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5/src/test/java)의 **파일명과 `@Test` 선언 수**다.

| 구분 | v5.0.0 | 5.1.0 개발본 |
| --- | --- | --- |
| 전체 시험 Java 파일 → 선택 대상 클래스 / 메서드 | 6 → 3 / 3 | 17 → 14 / 39 |
| 원본 Surefire 설정 | `skipTests=true`로 실행 생략 | 생략 설정 없음 |
| 대상 | 매퍼·서비스·컨트롤러 등록 각 1건 | 서비스·매퍼 5건, 컨트롤러 10건, JSP·오류 화면 리소스 4건, 페이지 렌더러 6건, `EgovSampleSecurityTest` 14건 |

두 버전 모두 `TestEgovSampleControllerTestSelenium.java`는 `Test.java`로 끝나지 않으며 공통 기반 클래스 두 개도 선택되지 않는다. MockMvc 또는 JSP 파일을 읽는 시험은 실제 컨테이너의 JSP 렌더링이나 브라우저 조작이 아니다. 두 커밋의 `.github/workflows/maven.yml`은 `-Dmaven.test.skip=true`를, 개발본 Dockerfile은 `-DskipTests`를 사용하므로 원본 POM의 기본 선택과 구분한다.

- 태그의 [보조 시험 절차](README.md)는 별도 `pom-tests.xml`에 Expressly 5.0.0을 추가하고 Servlet API를 바꾼다. 이 조합은 위 표에서 제외했다.
- 개발본은 `classpathDependencyExcludes`로 `jakarta.servlet:jakarta.servlet-api`를 빼고 `additionalClasspathDependencies`로 6.0.0을 넣어 Spring MockMvc를 실행하도록 설정한다. 시험 **컴파일**이나 WAR의 Servlet 버전을 올리는 설정이 아니다. EL 구현체도 시험용이고 실제 서버에서는 컨테이너 제공 EL을 전제로 한다. `dependency:tree`만 보지 말고 유효 POM의 Surefire 설정을 함께 본다.

## DB와 컨테이너 전제

| 원본 설정 | v5.0.0 | 5.1.0 개발본 |
| --- | --- | --- |
| 내장 HSQL 초기화 | [데이터 소스](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/src/main/resources/egovframework/spring/context-datasource.xml) → [`db/sampledb.sql`](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/src/main/resources/db/sampledb.sql) | [`DATABASE/hsql/all_*_hsql.sql`](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5/DATABASE/hsql)을 `db/hsql/`로 복사 → [데이터 소스](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/resources/egovframework/spring/context-datasource.xml)에서 DDL, 데이터 순으로 실행 |
| 목록 진입과 저장 후 이동 (컨텍스트 기준) | `index.jsp` → [`GET /egovSampleList.do`](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/src/main/java/egovframework/example/sample/web/EgovSampleController.java) | [`GET /`](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/java/egovframework/example/sample/web/EgovSampleController.java)로 진입·복귀, 검색·페이징은 `POST /egovSampleList.do` |

두 버전 모두 `mysql`, `dummy` 시험 프로필 이름과 달리 활성 설정은 메모리 HSQLDB다. 초기화 SQL은 `SAMPLE`과 `IDS`를 다시 만들고 글 114건과 `NEXT_ID=115`를 넣는다. 재기동 후 이전 글의 보존을 기대하지 않는다. 개발본은 `src/`만 복사하면 초기화 SQL이 빠지며, JSP 길이 시험도 `DATABASE/hsql`의 DDL 파일을 직접 읽는다.

두 `web.xml`은 Jakarta Servlet 5.0이다. [태그의 Dockerfile](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/Dockerfile)은 Tomcat 8.5·JRE 8과 `web-example-1.0.0.war`를 가리켜 이 태그의 JDK·API·WAR 이름과 맞지 않는다. [개발본 안내](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/README.md)는 JDK 17·Tomcat 10.0 기준이다. 별도 로컬 검증의 Tomcat 10.1·`/sample/`은 다른 조건이며, Servlet 6.0 시험 설정이 그 컨테이너를 선택하는 것은 아니다.

## 유효 POM과 전이 의존성 대조

[개발본 빌드](README.md#개발본-510) 직후라면 `WEB51_REPO="$run/maven"`을 지정한다. 두 원본의 유효 POM과 트리를 비교했을 때 `spring-webmvc`와 `spring-test`는 `6.2.11`에서 `6.2.19-egov.2`로 바뀌었다. Servlet API `5.0.0`의 범위는 `compile`에서 `provided`로, HSQLDB `2.7.4`는 `compile`에서 `runtime`으로 바뀌었다. 개발본의 `org.glassfish:jakarta.el:4.0.2`는 `test`다. 실제 시험 JVM의 Servlet 6.0.0은 트리의 `provided` 의존성이 아니라 Surefire 설정에서 온다.

저장소 루트에서 Maven 3.9.16과 JDK 17을 쓴다. `WEB51_REPO`에 **위 커밋의 실행환경 루트·웹 부모·필요 모듈을 이미 설치한 전용 Maven 저장소의 절대 경로**를 지정한다. 빈 캐시로 개발본의 부모를 해석할 수 있다고 가정하지 않는다. `--fetch`는 누락된 예제 ZIP을 받고, Maven은 플러그인과 없는 의존성을 내려받을 수 있다. 두 예제 모두 원본 `pom.xml`만 읽는다.

```sh
(
  set -eu
  : "${WEB51_REPO:?5.1.0 전용 Maven 저장소의 절대 경로 필요}"
  JAVA_HOME=$(python3 -m tools.jdks --home 17)
  export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
  old=$(python3 -m tools.web_sample --fetch)
  dev=$(python3 -m tools.web_sample --dev --fetch)
  settings="$PWD/verification/web-sample/settings.xml"
  inspect() {
    run=$1 tag=$2 repo=$3
    printf '%s: %s\n' "$tag" "$run"
    mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$repo" \
      -f "$run/$tag/pom.xml" org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom \
      -Dverbose -Doutput="$run/effective.xml"
    mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$repo" \
      -f "$run/$tag/pom.xml" org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree \
      -Dverbose -DoutputFile="$run/tree.txt"
  }
  inspect "$old" v5.0.0 "$old/maven"
  inspect "$dev" dev-5.1.0 "$WEB51_REPO"
  grep -E 'spring-(test|webmvc):|jakarta.servlet-api:|hsqldb:|jakarta.el:' \
    "$old/tree.txt" "$dev/tree.txt"
)
```

`effective.xml`에서는 프로젝트 바로 아래 `dependencies`와 `build/plugins`를 확인한다. `dependencyManagement`는 사용 목록이 아니다. `tree.txt`에서는 `omitted`로 표시된 경로를 실제 선택과 구분한다. 해석이 실패하면 누락된 좌표와 저장소를 먼저 확인한다. 둘 다 실제 WAR의 `WEB-INF/lib`, 시험 XML, 서버가 불러온 클래스의 증거를 대신하지 않는다.
