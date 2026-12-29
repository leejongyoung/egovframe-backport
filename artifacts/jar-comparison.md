# 공식 JAR과 재빌드 JAR 대조

2026-12-30 기준. **파일 전체가 같은지**, **같은 경로의 클래스·리소스 바이트가 같은지**, **빌드 정보·서명 파일·ZIP 포장이 어떻게 다른지**를 나누어 확인한다. 원본 JAR을 고치거나 풀어 쓰지 않는다. Maven·Java 실행, 디스어셈블, 네트워크 요청은 없다.

## 16차 · 원본 재현 최종 판정

**보관한 원본 A·B 모두 센터 파일과 같은 좌표는 0/59개다.** 4.3.2는 로컬 전체 반복도 실패했고, Beta-2는 로컬에서 반복됐지만 센터 배포본은 재현하지 못했다. 두 계열과 `egov.3`은 **HOLD**다. 이는 아래 조건에서의 관측이며 다른 조건에서도 재현이 불가능하다는 뜻은 아니다.

| [원본 두 벌](reproducibility.md) | Maven 종료 A/B | A↔B 일치/대상 | A↔센터 일치/생성 | B↔센터 일치/생성 | A·B 모두 센터 일치/대상 |
|---|---:|---:|---:|---:|---:|
| 4.3.2 · macOS arm64 `clean package` | 1/1 | 27/28 | 0/27 | 0/27 | 0/28 |
| Beta-2 · Linux arm64 `clean verify` | 0/0 | 31/31 | 0/31 | 0/31 | 0/31 |

분모는 루트를 포함한 프로젝트 31개·34개에서 각각 POM 전용 3개만 뺀 **기본 JAR 좌표**다. 4.3.2의 validation 0.9와 클래스 없는 JPA·MongoDB도 포함한다. 두 실행 모두 종료 0이고 모든 좌표에서 A·B·센터의 원시 파일 전체 SHA-256이 같아야 해당 계열을 재현으로 판정한다. 센터 대조 전 캐시 크기와 해시도 원장으로 확인한다. 누락은 비교 불가이며 불일치나 일치로 세지 않는다.

- **4.3.2:** [MVC](reproduction43.md)는 두 번 모두 `FieldChecks`를 찾지 못해 미생성이다. 생성된 27개 중 [validation](validation-inputs.md)은 센터의 클래스 418개가 없어 원본 소스·생성 입력 확인이 먼저다. 다른 24개는 클래스가 달라 공급자의 JDK·컴파일 옵션과 의존성 확인이 필요하다. 이 중 3개는 XSD도 총 9개 더 있다. 나머지 2개는 양쪽 클래스가 없다. 27개 모두 매니페스트가 달랐다.
- **Beta-2:** 31개의 클래스 661개와 리소스는 같지만 모든 매니페스트가 달라 공급자의 JAR 플러그인 설정과 ZIP 조립 조건을 확인해야 한다. Linux의 `normalized`는 **빌드 전** 복사 권한 통일이다. 별도 컴파일·재포장, validation 보충본, ZIP 사후 정규화 결과는 원본 대조에 더하지 않는다.

기존 [후보 검토용 JSON](../contribution/candidate.md)을 실물과 다시 대조하고, 새 폴더에 59개 좌표의 **A↔B, A↔센터, B↔센터, 다음 확인 사항**을 쓴다. 새 빌드나 네트워크 요청은 없다.

```sh
mkdir -p build/phase16/08
out=$(mktemp -d build/phase16/08/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.rebuild_report --original-pair \
  --line43 build/phase14/14/run-aO1KCGvR/original --line51 build/phase9/12/line51-normalized \
  --repository build/phase7/center --verify build/phase15/14/run-WGx71pWu/rebuild.json \
  --output "$out/verdict.md" --strict
```

