# 센터와 재빌드 JAR의 ZIP 권한·경로·순서

## 16차 · 원시 바이트가 다른 이유

**센터와 macOS 원본 빌드를 비교할 수 있는 58쌍 모두 ZIP 안의 파일이 다르다.** 4.3.2의 MVC는 생성되지 않아 59개 대상 중 1개는 비교할 수 없다. 반대로 macOS와 Linux `pinned` 사이는 58쌍 모두 ZIP 포장만 다르다. 권한을 사후 통일한 결과나 같은 환경에서 반복 생성한 결과를 센터 원본 재현으로 세지 않는다. **HOLD**다.

아래 표는 두 계열을 합산했다. 별도 표시가 없으면 각 빌드의 a 회차다. 마지막 두 열은 해당 분류에 속한 JAR 쌍에서 **원시 바이트가 다른 위치 수**를 합한 값이다.

| 비교 | 원시 일치 | 포장만 다름 | 파일 차이 있음 | 포장만 다른 쌍의 위치 수 | 파일 차이 있는 쌍의 위치 수 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 센터 ↔ macOS | 0 | 0 | 58 | 0 | 2,489,335 |
| 센터 ↔ Linux `pinned` | 0 | 0 | 58 | 0 | 2,489,333 |
| 센터 ↔ Linux `normalized` | 0 | 0 | 58 | 0 | 2,489,335 |
| macOS ↔ Linux `pinned` | 0 | 58 | 0 | 166 | 0 |
| macOS ↔ Linux `normalized` | 58 | 0 | 0 | 0 | 0 |
| 각 환경 안에서 a ↔ b (환경별) | 58 | 0 | 0 | 0 | 0 |
| 센터 ↔ 아래 JDK 17 대조군 (별도 구성) | 0 | 55 | 3 | 14,395 | 103,509 |

- 센터 ↔ macOS의 4.3.2는 클래스·메타데이터 차이 22쌍, 여기에 리소스 차이도 있는 3쌍, 메타데이터만 다른 2쌍이다. Beta-2는 31쌍 모두 메타데이터만 다르다. 매니페스트도 파일이므로 포장 차이로 빼지 않았다.
- 4.3.2 `fdl.logging`에서 센터 ↔ macOS는 **7,170곳**이 다르다. 첫 차이는 `META-INF/` 로컬 헤더의 오프셋 `10`이지만 `org/egovframe/rte/fdl/logging/util/EgovRequestIds.class` 내용도 다르다. macOS ↔ Linux `pinned`는 같은 모듈에서 내장 `pom.xml` 중앙 헤더의 오프셋 `7501` 한 곳만 다르다.
- `summary.comparisons.<비교>.partition`(대조군은 `summary.partition`)은 `identical`·`archive_only`·`content`로 쌍을 한 번씩만 센다. 세 `pairs`의 합은 비교한 수다. 미생성은 `missing`에 따로 센다. `different_positions`는 같은 오프셋에서 다른 바이트와 긴 쪽 꼬리의 합이다. 삽입으로 뒤가 밀릴 수 있어 수정한 파일 크기나 원인별 변경량이 아니다.
- 각 쌍의 `bytes_delta.first_difference`는 0부터 센 첫 원시 오프셋과 양쪽의 위치다. 로컬 헤더·압축 데이터·중앙 헤더 외에는 `other`, 끝난 쪽은 `eof`다. `payload_example`은 첫 위치와 별개로 파일 경로나 비압축 SHA-256이 다른 예를 하나 보인다. 원시 일치라면 둘 다 `null`이다.

## 원본 전체 빌드에서 권한만 또는 순서만 맞추면 일치하는가

[macOS·Linux arm64 보관본](jar-comparison.md)의 같은 회차끼리 비교했다. **이전 Linux 입력(`pinned`)과 macOS 사이에서는 권한만 통일해도 생성된 58쌍 모두 일치했다. 순서만 통일하면 0쌍이다.** 센터와는 어느 경우에도 일치하지 않았다. 다음 표는 전체 ZIP 바이트의 SHA-256 일치 수다. a ↔ a와 b ↔ b의 결과가 같아 한 회차만 표시한다.

| 비교 | 비교 가능 / 대상 | 원본 | 순서만 | 권한만 | 순서와 권한 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 macOS ↔ Linux `pinned` | 27/28 | 0 | 0 | 27 | 27 |
| Beta-2 macOS ↔ Linux `pinned` | 31/31 | 0 | 0 | 31 | 31 |
| 4.3.2 macOS ↔ Linux `normalized` | 27/28 | 27 | 27 | 27 | 27 |
| Beta-2 macOS ↔ Linux `normalized` | 31/31 | 31 | 31 | 31 | 31 |
| 4.3.2 센터 ↔ 각 OS·입력 | 27/28 | 0 | 0 | 0 | 0 |
| Beta-2 센터 ↔ 각 OS·입력 | 31/31 | 0 | 0 | 0 | 0 |

