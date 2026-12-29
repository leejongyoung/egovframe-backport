# Maven·Gradle 시험 의존성 대조

[공통 회귀 시험](README.md)에서 **같은 실행환경 계열의 두 빌드 도구가 같은 JAR을 선택했는지** 확인한다. [JDK 표](jdks.csv)의 Maven 기준 2개와 Gradle 탐색 5개가 모두 필요하다. 계열끼리 비교하거나 JDK별 차이를 예외로 허용하지 않는다.

## 이미 실행한 결과 확인

저장소 루트에서 `ROOT`를 [전체 조합 실행](README.md#전체-조합-검사)이 만든 `build/verification/run-…` 한 곳으로 지정한다. 각 조합의 `test-classpath.txt`와 그 안의 JAR이 남아 있어야 한다. 다시 빌드하거나 다운로드하지 않는다.

```sh
python3 -m tools.classpath_parity --input "$ROOT"
```

- **종료 코드 0:** 다섯 쌍 모두 일치했다. JAR 순서, 캐시 위치, Gradle 캐시 키는 비교하지 않는다. 파일명만 같아도 그룹이나 버전이 다르면 다른 좌표다.
- **종료 코드 1:** Maven 기준으로 Gradle에 없는 모듈은 `누락`, Gradle에만 있으면 `추가`다. 그룹·아티팩트·분류자(classifier)가 같으면 먼저 버전을 비교하고, 버전까지 같을 때만 파일 전체의 SHA-256 차이를 센다. [의존성 트리 확인 명령](README.md#결과와-시험-의존성-내보내기)으로 해당 조합부터 조사한다. 같은 좌표에서 해시가 다르면 캐시나 기존 근거를 덮어쓰지 않는다.
- **비교 불가도 미통과:** 입력이 없거나 비었을 때, 좌표를 식별할 수 없거나 파일이 유효한 JAR이 아닐 때, 좌표가 중복되거나 같은 모듈에 버전이 여럿일 때는 통과시키지 않는다. 계열별 Servlet API 좌표도 확인한다. 실제 JVM과 시험 결과는 [조합 보고서](matrix.md)에서 별도로 확인한다.

## CI에서 경로 없이 전달하기

[Java 검증 작업](../.github/workflows/verification.yml)은 각 조합에서 캐시에 접근할 수 있을 때 영수증을 만든다. 아래는 Maven 예다. Gradle은 `verification/build/test-classpath.txt`를 쓴다.

```sh
python3 -m tools.classpath_parity \
  --classpath verification/target/test-classpath.txt \
  --output "$RUNNER_TEMP/common/parity.json"
```

`parity.json`은 `그룹:아티팩트:버전[:분류자]`를 키로, SHA-256 소문자 64자리를 값으로 담은 UTF-8 JSON 객체다. `line43-jdk8-maven/parity.json`처럼 **조합별 디렉터리 바로 아래**에 7개를 모으면 같은 `--input` 명령으로 비교할 수 있다. 조합이 더 있거나, 원본과 영수증을 섞거나, 중첩 디렉터리에 사본을 두면 실패한다. 원본 경로 파일·JAR·캐시는 공유하지 않는다. 영수증만으로는 실행 시점이나 파일 출처를 증명할 수 없으므로 서로 다른 실행을 섞지 않는다.

## 관측한 범위와 차이

2026-12-29 로컬에 보관한 공통 시험 7개 조합의 경로 목록과 캐시를 대조했다. 아래는 [MVC·JDBC 시험](regression.md)을 포함한 구성이다. JAR 수는 조합당 관측값이지 통과 기준이 아니다.

| 실행환경 | Maven JDK | Gradle JDK | 도구별 JAR 수 | 누락·추가·버전·SHA-256 차이 |
| --- | ---: | --- | ---: | ---: |
| 4.3.2 | 8 | 17·21·25 | 23 | 각 0 |
| 5.1.0-Beta-2 | 17 | 21·25 | 25 | 각 0 |

- **시험 범위:** [Maven](pom.xml)의 시험 의존성과 [Gradle](build.gradle)의 `testRuntimeClasspath` 사이에 한쪽만 필요한 JAR은 관측되지 않았다. `-egov.2`가 아닌 H2, JUnit, Hamcrest, Servlet API, Spring Retry, Reactive Streams도 비교한다. [배포 근거 대조](../artifacts/integrity.md)의 범위 밖이라고 빼지 않는다.
- **계열 차이:** `4.3.2`는 `javax.servlet`, `5.1.0-Beta-2`는 `jakarta.servlet`을 사용한다. 후자에만 `micrometer-commons`와 `micrometer-observation`이 있었다. 버전 관리 대상인 `micrometer-core`는 두 계열 모두 이 경로에 없었다.
- **실행 간 차이:** 앞선 별도 실행은 각각 20개·22개로 그 안에서도 다섯 쌍이 일치했다. 두 실행의 Maven 목록을 비교하면 위 구성에만 `spring-test`, `spring-jdbc`, `h2`가 추가됐다. Tomcat·별도 DB·예제 시험, 빌드 플러그인, BOM 자체는 공통 시험의 JAR 목록에 합치지 않는다.

양쪽에 동시에 생긴 동일한 변경, 클래스 로딩 순서, 운영 배포 내용이나 보안 조치 효과는 이 검사로 판단할 수 없다. [통합 보고서](summary.md)의 시험·빌드 영수증 판정과 구분한다.

## Spring Integration 시험과 실행환경 재빌드 구분

`run-xitezqam`의 공통 시험에서 두 도구가 선택한 [Integration](../upstream/integration.md) 기본 JAR은 계열별로 **Core 하나**다. 4.3.2는 `5.5.20-egov.2`(관리 37개 중 1개), Beta-2는 `6.5.10-egov.2`(41개 중 1개)다. 함께 시험한 Framework Messaging은 각각 `5.3.39-egov.2`, `6.2.19-egov.2`다. 모두 센터 원장의 SHA-256과 같다. `IntegrationTest`는 4개·3개 조합에서 각 7건씩 통과했다. 다른 어댑터나 실행환경 자체의 JAR을 시험한 수가 아니다.

```sh
origins() {
  mise exec python@3.12.16 -- python -B -m tools.integration_origins \
    --repository build/phase3/maven --central build/phase9/15/central \
    --input build/verification/run-xitezqam --rebuild build/phase8/12/original.json "$@"
}
mkdir -p build/phase15/60
out=$(mktemp -d build/phase15/60/run-XXXXXXXX)/origins.json
origins --output "$out" && origins --verify "$out"
```

- `--input`과 `--rebuild`는 한 쌍이다. 오프라인에서 공통 시험 경로 7개·XML 35개·Maven SBOM과 영수증 각 2개, 별도 [원본 재빌드 대조표](../artifacts/rebuild-report.md)의 해시를 기록한다. `--verify`는 같은 입력으로 결과 전체를 다시 계산한다. 공통 시험 폴더에 사본을 추가하거나 경로 대신 `parity.json`을 넣지 않는다. 별도 Tomcat·DB·예제 결과는 이 판정에 쓰지 않는다.
- Maven은 `IntegrationTest` XML의 JVM·Surefire 경로도 대조한다. Gradle은 내보낸 경로와 공통 시험 JVM 표식을 확인하며, 개별 클래스의 실제 로딩 위치까지 증명하지 않는다.
- `coverage.lines`의 `test_classpath`와 `runtime_rebuild`는 별개다. 지정한 대조표에서 4.3.2는 28개 중 1개 미생성·27개 해시 불일치, Beta-2는 클래스가 같아도 31개 모두 전체 해시가 다르다. 시험 통과나 공개판과의 소스 일치로 이를 대체하지 않는다. 종료 0은 대조 성공일 뿐이며 **배포 HOLD**다.