`--strict` 종료 0은 두 계열 모두 원본 재현 충족, **1은 재현 미충족**, 2는 입력·대조 오류다. `--strict` 없이 종료 0은 대조 완료일 뿐이다. `--verify` 대신 `--json-output "$out/rebuild.json"`으로 같은 형식의 JSON을 만들 수도 있다. `--original-pair`의 출력은 `build/` 아래 새 파일만 허용한다. 보관본 대조는 시험 통과·공급자의 실제 절차·서명·배포 승인을 입증하지 않는다.

## 14차 · macOS와 Linux에서 각각 두 번 만든 기본 JAR

**4.3.2는 네 실행에서 28개 중 같은 27개만 생성됐다. Beta-2는 31개 모두 네 파일의 SHA-256이 같았다. 센터와 일치한 기본 JAR은 두 계열 모두 0개다.** 원본 전체 빌드의 반복 여부와 센터 재현을 분리한다. 두 계열과 `egov.3`는 **HOLD**다.

아래는 보관된 macOS arm64 [원본 반복](../verification/runtime/repeat.md)과 Linux arm64 [컨테이너 반복](../verification/runtime/container/README.md)의 실물 대조다. 같은 좌표의 macOS a·b, Linux a·b **네 파일이 모두 있어야** 네 벌 일치로 센다. 분모는 POM 전용을 뺀 기본 JAR 대상 전체다. 각 OS의 a ↔ b는 해당 OS 안에서만 비교했다.

| 원본 전체 빌드 | macOS a ↔ b | Linux a ↔ b | 네 벌 일치 | 센터 일치 / 생성(각 실행) |
| --- | ---: | ---: | ---: | ---: |
| 4.3.2 · Linux 복사 시 권한 통일 | 27/28 | 27/28 | 27/28 | 0/27 |
| Beta-2 · Linux 복사 시 권한 통일 | 31/31 | 31/31 | 31/31 | 0/31 |
| 4.3.2 · 이전 Linux 입력 | 27/28 | 27/28 | 0/28 | 0/27 |
| Beta-2 · 이전 Linux 입력 | 31/31 | 31/31 | 0/31 | 0/31 |

- **4.3.2:** macOS는 [14차 원본](reproduction43.md), Linux는 9차 기록이다. 네 번 모두 MVC 미생성·종료 1이다. 해당 좌표는 비교 불가(`null`)다. 다른 27개 중 JPA·MongoDB·validation은 양쪽 클래스가 없어 바이트코드 일치는 24개다. validation을 보충한 파생본이나 센터 파일로 빈칸을 채우지 않았다.
- **Beta-2:** 양쪽 모두 9차 원본으로 네 실행이 성공했다. macOS는 두 계열 모두 `clean package`, Linux는 4.3.2 `clean package`, Beta-2 `clean verify`다. Maven 3.9.16·JAR Plugin 3.5.0, UTC·`2026-01-01T00:00:00Z`, 시험 생략 조건이다. JDK는 macOS 8u514·17.0.21.1, Linux 8u504·17.0.20.1로 다르다.
- **권한:** 이전 Linux 입력(`pinned`)과 macOS의 비압축 파일은 27쌍·31쌍 모두 같지만, 공통 ZIP 항목에서 Unix 권한이 각각 88개·78개 달랐다. `normalized`는 Linux 빌드 **전에** 복사한 파일·디렉터리의 권한을 맞춘 기록이다. [ZIP 사후 정규화](reproducibility.md) 결과가 아니다. 두 Linux 기록의 이미지와 소스 지문도 달라 권한만의 효과라고 단정하지 않는다. 두 행은 같은 macOS 파일을 쓰므로 합산하지 않는다.

### Beta-2 · 별도 컴파일과 재포장은 왜 따로 보는가

