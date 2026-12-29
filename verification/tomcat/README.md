# 내장 Tomcat에서 Spring Web 요청 확인

[공통 회귀 시험](../README.md)과 별개인 Maven 프로젝트다. Servlet API JAR만 두고 호출하는 대신 내장 Tomcat을 기동하고, 실제 HTTP 요청이 표준프레임워크 배포판의 Spring Web까지 전달되는지 확인한다. 두 계열 모두 [같은 JUnit 4 시험](src/test/java/org/egovframe/backport/TomcatTest.java)을 각 계열의 API로 다시 컴파일한다.

| 프로필 | 실행환경 | Maven·시험 JVM | Tomcat | Servlet | Spring Web·Context |
| --- | --- | --- | --- | --- | --- |
| `line43` | 4.3.2 | JDK 8 | [9.0.125](https://repo.maven.apache.org/maven2/org/apache/tomcat/embed/tomcat-embed-core/9.0.125/tomcat-embed-core-9.0.125.pom) | `javax.servlet` 4.0 | [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-web/5.3.39-egov.2/spring-web-5.3.39-egov.2.pom) |
| `line51` | 5.1.0-Beta-2 | JDK 17 | [10.1.63](https://repo.maven.apache.org/maven2/org/apache/tomcat/embed/tomcat-embed-core/10.1.63/tomcat-embed-core-10.1.63.pom) | `jakarta.servlet` 6.0 | [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-web/6.2.19-egov.2/spring-web-6.2.19-egov.2.pom) |

2026-12-29 기준 [Apache 지원 표](https://tomcat.apache.org/whichversion.html)와 [Maven Central 메타데이터](https://repo.maven.apache.org/maven2/org/apache/tomcat/embed/tomcat-embed-core/maven-metadata.xml)에서 확인한 두 계열의 정식 버전을 [POM](pom.xml)에 고정했다. Tomcat 9.0.x의 [지원 종료 예정일](https://tomcat.apache.org/tomcat-9.0.x-eos.html)은 2027-03-31이다. 컨테이너 선택은 이 시험의 기준이며 센터의 제품 지원 선언이 아니다. Servlet API는 `tomcat-embed-core`가 제공한다. `line51`의 Micrometer `observation`·`commons`는 [공통 POM](../pom.xml)과 같은 `1.15.12-egov.2`로 맞춘다.

## 실행

Maven 3.9.16 기준이다. `verification/tomcat/`에서 `JAVA_HOME`과 `PATH`를 해당 JDK로 맞춘 뒤 **한 번에 하나**만 실행한다. 프로필 누락·동시 선택, JDK 불일치, 시험 미발견은 실패다.

```sh
# JDK 8
mvn -B -ntp -Pline43 clean test
```

```sh
# JDK 17
mvn -B -ntp -Pline51 clean test
```

의존성이 없으면 Maven이 [Central](https://repo.maven.apache.org/maven2/)과 [표준프레임워크 공개 저장소](https://maven.egovframe.go.kr/maven/)에서 받는다. 전역 설정 변경이나 별도 서버 설치는 필요 없다. 캐시가 준비된 뒤에는 `-o`로 실행해도 된다. 다음 `clean` 전에 `target/surefire-reports/TEST-org.egovframe.backport.TomcatTest.xml`에서 실제 JVM과 시험 3건의 결과를 확인한다. 실패·오류·건너뜀이 없어야 한다. 두 실행의 기록은 구분하고 로컬 경로가 포함된 XML·로그는 게시하지 않는다.

## 같은 계열의 직전 배포판과 비교

[Maven Central 버전 목록](https://repo.maven.apache.org/maven2/org/apache/tomcat/embed/tomcat-embed-core/maven-metadata.xml)에서 기준 바로 앞에 있는 정식판을 골랐다. `line43`은 9.0.125와 [9.0.124](https://repo.maven.apache.org/maven2/org/apache/tomcat/embed/tomcat-embed-core/9.0.124/tomcat-embed-core-9.0.124.pom), `line51`은 10.1.63과 [10.1.62](https://repo.maven.apache.org/maven2/org/apache/tomcat/embed/tomcat-embed-core/10.1.62/tomcat-embed-core-10.1.62.pom)를 비교한다. 직전판은 시험용이며 교체 권고가 아니다.

저장소 루트에서 Python 3.12와 Maven 3.9.16으로 실행한다. [JDK 탐색기](../../tools/jdks.py)가 찾은 같은 JVM으로 각 쌍을 실행한다. 한 계열만 보려면 `--profile line43` 또는 `--profile line51`을 붙인다.

```sh
python3 -m tools.tomcat_compare
```

[비교 도구](../../tools/tomcat_compare.py)는 `build/phase6/18/run-*/` 아래 조합별로 새 빌드 디렉터리를 만든다. 기준은 POM 기본값으로, 직전판만 `-Dtomcat.version`을 지정해 같은 세 시험을 다시 컴파일하고 실행한다. 기존 `target/`이나 통합 보고서는 바꾸지 않는다.

`summary.md`에서 계열별 판정을 확인한다. 두 실행 모두 Maven이 성공하고, 실제 서버 정보와 Spring Web 버전이 지정값과 맞고, 시험 JVM 버전이 같고, 아래 세 시험이 모두 통과해야 **일치**다. 실패·건너뜀·결과 누락 시 명령이 실패한다. 조합별 `maven.log`와 `surefire-reports/`의 원본 XML은 로컬에서만 확인한다.

## 확인 범위와 기대값

- 컨테이너는 `127.0.0.1`의 포트 `0`으로만 바인딩한다. 아래 `PORT`는 운영체제가 할당한 실제 포트다. 클라이언트는 프록시를 사용하지 않고 리다이렉트를 따라가지 않는다. 연결·읽기 제한 시간은 각각 5초다.
- 로드된 Spring Web과 Tomcat의 버전, Servlet 규격 및 네임스페이스를 표와 대조한다. 반대 계열의 Servlet API가 함께 보이면 실패한다. Spring의 `ContextLoaderListener`가 루트 컨텍스트를 열고, `HttpRequestHandlerServlet`이 같은 이름의 `HttpRequestHandler` 빈에 실제 요청과 응답을 전달한다.
- `GET http://127.0.0.1:PORT/%EB%B0%A9%EB%AC%B8?area=%EC%84%9C%EC%9A%B8` → `200`, `text/plain;charset=UTF-8`, 본문 `/방문: 서울`의 UTF-8 바이트가 일치해야 한다. 경로와 질의 값은 요청에서 읽는다.
- `GET http://127.0.0.1:PORT/missing` → 매핑이 없으므로 `404`여야 한다. 컨테이너별 오류 페이지 문구는 비교하지 않는다.
- 클래스 종료 시 Tomcat을 중지·폐기하고 Spring 컨텍스트가 닫혔는지 확인한다. 컨테이너와 빈 문서 루트는 `target/` 아래의 시험별 임시 폴더에 만들고 종료 시 삭제한다.

외부 애플리케이션이나 WAR를 배포하지 않는다. 이 결과로 운영 서버 구성, Spring MVC·Security 전체 동작, 다른 JDK·컨테이너 조합, 보안 조치의 효과를 판정하지 않는다.
