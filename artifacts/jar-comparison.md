# 공식 JAR과 재빌드 JAR 대조

2026-12-29 기준. **파일 전체가 같은지**, **같은 경로의 클래스·리소스 바이트가 같은지**, **빌드 정보·서명 파일·ZIP 포장이 어떻게 다른지**를 나누어 확인한다. 원본 JAR을 고치거나 풀어 쓰지 않는다. Maven·Java 실행, 디스어셈블, 네트워크 요청은 없다.

## 2026-12-29 · 같은 소스에서 도구 조합 바꾸기

센터 기본 JAR의 매니페스트에는 `Build-Jdk-Spec: 17`과 `Created-By: Maven JAR Plugin 3.4.1`이 있었다. 먼저 기준 JDK와 Maven 3.9.16(기본 JAR 플러그인 3.5.0)으로 빌드한 뒤 JDK와 Maven을 순서대로 변경했다. 공급자의 Maven 버전을 알아낸 것은 아니다.

| 비교군 | JDK | Maven | JAR 대조 | 클래스 경로·바이트 일치 | 리소스 일치 | 메타데이터 일치 | 전체 SHA-256 일치 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 Git 원본 · MVC 미생성 | Zulu 8 | 3.9.16 | 27 | 0/25 | 24 | 0 | 0 |
| 4.3.2 센터 validation | Zulu 8 | 3.9.16 | 27 | 0/25 | 24 | 0 | 0 |
| 4.3.2 센터 validation | Temurin 17 | 3.9.16 | 27 | 25/25 | 24 | 0 | 0 |
| 4.3.2 센터 validation | Temurin 17 | 3.9.12 | 27 | 25/25 | 24 | 27 | 0 |
| 5.1.0 Beta-2 | Temurin 17 | 3.9.16 | 31 | 31/31 | 31 | 0 | 0 |
| 5.1.0 Beta-2 | Temurin 17 | 3.9.12 | 31 | 31/31 | 31 | 31 | 0 |

- **분모:** 4.3.2는 JPA·MongoDB 메타데이터 전용 JAR 두 개를 클래스 비교에서 제외했다. 첫 행은 클래스가 없는 로컬 validation을 센터의 418개 클래스와 대조한 불일치를 포함한다. 이후 세 행에는 validation **대신 MVC**가 있다. 서로 다른 실행의 성공을 합쳐 28개를 재현한 것으로 세지 않는다.
- **JDK:** 4.3.2 대조군은 Maven 3.9.16을 유지하고 JDK를 바꾸자 클래스가 있는 25개 모듈의 489개 클래스가 모두 일치했다. 5.1은 31개 모듈의 661개가 일치했다. 4.3.2의 컴파일 대상은 여전히 Java 8이다. JDK별로 의존성 선택도 달라질 수 있어 컴파일러만 원인으로 단정하지 않는다. 실제로 JDK 8 캐시만으로는 17에서 선택한 XML Web Services 등의 의존성을 오프라인으로 해석할 수 없었다.
- **패키징:** 두 태그에 Temurin 17과 Maven 3.9.12를 쓴 대조군은 매니페스트와 Maven 메타데이터가 일치했다. 4.3.2에서만 세 모듈의 [구버전 XSD 아홉 개](source-comparison.md)가 재빌드 JAR에 더 있었다. 5.1의 모든 비압축 파일은 경로와 바이트가 같았다. 하지만 모든 JAR에서 ZIP 시각·외부 속성 차이가 관측됐다. 서명 검증이나 JAR 전체 재현 성공을 의미하지 않는다.

### 대조군 다시 만들기

[4.3.2 절차 B](../verification/runtime/line43.md)와 [5.1 절차](../verification/runtime/line51.md)를 각 조합마다 새 Git 아카이브와 독립된 Maven 캐시에서 실행한다. macOS arm64에서 Temurin 17.0.21.1을 썼다. 두 계열 모두 `JAVA_HOME` 및 `PATH`를 같은 17로 지정한다. 4.3.2는 먼저 Maven 3.9.16 그대로, 그다음 두 계열 모두 [Maven 3.9.12](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.12/apache-maven-3.9.12-bin.tar.gz)의 [SHA-512](build-inputs.json)를 확인해 해당 `bin/mvn`을 사용한다. 목표·테스트 생략 옵션·POM은 바꾸지 않는다. `install`하지 않는다.

아래 경로는 마지막 조합의 독립 루트 예시다. [기준 빌드의 보고서](rebuild-report.md)와 분리한다.

```sh
python3 -m tools.rebuild_report \
  --line43 build/phase7/jdk17-43 --line51 build/phase7/jdk17-51 \
  --repository build/phase7/center --output build/phase7/matched-reproducibility.md
```

## 실행

저장소 루트에서 Python 3.12로 실행한다. 예시는 [센터 0.9 기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) 사본과 [동일 모듈의 로컬 빌드](validation-inputs.md)를 비교한다. 센터 JAR을 소비한 다른 모듈의 빌드는 0.9 재빌드에 해당하지 않는다.

```sh
python3 -m tools.jar_compare \
  --official build/phase7/center/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar \
  --rebuilt build/phase7/source43/Presentation/spring-modules-validation/target/spring-modules-validation-0.9.jar \
  --output build/phase7/14/validation.json
python3 -m unittest discover -s tests -p 'test_jar_compare.py'
```