[Linux 독립 컴파일](reproduction51.md)은 13차의 `clean compile` 후 `jar:jar` 두 번, **재포장**은 12차의 기존 `target/classes`로 `jar:jar`만 두 번이다. 둘 다 JAR Plugin 3.4.1·커밋 시각·마스크 `022`를 사용했다. 아래 수치는 a와 a, b와 b를 각각 대조한 결과로 두 방향의 수가 같다.

| 대조 | 전체 SHA-256 일치 | 비압축 파일 전부 일치 | 클래스 일치 |
| --- | ---: | ---: | ---: |
| macOS 전체 빌드 ↔ Linux 별도 컴파일 | 0/31 | 0/31 | 31/31 |
| Linux 별도 컴파일 ↔ Linux 재포장 | 31/31 | 31/31 | 31/31 |
| 센터 ↔ Linux 별도 컴파일 | 0/31 | 31/31 | 31/31 |
| 센터 ↔ Linux 재포장 | 0/31 | 31/31 | 31/31 |

macOS 전체 빌드와 Linux 별도 컴파일의 비압축 차이는 31개 모두 메타데이터에만 있었다. 중앙 시각도 1,270항목에서 달랐다. **출력 해시가 같아도 재포장을 독립 컴파일 한 번으로 더하지 않는다.** 컴파일 쪽은 두 컨테이너 ID, 목표, 같은 아카이브의 Java 파일 목록, 컴파일러의 입력·생성 기록과 JAR 내용을 다시 대조한다. 재포장은 포장 전용 로그를 확인하고 8차 원본 기본 JAR과 경로·매니페스트 외 파일 내용을 대조한다.

### 원본을 확인할 수 있는 범위

`conditions`의 `retained_inputs`는 보관된 입력의 범위다. 네 JAR의 일치와 입력 전체의 보존은 다르다.

- **macOS:** 두 계열의 `source.tar`를 태그별 고정 해시·커밋과 대조하고 a·b의 추출 파일을 각각 원본과 비교한다. 4.3.2는 각 1,416개, Beta-2는 각 1,655개다. 모듈 바로 아래의 `target`만 제외하고 추가·누락·내용·실행 권한 변경을 허용하지 않는다. 별도 Maven 저장소는 각각 3,140개·3,147개 파일의 경로와 해시로 초기 지문을 다시 계산했다. 사본 간 하드 링크나 심볼릭 링크, 빌드 대상 좌표가 들어 있는 캐시는 거부한다.
- **Linux:** 보관된 POM 각 31개·34개를 같은 Git 아카이브와 대조했다. [컨테이너](../verification/runtime/container/offline.sh)는 소스·저장소를 임시 공간에 각각 복사하고 그 지문을 남겼다. 전체 사본은 남지 않아 a·b와 영수증의 지문 일치만 확인할 수 있다. **Linux의 전체 소스 추출 상태와 캐시 사본 분리는 사후 확인 불가**다.
- **양쪽:** `clean` 대상 31개·34개와 기본 JAR 생성 로그의 전체 경로 27개·31개를 각 실행의 실제 모듈과 대조한다. macOS는 당시 절대 경로, Linux는 컨테이너의 `/tmp/source` 기준이다. `builds`에는 원본 로그 SHA-256과 JDK·Maven·컴파일러 및 JAR 플러그인 버전을 남긴다. Validation 클래스 보충본, 미지원 소스 아카이브·JAR 압축 방식은 비교 오류다. 보관본 대조는 빌드 당시의 모든 변경 이력이나 공급자의 조립 절차를 입증하지 않는다.

### 보관본으로 다시 비교

저장소 루트에서 아래 명령을 실행한다. [대조기](../tools/artifact_pairs.py)는 센터 원장, 양쪽 원본 실행의 기록·로그·보관 파일과 아래 두 대조군을 읽는다. 재포장 기준으로 `build/phase8/12/original.json`과 `build/phase8/05/source51`도 필요하다.

