# Spring Boot 3.5.16 · eGovFrame 5.1.0 열 이름 변환 예제

`GET /api/property?column=USER_ID`는 `EgovStringUtil.convertToCamelCase`로 DB 열 이름을 `userId`로 바꾼다. 응답의 `requestId`로 같은 요청의 `org.egovframe.boot.logging.access` 로그를 찾을 수 있다. HTML 화면이 없는 로컬 JSON API다.

## 실행

저장소 루트에서 JDK 17, Maven 3.9.16, Python 3.12로 실행한다. [저장소 설정](../../web-sample/settings.xml)으로 Maven Central과 센터 Maven에서 의존성을 받는다. 외부 서버나 Docker는 필요 없다.

```sh
export JAVA_HOME="$(python3 -m tools.jdks --home 17)"
bash verification/services/boot/run.sh
```

실행마다 `build/phase9/26/run.*/boot`에 예제만 복사해 `mvn package`를 실행한다. 기본 캐시는 `build/phase9/26/repo`다. 다른 쓰기 가능한 캐시를 쓰려면 `EGOV_MAVEN_REPO`로 지정한다. 세 시험을 실행하고 누락·실패·오류·건너뜀이 없을 때만 통과한다. 결과는 해당 실행의 `target/surefire-reports/TEST-org.egovframe.backport.boot.BootSampleTest.xml`에 있다. 시험 종료 시 서버도 종료된다.

직접 호출하려면 마지막 줄에 나온 **그 실행의 JAR 경로**를 사용한다. 다음 명령은 저장소 루트의 Bash에서 경로를 입력받는다.

```bash
read -r -p '실행 JAR 경로: ' jar
"$JAVA_HOME/bin/java" -jar "$jar"
```

[기본 설정](src/main/resources/application.properties)은 `127.0.0.1`에만 바인딩하고 포트를 자동 배정한다. `Tomcat started on port` 뒤의 숫자를 **다른 터미널**에서 입력한다. 실행을 마치면 첫 터미널에서 `Ctrl+C`로 중지한다.

```bash
read -r -p 'Tomcat 포트: ' port
url="http://127.0.0.1:$port/api/property"
curl -i -G --data-urlencode 'column=USER_ID' "$url"
curl -i -G --data-urlencode 'column=게시판_POST_ID' "$url"
curl -i -G --data-urlencode 'column=USER__ID' "$url"
```

## 확인 결과 · 2026-12-29 KST

Temurin 17.0.21.1과 Maven 3.9.16으로 빈 전용 캐시에서 시작했다. [HTTP 시험](src/test/java/org/egovframe/backport/boot/BootSampleTest.java)은 애플리케이션의 `main`으로 내장 Tomcat을 구동했다. **3건 통과, 실패·오류·건너뜀 각 0건**이다. 시험과 별도로 만들어진 실행 JAR을 `java -jar`로 기동했다. 이 프로세스의 수신 소켓은 `127.0.0.1:62402` 하나였고, 아래 네 요청을 보낸 뒤 종료했다. 포트와 ID는 재실행 때 달라진다.

| 입력 | 실행 JAR에서 확인한 응답 |
| --- | --- |
| `USER_ID` 두 번 | 둘 다 200, `property`는 `userId`, 32자리 16진수 `requestId`는 서로 다름 |
| `게시판_POST_ID` | 200, `property`는 `게시판PostId` |
| `USER__ID` | 400. 구분자 사이가 빈 열 이름은 변환 전에 거부 |

세 성공 응답의 ID가 각각 같은 요청의 접근 로그와 일치했다. [애플리케이션](src/main/java/org/egovframe/backport/boot/BootSample.java)은 필터를 직접 등록하거나 ID를 만들지 않는다. 로깅 스타터가 자동 등록한 `EgovTraceLoggingFilter`가 요청 중 설정한 MDC 값을 읽는다. 별도 분산 추적 서비스와의 연동은 시험하지 않았다.

[예제 POM](pom.xml)은 센터의 `org.egovframe.boot:egovframe-boot-starter-parent:5.1.0`을 상속한다. 문자열 모듈을 통해 들어오는 `egovframe-rte-fdl-logging`은 제외해 Boot의 Logback과 SLF4J 제공자가 중복되지 않게 했다. 실행 JAR의 `BOOT-INF/lib`에서 Boot `3.5.16`, Spring Web MVC `6.2.19-egov.2`, 내장 Tomcat `10.1.61`과 다음 두 센터 JAR을 확인했다.

| 센터 모듈 | 실행 JAR 안의 파일 SHA-256 |
| --- | --- |
| `org.egovframe.boot:egovframe-boot-starter-logging:5.1.0` | `d9a3030e7beb5c325587f5688917a590f7c3c28042a6a1e3b13b8c0cb3076601` |
| `org.egovframe.rte:egovframe-rte-fdl-string:5.1.0` | `d4b70b6de4b53aa51eabae33fbdb68ec3d41d94fcd3936e15e8d7545f166b352` |

`5.1.0`은 센터 Maven 좌표다. 이 시험은 Beta-2 원본 재빌드, 외부 WAS 배포, [Boot 지원 정책이나 권고 반영 여부](../../../reviews/boot.md)를 확인한 결과가 아니다. JAR·로그·원본 시험 XML은 로컬에만 둔다.
