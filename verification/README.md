# Maven·Gradle 공통 회귀 시험

Maven과 Gradle이 같은 [회귀 시험](regression.md)을 JUnit 4.13.2로 실행한다. `FrameworkTest`, `MvcTest`, `SecurityTest`, `IntegrationTest`, `JdbcTest`는 외부 서버나 계정 없이 동작한다. MVC는 Spring Test, JDBC는 테스트 전용 메모리 DB H2를 사용한다. 실제 애플리케이션의 호환성이나 보안 조치 효과를 증명하지 않는다.

## 전체 조합 검사

저장소 루트에서 `python3 -m tools.run_matrix`를 실행하면 [JDK 표](jdks.csv)에서 제외한 한 조합을 뺀 7개를 차례로 실행한다. 기준 조합에는 Maven 3.9.16, 탐색 조합에는 Gradle 9.9.4를 사용한다. Python 3.12 이상과 JDK 8·17·21·25가 필요하다. `python3 -m tools.jdks --require 8 17 21 25`로 먼저 확인할 수 있다.

실행할 때마다 `build/verification/run-…/`을 새로 만들어 조합별 시험 XML과 로컬 클래스 경로를 분리한다. Maven은 빈 설정과 기본 `~/.m2/repository`를, Gradle은 프로젝트의 `build/verification/gradle` 캐시를 사용한다. 의존성이 없으면 공식 저장소에 접속한다. 첫 실패에서 중단하므로 이전 실행의 통과 결과가 새 보고서에 섞이지 않는다. 실행 중 같은 프로젝트에서 다른 `clean` 작업을 하지 않는다.

- 기본 실행: 공통 시험의 결과와 실제 JVM을 [조합 보고서](matrix.md) `matrix.md`로 확인한다. 기준 JVM의 클래스 경로 SBOM과 [빌드 영수증](../artifacts/integrity.md)은 `sbom/`에 저장한다. 절대 경로가 포함된 자료는 공유하지 않는다.
- `python3 -m tools.run_matrix --integrations`: 기준 JVM에서 [Tomcat 9·10.1](tomcat/README.md), [메모리 DB H2·HSQLDB](database/README.md)와 [공식 예제의 렌더러](sample/README.md)도 실행한다. 이 모드의 결과는 [통합 보고서](summary.md) `summary.md`다. Tomcat은 루프백에 임시 포트를 열며, 렌더러 시험은 고정된 예제 파일을 GitHub에서 받는다.
- 두 모드 모두 공통 시험의 [Maven·Gradle 의존성 일치 여부](parity.md)를 마지막에 별도 확인한다. JUnit 보고서가 통과여도 이 대조가 실패하면 실행은 실패다.
- [공식 웹 예제 전체 WAR 빌드](web-sample/README.md)는 예제 원본의 별도 의존성과 빌드 설정을 사용한다. 두 모드에 자동으로 포함되지 않는다.

### 오프라인으로 다시 검사

첫 실행은 온라인에서 같은 도구와 JDK로 마친다. 통합 시험까지 반복하려면 처음에도 `--integrations`를 준다. 이후 저장소 루트에서 다음 중 하나를 실행한다.

```sh
python3 -m tools.run_matrix --offline
python3 -m tools.run_matrix --offline --integrations
```

- Maven은 `-o`와 `~/.m2/repository`, Gradle은 `--offline`과 `build/verification/gradle/caches`의 읽기 전용 의존성 캐시를 쓴다. Gradle 사용자 홈은 실행마다 새로 만들고 Maven 캐시로 대신하지 않는다. 의존성·플러그인의 원격 조회와 재다운로드를 피하지만, JVM 기동·컴파일·시험·SBOM 생성과 두 도구의 JAR 대조는 생략하지 않는다. 실행 시간 단축을 보장하지 않는다.
- 통합 모드는 `verification/sample/target/<프로필>/`의 `*.java.download` 중 [예제 POM](sample/pom.xml)이 지정한 원본만 새 작업 폴더에 가져온다. 두 계열 모두 SHA-256을 먼저 확인하므로 GitHub에서 다시 받지 않는다. 예제에만 `clean` 대신 새 폴더에서 `test`를 실행한다. POM의 원본·MVC JAR 검사도 그대로 적용한다. 이전 클래스·시험 XML과 Gradle 작업 결과는 재사용하지 않는다.
- 필수 캐시가 없거나 해시가 다르면 실패한다. 온라인으로 재시도하거나 다른 버전으로 대체하지 않는다. 해시 불일치는 기존 근거를 보존한 채 조사한다. 오프라인 옵션은 의존성 해석을 제어하며 네트워크 차단 장치가 아니다. Tomcat의 루프백 통신은 필요하다.

개인 Maven 저장소나 기존 프로젝트의 `target/`과 분리하려면 첫 실행부터 같은 `--cache-dir`을 지정한다. 다음 예에서 온라인 준비는 한 번만 필요하다.

```sh
python3 -m tools.run_matrix --cache-dir build/matrix-cache --integrations
python3 -m tools.run_matrix --cache-dir build/matrix-cache --integrations --offline
```

두 명령 모두 임시 프로젝트에서 시험한다. 지정 폴더의 `repository/`는 Maven 저장소, `gradle/`은 온라인 준비용 Gradle 홈이다. 오프라인에서는 이 홈의 `caches/`만 읽는다. `samples/<프로필>/`에는 통합 시험에서 해시를 확인한 예제 원본만 남겨 프로젝트를 `clean`해도 재사용한다. 공통 시험만 할 때는 두 명령에서 `--integrations`를 뺀다. 캐시를 동시에 갱신하거나 게시하지 않는다.