```sh
mkdir -p build/phase15/16
out=$(mktemp -d build/phase15/16/run-XXXXXXXX)
for mode in normalized pinned; do
  mise exec python@3.12.16 -- python -B -m tools.artifact_pairs \
    --mac43 build/phase14/14/run-aO1KCGvR/original --linux43 "build/phase9/12/line43-$mode" \
    --mac51 build/phase9/11/full51 --linux51 "build/phase9/12/line51-$mode" \
    --compile51 build/phase13/34/jar-oxpocctr --repack51 build/phase12/36/jar-pwhxzmuk \
    --repository build/phase7/center --output "$out/$mode.json" --strict || test "$?" -eq 1
  jq '.[] | {tag,summary}' "$out/$mode.json"
done
```

`modules`에는 좌표별 실제 파일 크기·SHA-256과 비교별 내용·포장 차이를 기록한다. `summary.comparisons`의 `compared`는 생성된 쌍만 센다. `full_pass`는 원본 네 실행이 전부 성공하고 모든 대상이 네 벌 일치해야 참이다. 보통 종료 0은 대조 완료, `--strict` 종료 1은 어느 한 계열이라도 이 기준 미달(실측 두 명령 모두 1), 종료 2는 입력·대조 오류다. 센터 대조와 별도 컴파일·재포장은 이 기준에 합산하지 않는다.

## 원본 빌드 58쌍 · 센터에 비해 빠진 파일과 추가된 파일

**센터 기본 JAR 59개 모두 원장과 일치했지만, 로컬에서 생성된 58개 중 전체 SHA-256 일치는 0개다.** 4.3.2는 이번 [원본 빌드](../verification/runtime/line43.md) 첫 회(JDK 8u514, Maven 3.9.16, 종료 1)의 27/28개, Beta-2는 [기존 보관 빌드](../verification/runtime/line51.md)(JDK 17, Maven 3.9.16)의 31/31개를 직접 대조했다. 새 Linux 빌드 두 회의 결과는 아니다. 4.3.2 `org.egovframe.rte.ptl.mvc` 한 개는 미생성이므로 아래 파일 수에는 넣지 않았다. 센터 원본 누락은 두 계열 모두 0개다.

| 계열 | 종류 | JAR 일치 / 다름 / 양쪽 비어 있음 | 파일 일치 | 같은 경로 변경 | 센터에만 있음(누락) | 재빌드에만 있음(추가) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 클래스 | 0 / 25 / 2 | 3 | 457 | 418 | 0 |
| 4.3.2 | 리소스 | 10 / 3 / 14 | 52 | 0 | 0 | 9 |
| 4.3.2 | 메타데이터 | 0 / 27 / 0 | 54 | 27 | 0 | 0 |
| Beta-2 | 클래스 | 31 / 0 / 0 | 661 | 0 | 0 | 0 |
| Beta-2 | 리소스 | 16 / 0 / 15 | 55 | 0 | 0 | 0 |
| Beta-2 | 메타데이터 | 0 / 31 / 0 | 62 | 31 | 0 | 0 |

- 4.3.2에서 일치한 클래스 파일 3개는 모듈 전체 일치가 아니다. 누락 418개는 모두 [validation 0.9](validation-inputs.md), 추가 9개는 `fdl.access`·`fdl.crypto`·`fdl.security`의 구버전 XSD 각 3개다.
- 두 계열에서 달라진 메타데이터 58개는 모두 매니페스트다. 서명 관련 파일은 58쌍 모두 양쪽에 없었다. 아래 과거 표의 리소스 일치는 양쪽이 빈 JAR까지 포함한다(10+14, 16+15). 이 대조로 전체 파일 일치 기준을 낮추지 않는다. 두 계열과 `egov.3`는 **HOLD**다.

```sh
mise exec python@3.12.16 -- python -B -m tools.rebuild_report \
  --line43 build/phase13/33/run-6smHz2cP/pair/a/source --line51 build/phase7/source51 \
  --repository build/phase7/center --output build/phase13/36/originals.md \
  --json-output build/phase13/36/originals.json
jq '.lines[] | {tag,summary,payloads}' build/phase13/36/originals.json
```

