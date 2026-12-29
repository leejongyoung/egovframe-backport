# JDK 조합 보고서 읽기

[공통 시험](README.md)의 한 실행에서 나온 JUnit XML을 [검증 표](jdks.csv)와 대조한다. 확인하려는 것은 **같은 시험을 요청한 계열과 JVM에서 실행했는가**이다. 의존성 해석이나 빌드가 중단돼 XML이 없을 때는 시험 자체가 실패했다고 단정하지 않는다.

## 보고서 만들기

저장소 루트에서 Python 3.12 이상으로 실행한다. `build/verification/` 바로 아래에 조합별 디렉터리가 있는 경우의 명령이다.

```sh
python3 -m tools.matrix --input build/verification --output build/phase3/matrix.md
```

[전체 조합 실행](README.md#전체-조합-검사)으로 새 결과를 모았다면 `--input`은 실행 시 출력된 `build/verification/run-…/` **한 곳**이다. 기본 실행은 `matrix.md`를, `--integrations`와 CI는 같은 공통 시험 판정에 Tomcat·예제·SBOM 검증을 더한 [통합 보고서](summary.md)를 만든다. 서로 다른 실행의 결과를 합치지 않는다. 공통 시험은 각 조합 아래의 하위 디렉터리를 포함해 `TEST-*.xml`만 읽는다. 빌드, JDK 검색, 네트워크 연결, `test-classpath.txt`는 필요 없다.

- **종료 코드 0**: 기준 2개와 탐색 5개가 모두 통과했다. `line51`의 JDK 8은 컴파일 목표 17보다 낮아 제외하며, 미실행이나 통과로 세지 않는다.
- **종료 코드 1**: 미통과 조합이 있으면 보고서를 남긴다. `미통과 사유`에서 조합별로 누락·불일치와 실패한 시험을 찾는다. 입출력 자체가 실패했다면 표준 오류를 확인한다. 오래된 XML로 빈칸을 채우지 말고 해당 빌드의 의존성 해석·컴파일·시험 로그를 순서대로 확인한다.

## 비교 기준

1. `line43-jdk8-maven`처럼 디렉터리 이름은 **요청**을 표시한다. Maven은 각 클래스의 `properties`에서 `egov.line`과 `java.version`을 읽는다. Gradle은 `FrameworkTest`의 `system-out`에 시험 JVM이 출력한 `EGOV_TEST_RUNTIME 계열 java.version` 한 줄을 읽는다. 예를 들어 `1.8.0_514`의 주 버전은 8이다. 계열이나 주 버전이 다르거나 근거가 없으면 통과시키지 않는다. Gradle 표식은 해당 조합의 관측값이지 다른 클래스별 JVM이나 빌드 도구 JVM의 독립적인 기록이 아니다.
2. `FrameworkTest`, `MvcTest`, `SecurityTest`, `IntegrationTest`, `JdbcTest`가 모두 있어야 한다. 빈 클래스, 중복 클래스·시험, 읽지 못한 XML, `testsuite` 집계와 `testcase` 내역의 차이, 실패·오류·건너뜀이 있으면 미통과다. 표의 건수는 읽어 들인 `testcase` 기준이다. 원본 로그·예외 본문·호스트·경로는 옮기지 않는다.
3. 탐색 조합은 **같은 계열의 Maven 기준**과 대조한다. 두 계열도 같은 시험 소스를 쓰므로 `line51` 기준에 `line43` 기준과 다른 시험이 있으면 차이를 표시한다. 개수가 같아도 클래스와 메서드 이름이 바뀌면 누락과 추가로 구분한다. 어느 쪽에서 변경됐는지는 소스와 함께 확인한다. 모든 조합에서 동시에 빠진 개별 메서드나 구현 변경은 XML 간 대조만으로 알 수 없다. 시험 수를 이전 기록에 고정하지 않는다.

## Phase 2 기록에서 확인한 차이

공통 시험을 늘리기 전 보관한 7개 조합의 XML 21개를 대조했다. 각 조합은 `FrameworkTest` 4개, `IntegrationTest` 3개, `SecurityTest` 2개로 **같은 9개 시험**이었다. 합계 63건에서 실패·오류·건너뜀은 없었다. 그러나 당시 Gradle XML에는 시험 JVM 표식이 없었다. 따라서 그 자료로 실제 시험 JVM까지 확인할 수 있는 조합은 **Maven 기준 2개**뿐이다.

| 조합 디렉터리 | XML에서 확인한 java.version | 클래스 시간 합계(초) |
| --- | --- | ---: |
| `line43-jdk8-maven` | 1.8.0_514 | 0.138 |
| `line43-jdk17-gradle` | 미확인 | 0.072 |
| `line43-jdk21-gradle` | 미확인 | 0.079 |
| `line43-jdk25-gradle` | 미확인 | 0.073 |
| `line51-jdk17-maven` | 17.0.21.1 | 0.135 |
| `line51-jdk21-gradle` | 미확인 | 0.086 |
| `line51-jdk25-gradle` | 미확인 | 0.088 |

시간은 각 `testsuite`의 `time`을 더한 값이다. 빌드 전체 시간도, JDK별 성능 순위도 아니다. 두 기준은 JVM뿐 아니라 실행환경·라이브러리도 다르고, 기준과 탐색은 빌드 도구까지 다르다. 차이를 JVM 하나의 영향으로 해석하지 않는다. 새 시험의 판정은 해당 실행의 보고서로 확인한다. 공통 시험의 통과가 공식 지원, 실제 컨테이너 배포나 보안 조치 효과를 뜻하지 않는다.
