# Maven·JDK 조합별 기본 JAR 비교

2026-12-29 KST · [4.3.2](../verification/runtime/line43.md)와 [5.1.0 Beta-2](../verification/runtime/line51.md)의 기존 산출물만 읽었다. 새 빌드나 시험 실행이 아니다.

| 작업 트리 | 계열 | 비교에서 빠진 모듈 | Build-Jdk-Spec | Maven | JAR 플러그인 | 로그 |
| --- | --- | --- | --- | --- | --- | --- |
| `source43` | 4.3.2 | MVC 실패 | 1.8 | 3.9.16 | 3.5.0 | `source43.log` |
| `control43` | 4.3.2 | validation 제외 | 1.8 | 3.9.16 | 3.5.0 | `control43.log` |
| `javac17-43` | 4.3.2 | validation 제외 | 17 | 3.9.16 | 3.5.0 | `maven3916-jdk17.log` |
| `jdk17-43` | 4.3.2 | validation 제외 | 17 | 3.9.12 | 3.4.1 | `jdk17-43.log` |
| `source51` | 5.1.0-Beta-2 | 없음 | 17 | 3.9.16 | 3.5.0 | `source51.log` |
| `jdk17-51` | 5.1.0-Beta-2 | 없음 | 17 | 3.9.12 | 3.4.1 | `jdk17-51.log` |

Maven 본체 버전은 [실행 기록](jar-comparison.md)의 조건이다. 로그의 JAR 플러그인 버전과 생성 경로, 매니페스트의 `Created-By`·`Build-Jdk-Spec`을 대조했다. `javac17-43.log`는 webservice 의존성 해석에 실패한 앞선 실행이므로 합산하지 않았다.

## 같은 좌표의 차이

위 여섯 행의 기준은 센터이고 아래 세 행은 빌드끼리 직접 비교한다. 클래스 모듈은 양쪽 모두 클래스가 없는 JPA·MongoDB를 분모에서 뺀 경로·바이트 일치 수다. 클래스 파일은 같은 경로의 일치·변경과 한쪽에만 있는 경로를 구분했다. 매니페스트와 전체 JAR은 각각 SHA-256 일치 수이며, 주 속성별 차이는 추가·삭제도 포함한다.

| 기준 → 대상 | JAR 쌍 | 클래스 모듈 | 파일 일치 | 파일 변경 | 기준만/대상만 | 매니페스트 | 전체 JAR | 주 속성 차이(쌍) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 센터 → `source43` | 27 | 0/25 | 3 | 457 | 418/0 | 0 | 0 | `build-jdk-spec` 27, `created-by` 27, `java-version` 26 |
| 센터 → `control43` | 27 | 0/25 | 3 | 486 | 0/0 | 0 | 0 | `build-jdk-spec` 27, `created-by` 27, `java-version` 27 |
| 센터 → `javac17-43` | 27 | 25/25 | 489 | 0 | 0/0 | 0 | 0 | `created-by` 27, `java-version` 27 |
| 센터 → `jdk17-43` | 27 | 25/25 | 489 | 0 | 0/0 | 27 | 0 | 없음 |
| 센터 → `source51` | 31 | 31/31 | 661 | 0 | 0/0 | 0 | 0 | `created-by` 31, `java-version` 31 |
| 센터 → `jdk17-51` | 31 | 31/31 | 661 | 0 | 0/0 | 31 | 0 | 없음 |
| `control43` → `javac17-43` | 27 | 0/25 | 3 | 486 | 0/0 | 0 | 0 | `build-jdk-spec` 27 |
| `javac17-43` → `jdk17-43` | 27 | 25/25 | 489 | 0 | 0/0 | 0 | 0 | `created-by` 27, `java-version` 27 |
| `source51` → `jdk17-51` | 31 | 31/31 | 661 | 0 | 0/0 | 0 | 0 | `created-by` 31, `java-version` 31 |

4.3 원본은 MVC 대신 로컬 validation이 들어간다. 센터 validation을 입력으로 쓴 세 대조군과 JAR 수가 같아도 같은 집합이 아니다. 4.3의 컴파일 대상은 Java 8, 5.1은 17이다. JDK 전환 때 의존성 해석도 달라질 수 있고, Maven 전환 때 기본 JAR 플러그인도 바뀌었다. 컴파일러나 Maven 하나의 효과로 단정하거나 센터 도구 버전을 역산할 수 없다. [ZIP 시각·권한 차이](jar-comparison.md)와 전체 파일 일치는 별개다.

## 다시 집계하기

```sh
python3 -m tools.build_matrix --input build/phase7
```

위 트리와 로그, `center` 캐시가 필요하다. [루트 POM 해시](releases.csv)와 계열 내 모듈별 POM 해시, [센터 원장](build-inputs.json)의 크기·SHA-256을 검사한다. 로그와 파일 이름의 대응만으로 작업 트리 전체나 생성 이력이 증명되지는 않는다.