[모듈별 보고서](rebuild-report.md)의 `payloads.missing_targets`와 `missing_references`는 각각 로컬 미생성, 센터 미확인 좌표다. `payloads.kinds`는 대조한 쌍에서만 종류별로 집계한다. `matching_jars`에는 비어 있지 않고 전부 같은 쌍만, `empty_jars`에는 양쪽이 빈 쌍만 들어간다. 파일은 모듈별 경로로 세므로 일부만 같은 JAR에서도 일치 파일을 센다.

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

### 공통 ZIP 항목 집계

2026-12-29 · 센터의 [실행환경 비교용 원장](build-inputs.json)과 일치한 기본 JAR만 골라 `tools.jar_compare.compare`의 `zip.changed_counts`를 더했다. 시각·외부 속성·압축 데이터는 양쪽에서 **경로가 같은 항목** 기준이며 한 항목에 차이가 여러 개일 수 있다. 매니페스트는 JAR 단위다.

| 실행환경 · 로컬 조건 | JAR 쌍 | 공통 항목 | 시각 차이 | 외부 속성 차이 | 압축 데이터 차이 | 매니페스트 차이 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 · JDK 17, Maven 3.9.12 대조군 | 27 | 979 | 979 | 774 | 0 | 0 |
| 5.1 Beta-2 · JDK 17, Maven 3.9.12 | 31 | 1,270 | 1,270 | 1,115 | 0 | 0 |
| 5.1 Beta-2 · JDK 17, Maven 3.9.16 원본 시험 포함 | 31 | 1,270 | 1,270 | 1,115 | 31 | 31 |

3.9.12 조합의 공통 항목 2,249개는 압축 데이터가 같아도 시각은 모두 다르다. 3.9.16의 Beta-2는 압축 데이터가 다른 항목에 비압축 내용 차이도 있다. 세 조합 모두 압축 방식 차이와 같은 내용을 다르게 압축한 파일은 없었고 전체 JAR 해시는 한 쌍도 일치하지 않았다. 이 목록에 **없는 경로**나 센터의 실제 조립 절차는 이 집계만으로 설명할 수 없다.

[4.3.2 JDK 8 원본](../verification/runtime/line43.md)은 MVC가 빠지고 리소스만 있는 validation이 들어간 별도 27쌍이다. 대조군에서 validation이 빠지고 MVC가 포함되므로, 27이라는 개수만 보고 두 집합을 동일한 대상으로 비교하지 않는다.

### 5.1.0 Beta-2 · `fdl-string`의 포장 차이

[센터 기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-fdl-string/5.1.0/egovframe-rte-fdl-string-5.1.0.jar)은 [원장](build-inputs.json)의 35,474바이트·SHA-256과 일치했다. 같은 태그를 Temurin 17로 빌드한 두 결과 모두 클래스 13개가 일치했다. 아래 수는 센터와 다른 **항목 수**다. 공통 25항목은 파일 16개와 디렉터리 9개다.

| Maven | 시각(중앙/로컬) | 외부/내부 속성 | 압축 방식(중앙/로컬) | 압축 크기/바이트 | 매니페스트 주 속성 차이 | JAR 바이트 수 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 3.9.16 | 25/25 | 20/0 | 0/0 | 1/1 | `created-by`, `java-version` | 35,478 |
| 3.9.12 | 25/25 | 20/0 | 0/0 | 0/0 | 없음 | 35,474 |

