# Gradle 소비자 검증 환경 복원

**비공식 검증용 · 배포 금지** — 기존 [공통 회귀 시험](../README.md)의 두 소비자만 새 작업 공간에서 실행한다. 전자정부 표준프레임워크 실행환경 원본을 Gradle로 빌드하거나 Maven 빌드를 대체하는 절차가 아니다. 결과는 배포 승인이나 기존 보류(HOLD) 해제 근거가 아니다.

| 프로필 | 실행환경 | Gradle / 빌드 JDK | 컴파일 목표 / 시험 JVM | Servlet API |
| --- | --- | --- | --- | --- |
| `line43` | 4.3.2 | 9.9.4 / 17 | 8 / 8 | `javax.servlet:javax.servlet-api:4.0.1` |
| `line51` | 5.1.0-Beta-2 | 9.9.4 / 17 | 17 / 17 | `jakarta.servlet:jakarta.servlet-api:6.0.0` |

## 실행

저장소 루트에서 Linux 또는 macOS, Python 3.12 이상, JDK 8·17(`java`, `javac` 모두), Gradle 9.9.4를 사용한다. [JDK 표](../jdks.csv)의 기준 JVM을 Gradle 시험 실행기로 선택하는 **별도 조합**이다. JDK를 찾지 못하면 `JAVA_8_HOME`, `JAVA_17_HOME`에 각각 설치 경로를 지정한다. Maven 실행 파일이나 래퍼는 필요 없다.

```sh
python3 -B -m tools.jdks --require 8 17
```

`PATH`에 신뢰할 수 있는 Gradle 9.9.4가 없으면 다음처럼 [공식 배포본](https://services.gradle.org/distributions/gradle-9.9.4-bin.zip)을 내려받아 [공식 SHA-256](https://downloads.gradle.org/distributions/gradle-9.9.4-bin.zip.sha256)과 대조한 뒤 **현재 셸에서만** 경로를 설정한다. 기존 설치를 선택하면 설치 파일의 출처와 `init.d`는 별도 확인한다. 실행기는 실제 빌드 프로세스의 Gradle 버전과 JDK 주 버전을 검사하며 설치본 자체를 인증하지는 않는다.

```sh
mkdir -p build/phase10/26 &&
dist=$(mktemp -d "$PWD/build/phase10/26/dist-XXXXXXXX") &&
curl --proto '=https' --proto-redir '=https' -fLsS https://services.gradle.org/distributions/gradle-9.9.4-bin.zip -o "$dist/gradle.zip" &&
(cd "$dist" && printf '%s  gradle.zip\n' b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b | shasum -a 256 -c - && unzip -q gradle.zip) &&
export PATH="$dist/gradle-9.9.4/bin:$PATH"
```

다음 중 **하나**를 실행한다. 두 계열을 모두 검사하며 첫 실패에서 중단한다.

```sh
# 기존 공통 검증에서 두 계열이 해석된 캐시로 네트워크 없이 실행
python3 -B -m verification.gradle.run --offline-cache build/verification/gradle/caches

# 또는 최초 준비: 빈 캐시에서 공개 의존성 해석
python3 -B -m verification.gradle.run --online
```

오프라인 입력은 쓰기 작업이 끝난 Gradle 9.9.4의 `modules-2` **상위 디렉터리**다. 해당 하위 캐시만 복사하고 잠금 파일과 `gc.properties`는 제외한다. 누락 시 `--offline`으로 실패하며 원격으로 전환하지 않는다. 온라인 모드는 [기존 빌드](../build.gradle)에 지정된 [센터 저장소](https://maven.egovframe.go.kr/maven/)와 [Maven Central](https://repo.maven.apache.org/maven2/)을 사용한다. 완료 후 출력된 실행 디렉터리 아래 `gradle-home/caches`를 다음 오프라인 입력으로 쓸 수 있다.

## 판정과 보관

- 실행마다 `build/phase10/26/run-…/` 아래에 홈, 임시 폴더와 `GRADLE_USER_HOME`을 새로 만든다. `line43/`, `line51/`에는 공통 `src`, `build.gradle`, `settings.gradle`, `pom.xml`만 복사해 `clean test exportClasspath`를 실행한다. 개인 Gradle 설정, Maven 로컬 저장소, 자동 JDK 설치와 빌드 캐시는 사용하지 않는다. 이는 경로·설정 격리이지 OS 샌드박스가 아니다.
- Gradle은 계열별 `gradle/verification-metadata.xml`로 POM과 JAR을 엄격하게 검사한다. `-egov.2`의 버전과 SHA-256은 [관리 좌표](../../artifacts/coordinates.csv), [POM](../../artifacts/poms.csv), [JAR](../../artifacts/checksums.csv)에서 가져온다. [central.csv](central.csv)는 2026-12-29 기존 [공통 시험 대조](../parity.md)의 로컬 Gradle 캐시에서 확인한 나머지 파일의 SHA-256이다. `both`는 두 계열 공통, JAR 열이 비어 있으면 상위 POM 또는 BOM 전용이다. 서명 검증은 아니다.
- 각 `build/test-classpath.txt`의 JAR 전체를 좌표와 SHA-256으로 다시 대조한다. 일부가 사라져도 실패한다. `build/test-results/test/`에서 필수 클래스, 실패·오류·건너뜀, `EGOV_TEST_RUNTIME`의 계열과 실제 JVM을 검사하고 두 계열의 시험 이름도 비교한다. **종료 코드 0**과 마지막 `두 계열 Gradle 소비자 검증 통과`가 모두 필요하다. Gradle 작업 하나의 성공만으로 판정하지 않는다.
- JDK의 배포사와 패치 버전은 고정하지 않는다. 실제 버전은 실행 출력에서 확인한다. 캐시·배포 파일·절대 경로·원시 로그는 로컬에만 둔다. 해시 불일치는 자동 갱신하지 말고 출처와 기준 파일을 대조한다.

공식 자료(2026-12-29 확인): [Java 호환 범위](https://docs.gradle.org/9.9.4/userguide/compatibility.html), [의존성 캐시 복사와 오프라인 모드](https://docs.gradle.org/9.9.4/userguide/dependency_caching.html), [의존성 검증](https://docs.gradle.org/9.9.4/userguide/dependency_verification.html).