`--official`은 비교 방향이지 출처 인증이 아니다. 같은 좌표·버전·분류자의 파일을 지정하고, `official.bytes`와 `official.sha256`을 [공식 URL별 관측값](build-inputs.json)의 해당 행과 먼저 대조한다. 다르면 재빌드 결과로 집계하지 않는다. 재빌드에 사용한 소스 개정판·JDK·빌드 명령·입력 변경 여부는 별도로 기록한다.

`tools.jar_compare.compare(official: Path, rebuilt: Path)`가 반환하는 사전과 결과 JSON의 내용은 같다. 차이가 있어도 비교를 마치면 종료값 **0**, 인자·입력·출력 오류는 **2**다. 지정한 별도 `.json` 파일은 성공할 때만 교체한다. 실패 시 남아 있는 이전 결과를 새 결과로 쓰지 않는다.

## 결과 해석

`official`·`rebuilt`에는 파일 전체의 `bytes`, `sha256`과 다음 네 종류의 파일 수가 있다. `identical`은 ZIP 포장까지 포함한 전체 SHA-256 일치다. 나머지는 **경로 집합과 경로별 비압축 SHA-256**을 비교한다. 줄바꿈·공백·타임스탬프 문자열을 제거하지 않는다.

| 종류 | 일치 필드 | 범위 |
|---|---|---|
| `classes` | `classes_equal` | `.class` 전체. `module-info.class`, 내부 클래스, `META-INF/versions/` 아래 버전별 클래스도 다른 경로로 센다. |
| `metadata` | `metadata_equal` | `META-INF/MANIFEST.MF` 전체, `META-INF/maven/<그룹>/<모듈>/pom.xml`과 `pom.properties`, `META-INF/build-info.properties` |
| `signatures` | `signatures_equal` | `META-INF/` 바로 아래의 `*.SF`, `*.RSA`, `*.DSA`, `*.EC`, `SIG-*`. [JAR 명세](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html#signed-jar-file)의 서명 관련 파일 중 매니페스트는 위 메타데이터로만 센다. |
| `resources` | `resources_equal` | 나머지 파일 전부. 서비스 등록, XML·TLD, 고지·라이선스, 중첩 JAR 등도 포함하며 중첩 파일 내부는 열지 않는다. |

- `differences.<종류>.official_only`는 재빌드에서 빠진 경로, `rebuilt_only`는 추가 경로다. `changed`는 같은 경로에서 내용이 달라진 파일의 양쪽 SHA-256이다. 예를 들어 `org/springmodules/validation/commons/FieldChecks.class`가 `classes.official_only`에 있으면 Maven이 JAR 생성에 성공해도 해당 클래스는 재현되지 않았다.
- `classes_equal=true`라도 양쪽 클래스가 모두 0개면 **`bytecode_match=false`**다. 4.3.2 [data.jpa](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.data.jpa/4.3.2/org.egovframe.rte.psl.data.jpa-4.3.2.jar)와 [data.mongodb](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.data.mongodb/4.3.2/org.egovframe.rte.psl.data.mongodb-4.3.2.jar)의 기본 JAR은 매니페스트와 Maven 파일 2개뿐이다. 두 쌍 모두 JAR 비교 건수에는 포함하되 클래스 재현 건수에는 포함하지 않는다. 서명 파일도 양쪽 모두 없으면 `signatures_equal=true`다. 이 값은 서명 유무·유효성이나 배포자 신원을 증명하지 않는다.
- `manifest_main_changes`는 매니페스트 주 섹션에서 줄 이음을 복원하고 대소문자를 구분하지 않고 대조한 속성명만 표시한다. 빌드 사용자·호스트 같은 값은 싣지 않는다. 이 목록이 비어도 줄바꿈·순서·개별 항목 섹션 때문에 `metadata_equal=false`일 수 있다. `Class-Path`, `Multi-Release` 같은 속성이 달라지면 클래스가 같아도 로딩 결과가 달라질 수 있다.
- 네 종류가 모두 같고 `identical=false`라면 ZIP 포장을 확인한다. `zip`에는 양쪽에 공통인 항목의 중앙 디렉터리·로컬 헤더 순서 변화, 한쪽에만 있는 디렉터리, 전체 주석 변화가 있다. `changed_counts`는 시각, 압축 방식·압축 크기, 플래그, 생성 OS, 속성, 추가 필드, 항목 주석이 다른 공통 항목 수다. 이 수들은 겹칠 수 있고 내용 차이로도 압축 크기가 달라진다. 압축 스트림이나 로컬 헤더의 모든 바이트 차이를 설명하는 목록은 아니다.

## 입력 한계

일반 파일만 받는다. JAR 한 개당 최대 64 MiB, 디렉터리 포함 16,384항목, 비압축 합계 256 MiB, 개별 항목 32 MiB, 매니페스트 1 MiB다. 비압축 또는 DEFLATE만 지원한다. 빈 ZIP, 디렉터리뿐인 ZIP, 빈 클래스, 중복 경로·중복 매니페스트, 절대·상위 이동 경로, 심볼릭 링크 항목, 암호화 항목, 읽는 중 CRC 오류가 난 파일은 비교하지 않는다. 경로 자체는 보고서에 나오므로 외부 공유 전 검토한다. 클래스 형식·API·실행 동작, 소스 동일성, 재배포 가능 여부는 이 비교만으로 판정할 수 없다.
