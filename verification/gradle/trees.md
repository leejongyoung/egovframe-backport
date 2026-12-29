# Maven·Gradle 공통 시험 의존 경로

**두 계열 모두 보류(HOLD).** [공통 소비자](../README.md)의 컴파일·실행·시험 구성에서 루트로부터 도달하는 직접·전이 의존성을 대조한다. 빌드 플러그인, 원본 실행환경 전체, 배포 애플리케이션이나 공개판 전환의 의존성을 판정하지 않는다. 컴파일·시험은 실행하지 않는다.

## 실행

저장소 루트에서 Python 3.12, JDK 8·17, [Maven 3.9.16](../maven/README.md), `PATH`의 [Gradle 9.9.4](README.md)를 사용한다. 아래는 보관한 오프라인 입력 경로다. 새로 준비할 때는 Maven 실행기의 `--work`와 Gradle 실행기의 `gradle-home/caches`를 각각 지정한다. 두 계열을 모두 준비해야 한다.

```sh
base=build/phase10/maven-integration-fc6Lh3v5
mise exec python@3.12.16 -- python -B -m tools.dependency_trees \
  --maven "$base/maven" --maven-work "$base/work" \
  --gradle-cache build/phase10/26/run-knrn5sfe/gradle-home/caches
```

- 한쪽만 확인하려면 `--line line43` 또는 `--line line51`을 추가한다. 매번 `build/phase12/38/run-…` 아래에 프로젝트, 홈과 캐시 사본을 격리한다. Maven은 계열별 기준 JVM과 `-o`, Gradle은 JDK 17과 `--offline --dependency-verification=strict`를 쓴다. 누락 시 온라인으로 바꾸지 않는다. 운영체제의 네트워크 차단을 대신하지 않는다.
- 종료 0은 지정 계열의 도구 간 대조 일치, 1은 차이 또는 미해결 의존성, 2는 도구·입력·파싱 오류다. 파서·대조 시험은 `mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p test_dependency_trees.py`로 실행한다. 캐시 사본은 종료 시 지운다. 로그와 클래스 경로 파일에는 절대 경로가 있으므로 외부로 전달하지 않는다.

## Phase 12 · 범위와 판독

실행 결과 두 계열의 일반 컴파일·실행은 모두 빈 구성이었다. `testCompileClasspath`와 `testRuntimeClasspath`를 각각 Maven 시험 구성에 대조했을 때 4.3.2는 각 23개 JAR·58개 경로, Beta-2는 각 25개 JAR·63개 경로로 일치했다. 두 도구 사이의 차이·미해결·충돌은 0건이었다. 요청 버전과 선택 버전이 달라진 경로는 각각 16건·20건이다. **빌드 도구 간 일치와 요청 그대로의 버전 선택은 다르다.**

| Maven `dependency:build-classpath -DincludeScope=` | 포함하는 Maven 유효 범위 | Gradle 구성 |
| --- | --- | --- |
| `compile` | compile, provided, system | `compileClasspath` |
| `runtime` | compile, runtime | `runtimeClasspath` |
| `test` | 전 범위 | `testCompileClasspath`, `testRuntimeClasspath` 각각 |

[공통 POM](../pom.xml)은 직접 의존성을 전부 `test`로, [Gradle](../build.gradle)은 `testImplementation`으로만 선언한다. 일반 컴파일·실행 구성이 비어 있는 것과 의존성 해석 실패를 구별한다. Maven 시험 클래스 경로는 하나뿐이다. 두 Gradle 시험 구성과 각각 비교하되 두 번의 독립적인 Maven 결과로 합산하지 않는다. Gradle 시험 컴파일에 없는 실행 전용 의존성이 있다면 차이로 보고하며 곧바로 도구 결함으로 판정하지 않는다.

