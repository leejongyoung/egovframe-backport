# Maven·Gradle 공통 회귀 시험

두 빌드가 `src/test/java/org/egovframe/backport/`의 `FrameworkTest`, `SecurityTest`, `IntegrationTest`를 JUnit 4.13.2로 실행한다. Spring Boot, 웹 서버, 배포 대상, 계정은 필요 없다. 이 시험은 선택한 라이브러리 조합의 동작을 비교하며 실제 애플리케이션의 호환성이나 보안 조치 효과를 증명하지 않는다.

## 실행

`verification/`에서 **한 번에 한 계열만** 선택한다. Maven 3.9.16과 Gradle 9.9.4를 기준으로 하며 래퍼는 포함하지 않는다. 두 도구를 같은 JDK에서 먼저 비교하려면 JDK 17을 사용한다.

```sh
mvn -B -ntp -Pline43 clean test
gradle --no-daemon -Pline=line43 clean test

mvn -B -ntp -Pline51 clean test
gradle --no-daemon -Pline=line51 clean test
```

| 프로필 | `egov.line` | 컴파일 목표 | Servlet API | `egov.framework` | `egov.security` | `egov.integration` |
| --- | --- | --- | --- | --- | --- | --- |
| `line43` | 4.3.2 | 8 | javax.servlet 4.0.1 | 5.3.39-egov.2 | 5.8.16-egov.2 | 5.5.20-egov.2 |
| `line51` | 5.1.0-Beta-2 | 17 | jakarta.servlet 6.0.0 | 6.2.19-egov.2 | 6.5.11-egov.2 | 6.5.10-egov.2 |

빌드가 표의 `egov.*` 네 값을 테스트 JVM 시스템 속성으로 전달한다. [POM](pom.xml)의 프로필 속성을 [Gradle](build.gradle)도 직접 읽으므로 Gradle만 사용할 때도 POM은 필요하다. Maven 실행 파일은 필요 없다. 두 도구 모두 [실행환경 기준](../compatibility/README.md)의 Spring BOM 세 개와 별도 관리 버전을 적용한다. `reactor-core`는 각각 `3.4.41-egov.2`, `3.7.19-egov.2`다. Micrometer는 4.3.2의 `core`에 `1.9.17-egov.2`, 5.1.0-Beta-2의 `core`, `commons`, `observation`에 `1.15.12-egov.2`를 지정한다. 버전 관리만으로 의존성을 새로 추가하지 않는다.

### 시험 JVM 선택

Maven은 `JAVA_HOME`과 `PATH`를 기준 JDK에 맞춘다. `line43`은 JDK 8에서, `line51`은 JDK 17에서 기준 시험을 한다. Gradle 9 자체는 JDK 17 이상으로 실행한다. 상위 JDK에서 `--release 8`로 컴파일해도 테스트 JVM이 8로 바뀌지 않는다. 설치한 JDK 8을 Gradle 테스트에만 사용하려면 다음처럼 실행한다.

```sh
JDK8=$(cd .. && python3 -m tools.jdks --home 8) && \
  gradle --no-daemon -Pline=line43 -PtestJdk=8 \
    -Porg.gradle.java.installations.paths="$JDK8" clean test
```

`-PtestJdk`를 생략하면 Gradle의 기본 테스트 JVM을 사용한다. JDK 21·25 등에서의 탐색 시험과 기준 시험은 [JDK별 판정 기준](jdks.md)에 따라 구분한다.

## 공개 저장소와 캐시

기본 명령은 빈 캐시에서 [Maven Central](https://repo.maven.apache.org/maven2/)과 [표준프레임워크 공개 저장소](https://maven.egovframe.go.kr/maven/)를 HTTPS로 조회한다. 인증·상용 저장소·게시 설정을 추가하지 않는다. 개인 설정의 미러나 인증이 적용될 수 있는 환경에서는 아래처럼 별도 설정과 캐시를 사용한다. CI에서도 비밀 값이나 사용자 초기화 스크립트를 주입하지 않는다.

```sh
mkdir -p ../build/verification
printf '<settings/>\n' > ../build/verification/settings.xml
settings="$PWD/../build/verification/settings.xml"
cache="$PWD/../build/verification/maven"
mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$cache" -Pline43 clean test
GRADLE_USER_HOME="$PWD/../build/verification/gradle" \
  gradle --no-daemon -Pline=line43 -PuseMavenLocal -Dmaven.repo.local="$cache" clean test
```

Gradle은 `-PuseMavenLocal`을 준 경우에만 Maven 캐시를 먼저 조회한다. `-Dmaven.repo.local`을 생략하면 기본 로컬 Maven 저장소를 사용한다. 독립적인 원격 해석을 비교할 때는 두 옵션을 모두 뺀다. 필요한 파일이 이미 있으면 Maven `-o`, Gradle `--offline`으로 재실행할 수 있다. 다운로드 실패를 시험 실패와 구별하고 다른 버전으로 대체하지 않는다.

## 결과와 시험 의존성 내보내기

세 소스 중 하나라도 없거나 시험이 전혀 발견되지 않으면 실패한다. `target/surefire-reports/`와 `build/test-results/test/`의 XML에서 세 클래스가 모두 실행됐고 실패·오류·건너뜀이 없는지 확인한다. 다음 계열의 `clean` 전에 결과를 구분해 보관한다.

```sh
mvn -B -ntp -Pline43 clean test dependency:build-classpath
gradle --no-daemon -Pline=line43 clean test exportClasspath
```

각각 `target/test-classpath.txt`, `build/test-classpath.txt`에 **시험 런타임 의존 JAR의 절대 경로**를 운영체제 경로 구분자(Unix `:`, Windows `;`)로 연결해 쓴다. `line51`도 같은 방식이다. 이 목록은 로컬 SBOM 입력용이며 운영 배포물 목록이 아니다. 경로 파일·캐시·JAR을 커밋하거나 게시하지 않는다. 버전 차이는 `mvn -B -ntp -Pline43 dependency:tree`와 `gradle --no-daemon -Pline=line43 dependencies --configuration testRuntimeClasspath`에서 확인한다.