3.9.16에서 압축 바이트가 달라진 유일한 항목은 비압축 내용도 다른 매니페스트다. 압축기 차이로 세지 않는다. 3.9.12에서는 매니페스트 전체·압축 데이터·항목 순서까지 같아도 JAR SHA-256은 `194a71eea980e934a019a53a69451a6900df871bf998ee1f464df765ab9f852f`로 센터와 달랐다. 두 빌드 모두 외부 속성의 Unix 권한 비트가 파일 14개에서 `0644 → 0600`, 파일 1개와 디렉터리 5개에서 `0755 → 0700`으로 달랐다. 센터의 빌드 환경이나 권한 설정 방법을 이 관측만으로 확정할 수 없다.

```sh
module=egovframe-rte-fdl-string
for tree in source51 jdk17-51; do
  python3 -m tools.jar_compare \
    --official "build/phase7/center/org/egovframe/rte/$module/5.1.0/$module-5.1.0.jar" \
    --rebuilt "build/phase7/$tree/Foundation/org.egovframe.rte.fdl.string/target/$module-5.1.0.jar" \
    --output "build/phase8/06/$tree.json"
done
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
- `manifest_sha256`은 Maven 파일을 제외한 매니페스트 자체의 비압축 해시다. 없는 쪽은 `null`, 양쪽 모두 없으면 `manifest_equal=true`다. `manifest_main_changes`는 주 섹션의 줄 이음을 복원하고 속성명을 대소문자 구분 없이 대조해 달라진 이름만 싣는다. 빌드 사용자·호스트 같은 값은 싣지 않는다. 목록이 비어도 줄바꿈·순서·개별 항목 섹션 때문에 `manifest_equal=false`일 수 있다. `Class-Path`, `Multi-Release` 같은 속성이 달라지면 클래스가 같아도 로딩 결과가 달라질 수 있다.

### ZIP 필드 읽기

`zip.common_entries`는 양쪽에 공통인 경로 수(디렉터리 포함)다. `changed_entries`는 경로별로 달라진 필드, `changed_counts`는 필드별 건수다. 같은 항목이 여러 번 집계될 수 있다. 한쪽에만 있는 디렉터리, 공통 항목의 중앙·로컬 순서 변화와 전체 주석 변화는 별도 표시한다.

- `date_time`과 `local_date_time`은 [중앙 디렉터리와 로컬 헤더](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)의 DOS 시각이다. 시간대를 추정하지 않는다. `extra`·`local_extra`는 확장 시각을 포함할 수 있는 추가 필드 전체를 비교한다. 생성 OS(`create_system`), 외부·내부 속성(`external_attr`, `internal_attr`), 플래그와 항목 주석은 중앙 디렉터리 기준이다.
- `compress_type`·`local_compress_type`은 압축 방식, `compress_size`는 압축 크기다. `compressed_bytes`는 로컬 파일명·추가 필드 뒤부터 중앙 디렉터리에 기록된 압축 크기만큼의 SHA-256을 대조한다. 헤더와 뒤따르는 데이터 기술자는 제외한다. 크기가 같아도 바이트는 다를 수 있다.
- `zip.recompressed`는 비압축 내용과 압축 방식이 같은데 압축 바이트가 다른 **파일** 경로다. 압축 수준·도구 버전을 판별하거나 모든 헤더 바이트의 차이를 설명하지는 않는다. 시각·속성을 고쳐 전체 해시를 맞추지 않는다.

## 입력 한계

일반 파일만 받는다. JAR 한 개당 최대 64 MiB, 디렉터리 포함 16,384항목, 비압축 합계 256 MiB, 개별 항목 32 MiB, 매니페스트 1 MiB다. 비압축 또는 DEFLATE만 지원한다. 빈 ZIP, 디렉터리뿐인 ZIP, 빈 클래스, 중복 경로·중복 매니페스트, 절대·상위 이동 경로, 심볼릭 링크 항목, 암호화 항목, 읽는 중 CRC 오류가 난 파일은 비교하지 않는다. 경로 자체는 보고서에 나오므로 외부 공유 전 검토한다. 클래스 형식·API·실행 동작, 소스 동일성, 재배포 가능 여부는 이 비교만으로 판정할 수 없다.
