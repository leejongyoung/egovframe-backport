# 기준 JDK별 두 배포판에서 공통 시험 비교

2026-12-29 기준으로 [JDK 표](jdks.csv)의 `baseline` 행마다 [공통 회귀 시험](README.md)을 Maven으로 두 번 실행한다. 비교 단위는 **같은 계열·같은 Java 주 버전**이다. JDK 17에서 `line43`을 실행하는 조합과 JDK 21·25는 [별도 탐색](jdks.md) 대상이다.

| 프로필 | 실행환경 | 시험 JDK | 로컬 입력 예시 |
| --- | --- | ---: | --- |
| `line43` | 4.3.2 | 8 | [Zulu](https://www.azul.com/downloads/) · [Corretto 8](https://docs.aws.amazon.com/corretto/latest/corretto-8-ug/what-is-corretto-8.html) |
| `line51` | 5.1.0-Beta-2 | 17 | [Temurin](https://adoptium.net/temurin/releases/?version=17) · [Corretto 17](https://docs.aws.amazon.com/corretto/latest/corretto-17-ug/what-is-corretto-17.html) |

## 실행

저장소 루트에서 Python 3.12 이상과 Maven 3.9.16을 사용한다. 아래는 첫 번째로 발견되는 JDK가 각각 Zulu와 Temurin이고 두 Corretto도 이미 풀려 있는 macOS 예다. 다른 설치라면 각 `--home`을 신뢰하는 `JAVA_HOME` 절대 경로로 바꾼다. 경로 끝은 `bin/java`가 아니라 그 `bin`의 상위 디렉터리다.

```bash
jdk8=$(python3 -m tools.jdks --home 8) &&
jdk17=$(python3 -m tools.jdks --home 17) &&
python3 -m tools.jdk_vendors \
  --home "$jdk8" --home "$PWD/build/phase7/corretto8/Contents/Home" \
  --home "$jdk17" --home "$PWD/build/phase7/corretto17/Contents/Home" \
  --offline
```

- JDK는 설치하거나 내려받지 않는다. `--offline`은 Maven에도 네트워크를 쓰지 않도록 한다. 기본 로컬 저장소 대신 준비된 전용 캐시를 쓰려면 `--repository /절대/경로`를 추가한다. 빈 사용자·전역 설정에서 플러그인과 의존성을 찾을 수 있어야 한다. 네트워크 사용을 허용할 때만 `--offline`을 빼면 [Maven Central](https://repo.maven.apache.org/maven2/)과 [센터 저장소](https://maven.egovframe.go.kr/maven/)에서 필요한 파일을 받을 수 있다.
- 지정한 `bin/java -XshowSettings:properties -version`과 `bin/javac -version`으로 주 버전을 확인한다. `java.home`은 지정한 홈과 같아야 하며 JDK 8은 그 아래 `jre`도 허용한다. 주 버전마다 `java.vendor`가 서로 다른 두 설치가 필요하다. 같은 공급자의 경로 별칭이나 패치판 두 개는 비교하지 않는다. `tools.jdks --home`이 이미 Corretto를 선택했다면 다른 공급자의 경로를 직접 지정한다.
- 매 호출마다 `build/phase7/23/run-*/`를 새로 만든다. `line43-1`, `line43-2`, `line51-1`, `line51-2`는 주 버전 안에서 입력한 순서다. 각 디렉터리에 [POM](pom.xml)과 `src`만 복사해 해당 JDK로 `mvn -V -P프로필 test`를 실행한다. 원본 `verification/target`을 읽거나 지우지 않는다. 조합별 `maven.log`와 `target/surefire-reports/TEST-*.xml`에는 로컬 경로 등이 있으므로 게시하지 않는다.

## macOS arm64 실측 · 2026-12-29

Maven 3.9.16 오프라인 실행에서 4.3.2는 Zulu와 Corretto 8u514-b01, 5.1.0-Beta-2는 Temurin 17.0.21.1+2와 Corretto 17.0.21.1+2-LTS로 확인했다. 네 조합에서 같은 공통 시험 27개씩 통과했다. 실패·오류·생략은 없었다. 총 108회 실행이며 108개 서로 다른 시험을 뜻하지 않는다.

다른 공급자와 대조하기 위해 시스템에 설치하지 않고 별도 디렉터리에 푼 Amazon JDK는 아래와 같다. 내려받을 때 공급자가 게시한 SHA-256과 일치했다.

| macOS arm64 배포 파일 | SHA-256 |
| --- | --- |
| [Corretto 8.514.01.1](https://corretto.aws/downloads/resources/8.514.01.1/amazon-corretto-8.514.01.1-macosx-aarch64.tar.gz) | `29e7f27d601f202410b4f421155206c1cd52adb0c94513785a70ddc942b251e1` |
| [Corretto 17.0.21.1.2](https://corretto.aws/downloads/resources/17.0.21.1.2/amazon-corretto-17.0.21.1.2-macosx-aarch64.tar.gz) | `111f743800958e4b013f46a53c7f86dd43a0815a0ca8407a52ed699d2d855b60` |

## 결과 판독

출력된 실행 디렉터리의 `summary.md`에서 공급자, Java·런타임 버전, VM 공급자·이름·버전 및 시험 집계를 확인한다. 표의 JVM 값은 실행 전 지정한 `java`에서 읽은 값이다. 각 조합에서 **모든 클래스의 Surefire XML**에 그 값과 `java.home`이 각각 한 번씩 똑같이 나와야 시험 JVM으로 인정한다. Maven 시작 JVM은 `maven.log` 첫 부분에서 별도로 확인할 수 있다.

종료 코드 0은 두 쌍 모두 Maven이 성공하고, [공통 판정 기준](matrix.md)에 따라 실행환경·주 버전·필수 클래스·XML 집계가 맞으며, 각 쌍의 클래스와 메서드 집합이 같고 실패·오류·건너뜀이 없다는 뜻이다. 같은 개수여도 다른 메서드로 대체하면 누락·추가 이름을 표시한다. Maven이 중단되어 보고서가 없으면 시험 실패와 구별해 로그에서 먼저 원인을 찾는다. 입력 확인 단계에서 중단되면 표는 생성되지 않는다.

배포판 사이에 패치나 빌드 번호가 달라도 각자 지정한 JVM과 일치하면 비교한다. 따라서 차이를 공급자 하나의 영향으로 단정할 수 없다. 이 시험은 성능 측정이나 배포판 공식 지원 판정이 아니다.