오프라인에서는 JVM을 찾기 전에 두 도구의 계열별 Servlet API JAR과 Gradle 메타데이터 유무부터 확인한다. 지정한 폴더에서 빠진 입력을 기본 캐시로 보충하지 않는다. 전체 의존성과 플러그인은 각 도구가 실행 중에 확인하므로 사전 확인만으로 통과를 판정하지 않는다.

### 오프라인 캐시 무결성 대조

신뢰하는 준비 실행을 마치고 캐시를 쓰는 다른 작업을 중지한 뒤, 캐시 **밖**에 새 목록을 만든다. 첫 두 명령은 JDK·빌드 도구나 네트워크를 사용하지 않고 캐시를 읽기만 한다. 세 번째 명령은 대조가 통과한 경우에만 오프라인 시험까지 실행한다.

```sh
python3 -m tools.run_matrix --cache-dir build/matrix-cache --record-cache build/matrix-cache.csv
python3 -m tools.run_matrix --cache-dir build/matrix-cache --verify-cache build/matrix-cache.csv
python3 -m tools.run_matrix --cache-dir build/matrix-cache --verify-cache build/matrix-cache.csv --offline --integrations
```

- 목록은 Maven `repository/` 전체(플러그인·POM·해석 기록 포함)와 Gradle `gradle/caches/modules-2/` 전체(관리용 `modules-2.lock`, `gc.properties` 제외)를 도구별 상대 경로·바이트 수·SHA-256으로 기록한다. 예제 원본은 목록이 아니라 통합 시험 시 POM의 해시로 검사한다.
- `--cache-dir`을 빼면 기본 캐시를 사용한다. 개인 Maven 저장소의 다른 프로젝트 변경도 검출하므로 전용 캐시를 권장한다. 같은 구조로 옮긴 캐시도 대조할 수 있다. 파일 누락·추가·변경, 링크·특수 파일 또는 목록 순서 변경은 실패다. 목록은 덮어쓰지 않으며 불일치 시 내려받거나 복구하지 않는다.
- 목록은 준비 시점과의 일치만 확인한다. 원본의 진위나 의존성 완전성을 보증하지 않는다. 경로에 비공개 좌표가 포함될 수 있으므로 목록을 게시하지 말고 캐시와 분리해 보호한다. 갱신이 필요하면 변경 원인을 확인하고 새 파일에 기록한다.

### 보관한 실행과 캐시를 함께 대조

캐시 목록만 대조하면 시험이 실제로 어느 저장소를 사용했는지는 알 수 없다. 신뢰하는 로컬 실행 폴더와 당시의 목록을 지정해 다음처럼 다시 확인한다. 기본 캐시로 시험했다면 `--cache-dir`을 뺀다.

```sh
python3 -B -m tools.cache recheck --input "$RUN" --verify-cache build/matrix-cache.csv --cache-dir build/matrix-cache
```

캐시를 옮기거나 갱신하지 않은 상태에서 실행한다. 위 목록 전체를 실제 파일과 대조하고, 7개 조합의 `test-classpath.txt`가 각각 그 Maven 저장소와 Gradle `modules-2/files-2.1` 아래를 가리키는지 확인한다. 같은 내용의 다른 저장소, 링크로 바꾼 루트, `parity.json`만 있는 실행은 허용하지 않는다. 공통 시험 JAR의 좌표·SHA-256을 5쌍 대조하고 같은 실행의 두 SBOM·빌드 영수증을 다시 검사한다. 불일치 시 종료 1이며 목록·캐시·실행 결과를 수정하지 않는다. JVM·네트워크 없이 입력만 확인하므로 시험 재실행이나 통합 예제 원본 검증을 대신하지 않는다.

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

필수 소스가 없거나 시험이 전혀 발견되지 않으면 실패한다. `target/surefire-reports/`와 `build/test-results/test/`의 XML에서 필수 클래스가 모두 실행됐고 실패·오류·건너뜀이 없는지 확인한다. 다음 계열의 `clean` 전에 결과를 구분해 보관한다.

```sh
mvn -B -ntp -Pline43 clean test dependency:build-classpath
gradle --no-daemon -Pline=line43 clean test exportClasspath
```

각각 `target/test-classpath.txt`, `build/test-classpath.txt`에 **시험 런타임 의존 JAR의 절대 경로**를 운영체제 경로 구분자(Unix `:`, Windows `;`)로 연결해 쓴다. `line51`도 같은 방식이다. 이 목록은 로컬 SBOM 입력용이며 운영 배포물 목록이 아니다. 경로 파일·캐시·JAR을 커밋하거나 게시하지 않는다. 버전 차이는 `mvn -B -ntp -Pline43 dependency:tree`와 `gradle --no-daemon -Pline=line43 dependencies --configuration testRuntimeClasspath`에서 확인한다.

## 2026-12-30 미착수 그룹 재실행

오프라인 검사를 두 모드 모두 다시 돌렸다. 기본 실행은 종료 0(`build/verification/run-d0vvz5t5`), 통합 실행도 종료 0이다(`build/verification/run-sa2awa1o`, Tomcat·메모리 DB·렌더러와 두 도구 JAR 대조 포함). 캐시 해시 대조도 통과했다. 판정(HOLD)은 그대로다.