- `target/tree.txt`의 Maven `dependency:tree -Dverbose` 전체 경로를 유효 범위와 루트 도달 여부로 나눈 뒤 범위별 실제 클래스 경로와 대조한다. [Gradle 초기화 스크립트](trees.init.gradle)는 구성별 `ResolutionResult`와 실제 클래스 경로를 따로 읽는다. `build/tree.json`에 미해결 요청과 선택된 경로를 구분한다.
- 계열별 `comparison.json`의 `configurations`에서 `edges`는 부모·선택 좌표, `pomScope`는 원래 선언 범위(생략 시 compile), `maven.scope`는 중재 트리의 범위다. Gradle 플랫폼 제약은 JAR 경로와 분리한다. 양쪽 클래스 경로의 좌표·SHA-256을 잠금과 대조한다. Maven `omitted for conflict`는 탈락 경로 수, Gradle `CONFLICT_RESOLUTION`은 선택 모듈 목록이다. 중복·관리·강제 선택을 충돌로 세지 않는다.
- `unresolved`는 Maven 의존성 해석 오류·누락 POM과 Gradle 미해결 요청을 범위별로 남긴다. 이때 해당 계열은 대조 불가이며, 선택 차이 0건으로 기록하지 않는다. 플러그인·검증 도구 실패는 별도 실행 오류다.
- `selectionDelta`는 Maven → Gradle, `scopeDeltas`는 같은 도구의 구성 간, 실행 폴더의 `line43-to-line51.json`은 두 계열 간 추가·제거·버전 변경·같은 좌표의 SHA-256 차이다. 구성·계열 간 차이 자체는 실패가 아니다.

## Phase 11 · 2026-12-29 시험 실행 경로 관측

`run-iguxsl8d`에서 중복으로 생략된 Maven 경로도 부모와 최종 선택 좌표를 연결해 비교했다. `root`의 직접 의존성은 각각 12개다. Gradle의 강제 플랫폼 3개와 제약 16개씩은 JAR 경로 수에 넣지 않았다.

| 계열 | 선택 JAR / 대조 POM | 직접 + 전이 경로 | Maven 중복 생략 | 명시한 요청과 다른 선택 경로 / 모듈 | 두 도구 경로 차이 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 23 / 29 | 12 + 46 | 35 | 16 / 9 | 0 |
| 5.1.0-Beta-2 | 25 / 30 | 12 + 51 | 38 | 20 / 10 | 0 |

- 두 도구의 실제 클래스 경로 JAR과 양쪽 캐시의 POM을 [기존 잠금](README.md#판정과-보관)에 대조했다. POM 수에는 상위 POM·BOM도 포함한다. 캐시에 있는 모든 POM이 해당 실행에서 다시 읽혔다는 뜻은 아니다.
- 위 두 시험 실행 목록을 4.3.2 → Beta-2 순으로 비교하면 `javax.servlet:javax.servlet-api` 1개가 빠지고 `jakarta.servlet:jakarta.servlet-api`, `io.micrometer:micrometer-commons`, `io.micrometer:micrometer-observation` 3개가 추가됐다. 공통 모듈 18개의 버전이 달라졌고 같은 좌표의 SHA-256 차이는 없었다. 이는 계열 간 차이이지 Maven·Gradle 간 불일치가 아니다.
- `spring-integration-core`가 요청한 `reactor-core`는 4.3.2에서 `3.4.34 → 3.4.41-egov.2`, Beta-2에서 `3.7.19 → 3.7.19-egov.2`였다. Maven의 `version managed from`과 Gradle의 `FORCED`가 같은 선택을 가리킨다. 버전을 명시하지 않은 직접 요청은 변경으로 세지 않았다. 별도의 `omitted for conflict`와 `CONFLICT_RESOLUTION`은 양쪽 계열 모두 0건이다. 중복 생략·관리 버전 적용을 충돌로 세지 않는다.
- 양쪽 POM에서 `spring-integration-core → spring-retry` 아래 `org.springframework:*` 제외를 확인했다. 두 트리에서 이 하위 경로로 들어온 해당 모듈은 없었다. 다른 경로의 Spring은 정상이다. Retry 자체의 선택 의존성도 있으므로 제외 규칙만의 효과로 단정하지 않는다. 선택되지 않은 `jackson-module-kotlin`의 `org.jetbrains.kotlin:*`와 Beta-2의 `micrometer-tracing`의 `aopalliance:*`는 비활성으로 구분했다.

[대조기](../../tools/dependency_trees.py)는 이 두 소비자의 고정된 시험 JAR·POM 형식을 대상으로 한다. 공통 POM과 선택 모듈의 선언은 요청·제외 근거이고 경로 자체는 각 도구가 해석한 결과에서만 가져온다. 일반적인 Maven 유효 POM 생성기나 서로 다른 관리 정책의 동등성 증명은 아니다.
