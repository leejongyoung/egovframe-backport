# Servlet 6.1 WAR 배포 확인

[부모 POM](../pom.xml)의 공개 Boot BOM으로 Servlet API와 Tomcat을 선택한다. [기존 시험](../../tomcat/README.md)의 4.3.2는 `javax.servlet` 4.0·Java 8, 5.1.0-Beta-2는 `jakarta.servlet` 6.0·Java 17이다. 여기서는 Java 17, `jakarta.servlet` 6.1, [web.xml](src/main/webapp/WEB-INF/web.xml) 6.1을 사용한다. [서블릿](src/main/java/org/egovframe/backport/VisitServlet.java)은 6.1의 `setCharacterEncoding(Charset)`으로 UTF-8을 지정한다.

| 공개 Boot BOM | 컴파일용 Servlet API (`provided`) | 시험용 내장 Tomcat |
| --- | --- | --- |
| [4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | 6.1.0 | 11.0.27 |
| [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | 6.1.0 | 11.0.30 |

## 실행

저장소 루트에서 JDK 17의 `JAVA_HOME`과 [검증한 Maven 3.9.16](../../maven/README.md)의 `MAVEN_HOME`을 지정한다. [실행기](run.py)는 매번 부모 POM과 모듈을 새 경로에 복사하고 임시 홈·배포본 기본 설정·전용 저장소(`build/phase11/27/public/repository`)에서 `clean verify`를 실행한다. 최초 의존성 조회에만 `--online`을 붙인다. 같은 저장소를 쓰므로 순차 실행한다.

```sh
mise exec python@3.12.16 -- python -m verification.transition.war.run --maven "$MAVEN_HOME" --boot 4.1.3 --online
mise exec python@3.12.16 -- python -m verification.transition.war.run --maven "$MAVEN_HOME" --boot 4.1.4 --online
mise exec python@3.12.16 -- python -m verification.transition.war.run --maven "$MAVEN_HOME" --boot 4.1.4 --preview-seconds 90
```

마지막 명령은 Maven 오프라인 모드로 다시 빌드한다. JVM의 외부 통신을 막는 옵션은 아니다. `EGOV_WAR_HTTP`에 표시된 **실제 URL**을 90초 안에 브라우저로 열면 된다. 기본은 자동 확인 후 즉시 종료다. 서버는 `127.0.0.1:0`에 바인딩하고 운영체제가 정한 포트를 쓴다. 시험 종료 시 Tomcat을 중지·폐기하고 임시 서버 폴더를 삭제한다.

## 판정

- `test`나 `package`만으로는 HTTP를 검사하지 않는다. [WarTest](src/test/java/org/egovframe/backport/WarTest.java)는 `integration-test` 단계에서 `war/target/servlet-war-1.war`를 풀지 않고 `/war`에 배포한다. WAR의 `WEB-INF/lib/`에 JAR이 없고 웹 앱 로더가 직접 서블릿을 읽어야 한다. 별도 Servlet API JAR은 시험 클래스 경로에서도 제외한다.
- `GET /war/visit?area=%EC%84%9C%EC%9A%B8` → `200`, `text/plain;charset=UTF-8`, 본문은 4.1.4 기준 `Apache Tomcat/11.0.30 | Servlet 6.1 | /war/visit: 서울`과 줄바꿈 하나다. 4.1.3에서는 서버 버전만 표대로 달라진다. 컨테이너 지원 버전과 앱에 적용된 버전 모두 6.1이어야 한다. `GET /war/missing` → `404`여야 한다. 프록시와 리다이렉트 추적은 사용하지 않는다.
- 첫 줄의 작업 폴더 아래 `war/target/surefire-reports/TEST-org.egovframe.backport.WarTest.xml`을 확인한다. 종료 0은 Maven 성공, Boot BOM SHA-256 대조, JDK 17 시험 1건과 실패·오류·건너뜀 0을 뜻한다. WAR·XML은 로컬에만 둔다.

Boot 애플리케이션이나 센터 WAR를 기동한 결과가 아니다. 이 소비자만으로 기존 서비스 이전, 외부 WAS 전체 호환성이나 배포 승인을 판정하지 않는다.
