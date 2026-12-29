# JDK 배포판별 컴파일·실행 결과 대조

2026-12-29 macOS arm64에서 [기준 JDK](jdks.csv)별로 같은 [FrameworkTest.java](src/test/java/org/egovframe/backport/FrameworkTest.java)와 같은 순서의 의존 JAR을 사용했다. **네 조합에서 각각 7개 시험이 통과했고, 같은 계열의 두 컴파일러가 만든 클래스 3개는 파일별 SHA-256이 모두 일치했다.** 다른 계열끼리는 비교하지 않았다.

| 실행환경 · Spring Framework | 기준 배포판 · `java.runtime.version` | 대조 배포판 · `java.runtime.version` | JAR | JUnit 기준 / 대조 | 클래스 일치 |
| --- | --- | --- | ---: | ---: | ---: |
| 4.3.2 · 5.3.39-egov.2 | Zulu · `1.8.0_514-b01` | Corretto · `1.8.0_514-b01` | 23 | 7/7 · 7/7 | 3/3 |
| 5.1.0-Beta-2 · 6.2.19-egov.2 | Temurin · `17.0.21.1+2` | Corretto · `17.0.21.1+2-LTS` | 25 | 7/7 · 7/7 | 3/3 |

`java.vendor`는 각각 `Azul Systems, Inc.`, `Eclipse Adoptium`, 두 Corretto는 `Amazon.com Inc.`였다. JDK 17에서는 런타임 버전의 `-LTS` 표기가 달랐다. [배포판 출처와 Corretto 압축 파일 해시](vendors.md#macos-arm64-실측--2026-12-29)는 이전 대조와 같다.

| 실행환경 | 입력 검증 SBOM SHA-256 | 두 배포판의 `FrameworkTest.class` SHA-256 |
| --- | --- | --- |
| 4.3.2 | `82ad3a4c70b5513ece940d91512410d380874d655c1af2013d7da315b1d1c5b6` | `edeb2bb603cd576eb8c8d625cf591d7a1bbd61a642bfab0a41d95251c67f0cc7` |
| 5.1.0-Beta-2 | `b58edb1fe47e9117c2a873d7bce54e838a0e6995df10085262636cf24ab2efdf` | `e6accf417883418a59a9798551cb0fee952500c6ef885a914916ff689fa0dd43` |

## 전체 빌드 없이 재현하기

저장소 루트에서 Python 3.12 이상을 사용한다. `ROOT`에는 신뢰하는 [공통 시험 실행](README.md#전체-조합-검사) 한 건의 디렉터리를 지정한다. 두 Maven 기준 조합의 `test-classpath.txt`, 그 안의 실제 JAR, `sbom/`의 계열별 `verification-resolved-*.cdx.json`과 `receipt-*.json`이 필요하다. 경로가 없는 `parity.json`만으로는 실행할 수 없다.

```bash
ROOT=build/verification/run-yp_e9vyw
jdk8=$(python3 -m tools.jdks --home 8) &&
jdk17=$(python3 -m tools.jdks --home 17) &&
python3 -m tools.jdk_vendors --parity "$ROOT" \
  --home "$jdk8" --home "$PWD/build/phase7/corretto8/Contents/Home" \
  --home "$jdk17" --home "$PWD/build/phase7/corretto17/Contents/Home"
```

발견한 기본 JDK가 이미 Corretto라면 첫 번째 홈을 다른 공급자의 절대 경로로 바꾼다. `--parity`는 Maven·Gradle을 호출하거나 다운로드하지 않는다. `--offline`과 `--repository`는 [기존 Maven 실행](vendors.md) 전용이다. 임시 JAR·클래스와 시험 홈은 `build/phase10/28/` 아래에 만들고 실행 후 지운다. 기존 보고서와 캐시는 수정하지 않는다.

## 판정과 한계

1. [빌드 영수증](../artifacts/integrity.md)을 먼저 확인한다. 기준 클래스 경로에서 격리한 JAR의 좌표·버전·SHA-256이 해당 계열의 검증 SBOM과 일치하고 지정한 Servlet API가 있어야 한다. 이 검사는 [Maven·Gradle 전체 대조](parity.md)를 다시 실행하지 않는다.
2. 각 홈의 `javac -encoding UTF-8 -proc:none`으로 새로 컴파일하고 같은 홈의 `java`로 JUnit 4 `JUnitCore`를 실행한다. 실제 시험 JVM의 공급자·버전·VM·홈을 시작 전 관측값과 대조한다. `EGOV_TEST_RUNTIME`의 계열·버전, 소스의 `@Test` 수, JUnit 진행 표시와 성공 집계도 확인한다.
3. 시험이 통과해도 `FrameworkTest`와 내부 클래스 `ApplicationForm`, `Visit`의 파일 목록이나 SHA-256이 다르면 종료 코드 1과 차이가 난 이름을 출력한다. 두 계열 모두 일치해야 종료 코드 0이다.

시험 범위는 Spring 모듈 로딩과 Servlet 네임스페이스, 신청서 바인딩·메시지·객체 분리·로케일 처리다. 이번 28회는 같은 7개 시험의 반복이며 [기존 Maven 공통 시험 27개](vendors.md)를 전부 재실행한 수치가 아니다. 실행환경 전체 JAR의 재현성, 공식 지원 여부나 배포 승인 근거로 확대하지 않는다. **배포 보류(HOLD)는 유지한다.**
