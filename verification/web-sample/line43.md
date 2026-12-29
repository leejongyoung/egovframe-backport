# 웹 예제 v4.3.0을 실행환경 4.3.2로 빌드하기

**웹 예제 4.3.2 릴리스가 아니다.** [공식 태그 v4.3.0](https://api.github.com/repos/eGovFramework/egovframe-web-sample/git/tags/42275afd8adda5ca53a24b2b9563177eeb28bbe2)의 [원본 POM](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/pom.xml)으로 시험한 [기준 결과](README.md#두-태그의-시험-결과-읽기)는 실행환경 4.3.0이다. 여기서는 같은 게시판 전체를 [실행환경 4.3.2의 버전 기준](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L75-L84)에 맞춰 비공식으로 시험한다. [렌더러 한 파일만 시험하는 경우](../sample/README.md)와도 구분한다.

원본 `pom.xml` 옆에 **`pom-4.3.2.xml`**을 만든다. 다음 두 값 외에는 주석·줄바꿈까지 유지한다. `egovframework:web-example:1.0.0` 좌표, Java 8 설정, `javax.servlet-api:4.0.1`의 `provided` 범위, 소스·SQL·시험 선택은 바꾸지 않는다.

| 속성 | 원본 → 파생 | 직접 바뀌는 의존성 |
| --- | --- | --- |
| `org.egovframe.rte.version` | `4.3.0` → `4.3.2` | MVC, 데이터 접근, ID 생성, 프로퍼티 |
| `spring.maven.artifact.version` | `5.3.37` → `5.3.39-egov.2` | `spring-test`만 해당. 애플리케이션의 Spring 버전은 실행환경에서 전이된 JAR로 확인한다. |

## 독립 빌드와 오프라인 대조

저장소 루트에서 Python 3.12 이상, JDK 8, Maven 3.9.16을 쓴다. [준비 도구](../../tools/web43.py)는 [커밋 ZIP](https://codeload.github.com/eGovFramework/egovframe-web-sample/zip/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9)을 [기존 크기·SHA-256·커밋](../../tools/web_sample.py)으로 확인한다. 기존 `build/phase4/web-sample/`에서는 고정 ZIP만 재사용한다. 누락 시 `--fetch`로 `build/phase6/15/`에 받고 매번 그 아래 새 `run-…/`에 푼다. 원본 태그의 빌드 결과나 로컬 설치 JAR을 복사하지 않는다.

```sh
set -eu
run=$(python3 -m tools.web43 --fetch)
printf '%s\n' "$run"
jdk8=$(python3 -m tools.jdks --home 8)
settings="$PWD/verification/web-sample/settings.xml"
(
  export JAVA_HOME="$jdk8" PATH="$jdk8/bin:$PATH"
  cd "$run/v4.3.0"
  mvn -B -ntp -s "$settings" -gs "$run/settings.xml" \
    -Dmaven.repo.local="$run/maven" -DfailIfNoTests=true -DreuseForks=false \
    -f pom-4.3.2.xml clean package
)
python3 -m tools.web43 --check "$run"
```

[별도 설정](settings.xml)과 빈 전역 설정을 쓴다. 원본 POM의 기본 목표는 `install`이므로 `clean package`를 생략하지 않는다. 다른 독립 캐시를 쓰면 Maven의 `-Dmaven.repo.local`과 검사의 `--repository`에 같은 절대 경로를 준다. `--check`는 다운로드 없이 검사한다. 로그는 `v4.3.0/` **밖에** 둔다. ZIP·소스·캐시·로그·시험 XML·WAR는 게시하거나 커밋하지 않는다.

## 무엇이 통과 조건인가

1. `target/`과 파생 POM을 제외한 모든 파일이 고정 ZIP과 같아야 한다. 파생 POM은 ZIP 원본에서 다시 계산해 비교한다. 원본과 파생 POM의 SHA-256은 각각 `ae45e40f820ce9b8ad606d644b987c5bfccdf3dbddecc17a149fc296fe464513`, `dd35573d31145be32850f114fbaeea02def2444baa98531d5cff5f14ae5ed0c5`이다.
2. [내장 HSQLDB](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/spring/context-datasource.xml#L8-L10)의 중복 초기화를 피하려고 클래스별 JVM을 분리한다. [매퍼](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/test/java/egovframework/example/sample/service/impl/SampleMapperTestInsertSampleTest.java)와 [서비스](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/test/java/egovframework/example/sample/service/impl/EgovSampleServiceImplTestInsertSampleTest.java)의 등록 후 조회 ID 일치, [MockMvc 컨트롤러](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/test/java/egovframework/example/sample/web/EgovSampleControllerTestAddSampleTest.java)의 `POST /addSample.do` 응답 302가 원본 시험 3건이다. Surefire XML의 클래스·메서드·JDK 8과 실패·오류·생략 0건을 확인한다.
3. 세 JVM의 프로젝트 경로·저장소·클래스 경로가 일치해야 한다. 센터의 실행환경 6개, validation 1개, [Spring Framework 관측값](../../artifacts/checksums.csv) 중 `5.3.39-egov.2` 13개를 Maven 좌표 경로와 SHA-256으로 비교한다. 다른 버전의 혼입이나 같은 이름의 다른 바이너리는 통과하지 않는다.
4. `target/web-example-1.0.0.war`의 내장 POM이 파생본이어야 한다. 컨트롤러 클래스, `web.xml`, 목록·등록 JSP, `WEB-INF/lib`의 JAR을 대조한다. 센터 JAR 중 `spring-test`를 제외한 19개가 들어가야 하며 `spring-test`와 `javax.servlet-api:4.0.1`은 제외한다. `provided`만 보고 Servlet 클래스 부재를 단정하지 않는다. 다른 이름의 JAR도 열어 `javax/servlet/Servlet.class` 보유 목록을 출력한다.

## 관측 결과와 브라우저 재현

2026-12-29 빈 캐시에서 원본 시험 **3/3**을 통과했다. WAR에 JAR 61개가 들어갔다. `javax.servlet-api:4.0.1` 자체는 없지만 [데이터 접근 모듈](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.dataaccess/4.3.2/org.egovframe.rte.psl.dataaccess-4.3.2.pom)이 가져온 `javaee-api-8.0.1.jar`와 [JSTL API](https://repo.maven.apache.org/maven2/javax/servlet/jsp/jstl/jstl-api/1.2/jstl-api-1.2.pom)가 가져온 `servlet-api-2.5.jar` 양쪽에 `javax/servlet/Servlet.class`가 있었다. 컨테이너 제공 API가 중복 포장된다. 이 비교에서는 원본 의존성을 제외하지 않았다. 실제 배포 전에는 대상 컨테이너별 로딩 경로와 제외 가능성을 별도로 검토한다.

위 빌드의 `run`과 `jdk8`을 유지한 채 [공식 Tomcat 9.0.125](https://archive.apache.org/dist/tomcat/tomcat-9/v9.0.125/bin/)를 준비한다. 5.1 시험과 같은 포트를 쓰므로 하나씩 실행한다.

```sh
base=https://archive.apache.org/dist/tomcat/tomcat-9/v9.0.125/bin
file=apache-tomcat-9.0.125.tar.gz
curl -fsSL "$base/$file" -o "$run/$file"
printf '%s  %s\n' 8ade0e83353f9b96ba3780c03c74f3f077b09602e3c3a2071f8e64214a55434a4374e6457443a9a84d8d8427fa184cd956383c7003aae0562839d7994e785f31 "$run/$file" | shasum -a 512 -c -
tar -xzf "$run/$file" -C "$run"
JAVA_HOME="$jdk8" python3 -m tools.web_container --line line43 \
  --home "$run/apache-tomcat-9.0.125" --war "$run/v4.3.0/target/web-example-1.0.0.war"
```

[로컬 게시판](http://127.0.0.1:18085/sample/)에서 `Name`으로 검색 결과가 없는 표식을 정한다. 한글 카테고리명에 표식을 넣어 등록하고 ID 링크를 연다. 이름과 설명을 바꾸고 사용 여부를 `No`로 저장한다. 검색 후 다시 열어 ID와 등록자가 그대로인지, 변경한 세 값이 맞는지 확인한다. 이번에 만든 행만 삭제하고 표식과 ID를 따로 검색한다. WebKit에서 두 검색 모두 0건을 확인했다. `Ctrl+C`로 종료하면 임시 배포 디렉터리와 메모리 DB가 사라진다. [5.1 개발본 주간 시험](weekly.md)과 다른 수동 확인이다.

![Tomcat 9에 배포한 4.3.2 파생 예제에서 한글 수정 후 같은 ID로 다시 연 실제 화면](screens/line43-updated.png)

## 실행환경 JAR 출처와 소스 빌드의 차이

2026-12-29 센터에서 HTTPS로 읽은 `org.egovframe.rte` 그룹의 JAR이다. 아래 링크의 바이너리를 기준으로 [검사 도구](../../tools/web43.py)에 SHA-256을 고정했다. 해시가 바뀌면 다시 검토한다.

| 구분 | 센터 원본 |
| --- | --- |
| 직접 4.3.2 | [ptl.mvc](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2.jar) · [psl.dataaccess](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.dataaccess/4.3.2/org.egovframe.rte.psl.dataaccess-4.3.2.jar) · [fdl.idgnr](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.fdl.idgnr/4.3.2/org.egovframe.rte.fdl.idgnr-4.3.2.jar) · [fdl.property](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.fdl.property/4.3.2/org.egovframe.rte.fdl.property-4.3.2.jar) |
| 전이 4.3.2 | [fdl.cmmn](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.fdl.cmmn/4.3.2/org.egovframe.rte.fdl.cmmn-4.3.2.jar) · [fdl.logging](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.fdl.logging/4.3.2/org.egovframe.rte.fdl.logging-4.3.2.jar) |
| MVC의 별도 의존성 | [spring-modules-validation:0.9](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) |

별도로 [실행환경 커밋 `34c80d0`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation)을 JDK 8에서 직접 모듈 네 개와 `-am`으로 빌드했을 때, 로컬에서 만든 validation 0.9 JAR에는 `org/springmodules/validation/commons/FieldChecks.class`가 없었다. [MVC의 `RteFieldChecks` 컴파일](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java#L21-L43)이 그 클래스 참조에서 실패했다. 반면 위 센터 JAR(475,072바이트)에는 해당 클래스가 있었다. 이 때문에 두 캐시를 섞지 않는다. 센터 바이너리로 한 웹 예제 시험은 실행환경 소스의 재현 빌드, 컨테이너 배포, 브라우저 동작이나 보안 조치 효과를 입증하지 않는다.
