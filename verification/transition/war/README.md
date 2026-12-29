# Servlet 6.1 WAR 배포 확인

[부모 POM](../pom.xml)의 공개 Boot BOM으로 Servlet API와 Tomcat을 선택한다. [기존 시험](../../tomcat/README.md)의 4.3.2는 `javax.servlet` 4.0·Java 8, 5.1.0-Beta-2는 `jakarta.servlet` 6.0·Java 17이다. 여기서는 Java 17, `jakarta.servlet` 6.1, [web.xml](src/main/webapp/WEB-INF/web.xml) 6.1을 사용한다. [서블릿](src/main/java/org/egovframe/backport/VisitServlet.java)은 6.1의 `setCharacterEncoding(Charset)`으로 UTF-8을 지정한다.

| 공개 Boot BOM | 컴파일용 Servlet API (`provided`) | 시험용 내장 Tomcat |
| --- | --- | --- |
| [4.1.3](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.3/spring-boot-dependencies-4.1.3.pom) | 6.1.0 | 11.0.27 |
| [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | 6.1.0 | 11.0.30 |

## 실행

저장소 루트에서 JDK 17의 `JAVA_HOME`과 [검증한 Maven 3.9.16](../../maven/README.md)의 `MAVEN_HOME`을 지정한다. [실행기](run.py)는 매번 부모 POM과 모듈을 새 경로에 복사하고 임시 홈·배포본 기본 설정·전용 저장소(`build/phase12/33/public/repository`)에서 `clean verify`를 실행한다. 아래는 이전 WAR 검증용 저장소를 새 경로에 한 번 복사해 오프라인으로 순차 실행하는 예다. 이전 저장소가 없다면 복사 대신 최초 의존성 조회에만 각 명령에 `--online`을 붙인다.

```sh
mkdir -p build/phase12/33/public
test -e build/phase12/33/public/repository || cp -R build/phase11/27/public/repository build/phase12/33/public/
mise exec python@3.12.16 -- python -m verification.transition.war.run --maven "$MAVEN_HOME" --boot 4.1.3 --preview-seconds 0
mise exec python@3.12.16 -- python -m verification.transition.war.run --maven "$MAVEN_HOME" --boot 4.1.4 --preview-seconds 90
```

Maven 오프라인 모드는 JVM의 외부 통신을 막는 옵션이 아니다. 마지막 명령은 `EGOV_WAR_HTTP`에 표시된 **실제 URL**을 브라우저로 열 수 있도록 90초간 기다린다. `--preview-seconds`는 0~300초이며 기본값 0에서는 기다리지 않는다. 서버는 `127.0.0.1:0`에 바인딩하고 운영체제가 정한 포트를 쓴다. 각 HTTP 시험이 끝나면 실패 시에도 Tomcat을 중지·폐기하고 커넥터 폐기 상태를 확인한다. 임시 서버 폴더는 JUnit이 정리한다.

## 판정

`test`나 `package`만으로는 HTTP를 검사하지 않는다. [WarTest](src/test/java/org/egovframe/backport/WarTest.java)는 `integration-test` 단계에서 다음을 확인한다.

- `war/target/servlet-war-1.war` 안의 `web.xml`과 `VisitServlet.class`를 각각 원본 설정·컴파일 출력과 바이트 단위로 비교한다. `WEB-INF/lib/`의 파일과 `WEB-INF/classes/` 아래 Jakarta·Javax Servlet API를 허용하지 않는다. 별도 Servlet API JAR은 시험 클래스 경로에서도 제외한다. Tomcat은 WAR를 풀지 않고 `/war`에 배포하며 웹 앱 로더가 직접 서블릿을 읽어야 한다.
- `GET /war/visit?area=%EC%84%9C%EC%9A%B8` → `200`, `text/plain;charset=UTF-8`, 본문은 4.1.4 기준 `Apache Tomcat/11.0.30 | Servlet 6.1 | /war/visit: 서울`과 줄바꿈 하나다. 4.1.3에서는 서버 버전만 표대로 달라진다. 컨테이너 지원 버전과 앱에 적용된 버전 모두 6.1이어야 한다. `GET /war/missing` → `404`여야 한다. 프록시와 리다이렉트 추적은 사용하지 않는다.
- `POST /war/visit`의 UTF-8 폼 값 `서울 + 부산&지역=%2B`가 공백·기호까지 그대로 돌아와야 한다. `/war` 경로의 `JSESSIONID`를 다시 보내면 `X-Visit-Count`가 1 → 2가 된다. 세션 디스크 저장을 끄고 앱을 제거하면 같은 주소가 404다. 서버와 포트를 그대로 두고 같은 WAR를 다시 배포하면 웹 앱 로더가 달라지고, 이전 쿠키를 보내도 새 쿠키와 횟수 1을 받아야 한다. 새 쿠키를 다시 보내면 2다. 영구 세션 저장소나 다중 서버 간 세션 공유 시험은 아니다.

첫 줄의 작업 폴더 아래 `war/target/surefire-reports/TEST-org.egovframe.backport.WarTest.xml`을 확인한다. 종료 0은 Maven 성공, Boot BOM SHA-256 대조, JDK 17에서 위 필수 시험 모두 실행 및 실패·오류·건너뜀 0을 뜻한다. WAR·XML은 로컬에만 둔다.

Boot 애플리케이션이나 센터 WAR를 기동한 결과가 아니다. 이 소비자만으로 기존 서비스 이전, 외부 WAS 전체 호환성이나 배포 승인을 판정하지 않는다.
