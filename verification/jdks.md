# Java·Servlet 검증 계획

[검증 표](jdks.csv)는 [실행환경별 최소 Java와 Servlet 계열](../compatibility/README.md)을 바탕으로 정한 **시험 계획**이다. 센터의 지원 선언이나 시험 통과 기록이 아니다. 열의 JDK는 Maven·Gradle을 시작한 JVM이 아니라 **테스트를 실제로 실행할 JVM**(`test_jdk`)이다.

| 실행환경 / 프로필 | 컴파일 목표(`target`) | 시험용 Servlet API | JDK 8 | JDK 17 | JDK 21 | JDK 25 |
| --- | --- | --- | --- | --- | --- | --- |
| 4.3.2 / `line43` | 8 | `javax.servlet` 4.0.1 | 기준 | 탐색 | 탐색 | 탐색 |
| 5.1.0-Beta-2 / `line51` | 17 | `jakarta.servlet` 6.0.0 | 제외 | 기준 | 탐색 | 탐색 |

- **기준**(`baseline`): 해당 계열의 최소 Java에서 반드시 확인할 조합이다. 실패하거나 실행하지 못했다면 그 계열의 기준 검증을 완료한 것으로 보지 않는다.
- **탐색**(`exploratory`): 의존성과 컴파일 목표는 그대로 두고 상위 JVM에서 동작 차이를 찾는다. 통과해도 지원 범위로 승격하지 않으며 기준 시험을 대체하지 않는다.
- **제외**(`excluded`): Java 8은 Java 17 클래스 파일을 로드할 수 없다. `line51`을 Java 8로 낮추거나 `javax.servlet`로 바꿔 시험하지 않는다.

## 로컬 JDK 확인

저장소 루트에서 Python 3.12 이상으로 실행한다. 도구는 JDK를 설치하거나 기본 버전·사용자 설정을 바꾸지 않는다.

```sh
python3 -m tools.jdks
python3 -m tools.jdks --require 8 17
python3 -m tools.jdks --require 8 17 21 25
python3 -m tools.jdks --home 17
```

`JAVA_HOME`을 먼저 보고 `JAVA_8_HOME`, `JAVA17_HOME`, `JAVA_HOME_21_X64`, `JDK25_HOME` 같은 환경 변수, mise의 `installs/java`, Linux의 `/usr/lib/jvm`, macOS의 시스템·사용자 `JavaVirtualMachines`, 마지막으로 `PATH`의 실제 `javac`가 속한 JDK(`release` 파일 필요)를 확인한다. mise 경로는 `MISE_INSTALLS_DIR`, `MISE_DATA_DIR`, `XDG_DATA_HOME`을 반영한다. 별도 위치는 명령 앞에 `JAVA_HOME`을 지정한다. 신뢰하는 설치 경로만 사용한다.

심볼릭 링크와 macOS의 `Contents/Home`을 해석해 같은 홈은 한 번만 표시한다. 디렉터리 이름 대신 그 홈의 `java -version`과 `javac -version`이 모두 성공하고 주 버전이 같아야 **발견**이다. **미확인**은 탐색 범위 밖, JRE만 설치, 실행 실패·시간 초과, 버전 불일치 등도 포함한다. 기본 표는 미확인 항목이 있어도 종료 코드 0이다. `--require`는 요청한 버전 중 하나라도 미확인이면 1, `--home`은 지정 버전의 첫 번째 실제 경로만 출력하고 없으면 1로 종료한다. 표와 경로는 로컬 확인용이며 공유 기록에서는 개인 경로를 뺀다.

## 빌드와 판정

1. [빌드 절차](README.md)에 따라 같은 프로필의 Maven·Gradle 의존성 그래프를 [관리 버전](../compatibility/runtime.csv)과 대조한다. 두 Servlet API를 섞지 않는다. API JAR을 넣은 단위 시험은 실제 컨테이너 검증이 아니다.
2. 빌드 도구 JVM, 컴파일러 JDK, 컴파일 목표, 테스트 JVM을 각각 확인한다. 목표 8·17의 클래스 파일 주 버전은 각각 52·61이다. 새 컴파일러의 `--release 8`은 Java 8 API와 바이트코드를 대상으로 하지만 실행 JVM까지 8로 바꾸지 않는다. JDK 8 자체에는 `--release`가 없다. 상위 JDK에서 목표를 지정할 수 없다면 맞는 컴파일러를 별도로 선택하고 목표는 유지한다.
3. 아래는 `line43` 기준 시험과 `line51` 기준 시험을 **각각** 시작하는 예다. 저장소 루트에서 실행하며 환경 변수 변경은 해당 서브셸에만 적용한다. 나머지 조합도 같은 프로필로 양쪽 빌드 도구를 비교한다.

```sh
(
  JAVA_HOME=$(python3 -m tools.jdks --home 8) || exit 1
  export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
  cd verification && mvn -B -ntp -Pline43 clean test
)
(
  JAVA_HOME=$(python3 -m tools.jdks --home 17) || exit 1
  export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
  cd verification && gradle --no-daemon -Pline=line51 clean test
)
```

Gradle 9는 실행에 Java 17 이상이 필요하다. `line43`의 Java 8 실행은 우선 Maven 3.9와 JDK 8로 확인한다. Gradle 9에서는 빌드 JVM을 17 이상으로 두고 테스트 작업에 JDK 8 실행기를 별도로 지정한 경우에만 Java 8 실행으로 센다. 그렇지 않으면 실제 테스트 JVM의 탐색 결과로 기록한다. 도구 자체가 시작되지 않은 경우와 애플리케이션 시험 실패를 구분한다.

4. 빌드 로그의 테스트 프로세스 실행 명령이나 테스트 JVM의 `java.version`으로 행을 확정한다. `mvn -v`·`gradle --version`만으로는 부족하다. `FrameworkTest`, `SecurityTest`, `IntegrationTest`가 모두 실행되고 실패·오류·건너뜀이 없으며 변경 전후의 정상 기능과 회귀 시험 관측값이 기대값과 맞아야 해당 조합을 통과로 기록한다.
5. 계열·프로필, 도구와 각 JDK의 배포판·버전, 목표, Servlet API, 명령, 시험별 기대값·관측값, 실패 또는 미실행 사유를 함께 남긴다. 실제 웹 배포를 검증할 때는 컨테이너 제품·버전과 요청 처리 결과도 별도로 기록한다. 다른 조합이나 운영 환경에 결과를 일반화하지 않는다.