- `pinned`와 macOS의 공통 경로에서 권한은 각각 88개·78개 달랐고 중앙·로컬 상대 순서가 다른 JAR은 없었다. `normalized`는 **빌드 전** 복사 권한을 통일한 별도 Linux 입력이다. 두 Linux 실행은 이미지와 소스 지문도 달라 빌드 원인까지 권한 하나로 확정할 수 없다.
- `order_only`는 양쪽의 로컬 레코드와 중앙 디렉터리를 각각 `META-INF/`, `META-INF/MANIFEST.MF`, 나머지 경로 오름차순으로 정렬하고 이동한 로컬 헤더 위치를 반영한다. `mode_only`는 원래 순서에서 Unix 권한 12비트만 일반 파일 `0644`, 디렉터리 `0755`로 맞춘다. `order_and_mode`는 두 조건을 함께 적용한다. 셋 모두 **시각은 바꾸지 않고** 경로 추가·삭제나 재압축 없이 해시만 계산한다. 서명 관련 항목이나 Unix가 아닌 생성 OS가 있으면 계산을 중단한다.
- 4.3.2는 validation을 포함하고 MVC는 미생성(`null`)이다. 센터 파일이나 다른 조합으로 채우지 않는다. `modules`의 좌표별 `sha256`은 원본(`raw`)과 세 계산값이며 `comparisons`의 `equal`은 각 조건의 일치 여부다. `identical`은 원본만 판정한다. 사후 일치는 센터 재현이나 배포 근거가 아니다. **HOLD**를 유지한다.

```sh
mkdir -p build/phase16/07
out=$(mktemp -d build/phase16/07/run-XXXXXXXX)
for mode in pinned normalized; do
  mise exec python@3.12.16 -- python -B -m tools.jar_modes \
    --mac43 build/phase14/14/run-aO1KCGvR/original --linux43 "build/phase9/12/line43-$mode" \
    --mac51 build/phase9/11/full51 --linux51 "build/phase9/12/line51-$mode" \
    --repository build/phase7/center --output "$out/$mode.json" || exit 2
  jq '.[] | {tag,summary}' "$out/$mode.json"
  jq '.line43.modules["org.egovframe.rte:org.egovframe.rte.fdl.logging:4.3.2"].comparisons
    | .center_vs_mac_a.bytes_delta, .mac_a_vs_linux_a.bytes_delta' "$out/$mode.json"
done
```

## JDK 17 · Maven 3.9.12 대조군

2026-12-29 · [Temurin 17 · Maven 3.9.12 대조군](jar-comparison.md)의 기본 JAR 58쌍 중 **55쌍은 파일 내용이 모두 같고 포장만 다르다.** 나머지 3쌍은 재빌드에 파일이 더 있다. 전체 SHA-256 일치는 0쌍이다. 4.3.2는 센터 validation으로 MVC를 만든 조합이다. 로컬 validation은 없고 클래스 없는 JPA·MongoDB 두 쌍은 포장 비교에 포함했다.

| 태그 | 쌍 | 포장만 다름 | 파일 차이 있음 | 전체 경로 집합 일치 | 전체 순서 일치(중앙 / 로컬) | 공통 항목 | 외부 속성 차이 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v4.3.2-Final | 27 | 24 | 3 | 24 | 24 / 24 | 979 | 774 |
| v5.1.0-Beta-2 | 31 | 31 | 0 | 31 | 31 / 31 | 1,270 | 1,115 |

- 경로 집합과 순서에는 명시된 디렉터리도 포함한다. 중앙 디렉터리의 열거 순서와 로컬 헤더 오프셋 순서를 따로 비교했다. **공통 경로만 남기면 두 순서 모두 58/58 일치**한다. 경로가 추가돼 전체 순서가 달라진 경우를 재정렬로 세지 않는다.
- 센터에만 있는 경로, 한쪽에만 있는 디렉터리, 같은 경로의 비압축 파일 차이는 모두 0건이다. 재빌드에만 `org/egovframe/rte/fdl/<기능>/config/egov-<기능>-<버전>.xsd`가 있다. 4.3.2의 `fdl.access`·`fdl.crypto`·`fdl.security`에 각각 해당 기능명(`access`·`crypto`·`security`)과 `4.2.0`·`4.3.0`·`4.3.1`을 조합한 [아홉 파일](source-comparison.md)이다. 공통 항목 분모에 넣지 않았다.
- 포장만 다른 55쌍에서는 2,103항목 중 1,777개, 파일 차이도 있는 3쌍에서는 146항목 중 112개의 외부 속성이 다르다. 58쌍 모두 외부 속성 차이가 있다.

## 외부 속성은 어디서 다른가

공통 2,249항목 모두 양쪽 생성 OS가 Unix(`create_system=3`)다. [ZIP 중앙 디렉터리](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)의 `external_attr` 상위 16비트를 파일 유형과 권한으로 분해했다. 유형과 하위 16비트는 양쪽이 같고 **권한만 1,889건** 다르다. 예를 들어 일반 파일 `81a40000 → 81800000`은 `0644 → 0600`, 디렉터리 `41ed0010 → 41c00010`은 `0755 → 0700`이다. 표는 센터 → 재빌드 방향의 8진수다.

| 항목 | 권한 | 4.3.2 | 5.1 Beta-2 |
| --- | --- | ---: | ---: |
| 클래스 | `0644 → 0600` | 489 | 661 |
| Maven `pom.properties` | `0644 → 0600` | 27 | 31 |
| Maven `pom.xml` | `0700 → 0700` | 27 | 0 |
| Maven `pom.xml` | `0755 → 0700` | 0 | 25 |
| Maven `pom.xml` | `0644 → 0600` | 0 | 3 |
| Maven `pom.xml` | `0664 → 0600` | 0 | 3 |
| 리소스 | `0700 → 0700` | 43 | 0 |
| 리소스 | `0755 → 0700` | 0 | 25 |
| 리소스 | `0644 → 0600` | 0 | 18 |
| 리소스 | `0664 → 0600` | 0 | 12 |
| 매니페스트 | `0644 → 0644` | 27 | 31 |
| 디렉터리 | `0755 → 0700` | 258 | 337 |
| 디렉터리 | `0755 → 0755` | 108 | 124 |

공통 항목의 압축 방식(중앙·로컬), 압축 크기·데이터, 생성·추출 버전, 플래그, 내부 속성, 추가 필드(중앙·로컬), 항목 주석은 모두 차이 0건이다. 아카이브 주석도 같다. [ZIP 기록 시각](jar-comparison.md)은 이 집계에서 제외했다. 추가 필드는 통째로 비교하며 데이터 기술자 등 모든 헤더 바이트를 해석한 것은 아니다.

**재빌드에서 먼저 구분할 것:** 클래스와 `pom.properties`는 전부 같은 방향으로 바뀌지만 매니페스트는 그대로다. 5.1의 센터 `pom.xml`만 봐도 세 권한이 섞인다. 따라서 일괄 `0644/0755` 지정으로 원본을 설명할 수 없다. 새 작업 트리에서 체크아웃 직후 POM·리소스 권한과 패키징 직전 생성 파일·디렉터리 권한을 따로 기록하고, 같은 도구 조합에서 생성 마스크만 바꾼 결과를 경로별로 대조한다. 세 모듈의 XSD 포함 여부는 별도 확인 대상이다. 이 관측으로 센터의 OS·마스크·플러그인 설정을 확정하거나 원본·재빌드 JAR을 수정하지 않는다.

## 재측정

저장소 루트에서 Python 3.12로 실행한다. [재빌드 기록](rebuild-report.md)의 `--json-output`을 위 대조군 두 루트로 생성해 둔 경우 `--matched`에 그 파일을 지정한다. 아래는 보관 기록이 없을 때만 새 기록을 만든다.

```sh
mkdir -p build/phase16/07
out=$(mktemp -d build/phase16/07/run-XXXXXXXX)
matched=build/phase8/12/matched.json
if [ ! -f "$matched" ]; then
  matched="$out/matched.json"
  mise exec python@3.12.16 -- python -B -m tools.rebuild_report \
    --line43 build/phase7/jdk17-43 --line51 build/phase7/jdk17-51 \
    --repository build/phase7/center --output "$out/matched.md" --json-output "$matched" || exit 2
fi
mise exec python@3.12.16 -- python -B -m tools.jar_modes \
  --matched "$matched" --repository build/phase7/center \
  --line43 build/phase7/jdk17-43 --line51 build/phase7/jdk17-51 \
  --output "$out/control.json"
jq '.[] | .summary.partition' "$out/control.json"
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_jar_modes.py'
```

`tools.jar_modes`는 [센터 원장](build-inputs.json)의 4.3.2·5.1.0 기본 JAR 좌표와 크기·SHA-256, 대조군 양쪽의 기록된 크기·SHA-256을 확인한다. 누락·중복·불일치 시 종료값 2로 중단한다. 성공 시 태그별 `summary`와 `pairs`를 쓴다. `attributes`는 공통 경로를 종류·양쪽 속성별로 묶으며, Unix가 아니면 권한을 추정하지 않는다. `official_only`·`rebuilt_only`는 단독 경로와 속성이다. `content`는 [네 파일 종류](jar-comparison.md)의 경로·비압축 SHA-256 차이다. 서명 파일이나 매니페스트 차이도 `content`로 분류하며, 파일 차이 없이 전체 해시만 다르면 `archive_only`, 전체 해시까지 같으면 `identical`이다. 입력 JAR은 읽기만 한다.
