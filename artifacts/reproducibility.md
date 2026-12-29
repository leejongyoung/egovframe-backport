# 실행환경과 `-egov.N` JAR의 재빌드 근거

**네 태그의 관리 포크는 공개 파일을 대조했지만, 같은 바이트를 다시 만들 수 있는지는 미확인입니다.** 아래 반복 빌드는 포크를 내려받아 쓰는 **실행환경 자체**가 대상입니다. 실행환경 태그의 커밋을 Spring 등 포크의 수정 커밋으로 쓰지 않습니다.

## Phase 16 · 06 — 원본 A와 B가 서로의 빌드 파일을 썼는가

**보관한 macOS arm64 원본 네 실행에서 상대편의 입력·출력 재사용 흔적은 발견하지 못했습니다.** 4.3.2는 두 번 모두 MVC JAR을 만들지 못해 로컬 반복 조건을 충족하지 못했습니다. Beta-2는 로컬 반복만 통과했습니다. 아래 15차의 Linux Beta-2와 다른 실행이며, 센터 재현이나 배포 승인으로 보지 않습니다. 두 계열과 `egov.3`은 **HOLD**입니다.

| 원본 `clean package` | 실행당 Git 원본 파일 / Maven 캐시 파일 | 실행당 `clean` 프로젝트 | Maven 종료 A / B | 기본 JAR 원시 SHA-256 일치 / 대상 |
|---|---:|---:|---:|---:|
| 4.3.2 | 1,416 / 3,140 | 31 | 1 / 1 | 27/28 |
| 5.1.0-Beta-2 | 1,655 / 3,147 | 34 | 0 / 0 | 31/31 |

[반복 실행기](../tools/repeat_build.py)의 `--verify-existing`으로 **빌드하지 않고** 각 원본 트리·실행 비트를 고정 Git 아카이브와, 두 캐시를 초기 지문과 다시 대조했습니다. 로그의 홈·임시 경로, JaCoCo가 사용한 캐시·출력 경로, `clean`·컴파일·JAR 생성 경로를 해당 실행에 대조합니다. Java 입력 목록의 절대 경로가 다른 트리를 가리키거나, 기본 JAR 프로젝트의 `target`에서 링크가 나오거나, 생성 클래스 목록·`target/classes`의 클래스와 자원·기본 JAR 내용이 어긋나면 중단합니다. Beta-2는 `dependencies.lst`에 기록된 의존성 경로와 크기도 해당 실행의 캐시·기본 JAR에 대조합니다. 4.3.2에는 이 목록이 없습니다.

```sh
mise exec python@3.12.16 -- python -B -m tools.repeat_build --line line43 \
  --verify-existing build/phase14/14/run-aO1KCGvR/original
mise exec python@3.12.16 -- python -B -m tools.repeat_build --line line51 \
  --verify-existing build/phase9/11/full51
```

종료 `0`은 양쪽 빌드 성공과 전 좌표 일치, `1`은 빌드 실패 또는 JAR 누락·차이, `2`는 입력·기록·격리 검사 오류입니다. `unmatched`에서 4.3.2 MVC의 `missing-both`처럼 양쪽 누락도 확인합니다. 원래 절대 경로에서 검사해야 하며, 별도 호스트의 실행이나 같은 바이트만 사후 복사하지 않았다는 사실까지 증명하지는 않습니다.

### 새 작업 경로에서 같은 절차 실행

저장소 루트에서 [Git 객체·전용 캐시](../verification/runtime/repeat.md), Maven 3.9.16, Azul 8u514와 Adoptium 17.0.21.1을 준비합니다. 아래 `PATH`는 보관 중인 Maven을 사용합니다. 시험은 생략하며 Validation 보충본이나 센터 JAR을 넣지 않습니다. 4.3.2의 예상 종료 `1`만 허용하고 비교 오류는 그대로 반환합니다.

```sh
(
  set -e
  mkdir -p build/phase16/06
  out=$(mktemp -d build/phase16/06/run-XXXXXXXX)
  export PATH="$PWD/build/phase10/maven-integration-fc6Lh3v5/maven/bin:$PATH"
  py() { mise exec python@3.12.16 -- python -B -m "$@"; }
  for n in 43 51; do
    case "$n" in 43) jdk=8 ;; 51) jdk=17 ;; esac
    JAVA_HOME=$(py tools.jdks --home "$jdk")
    export JAVA_HOME
    py tools.repeat_build --line "line$n" --repository "build/phase7/maven$n" \
      --work "$out/line$n" || { rc=$?; test "$n:$rc" = 43:1 || exit "$rc"; }
    py tools.repeat_build --line "line$n" --verify-existing "$out/line$n" \
      || { rc=$?; test "$n:$rc" = 43:1 || exit "$rc"; }
  done
)
```

## Phase 15 · 14 — 원본 두 벌과 센터 기본 JAR 59개 대조

**두 벌 모두 센터와 전체 SHA-256이 같은 좌표는 0/59개입니다.** 기존 전체 빌드의 영수증·로그·POM·JAR을 다시 읽어 [후보 검토서](../contribution/candidate.md)용 대조표를 새로 만들었습니다. 이번에 Maven을 실행한 것은 아닙니다. 두 계열과 `egov.3`은 **HOLD**입니다.

| 원본 A·B | Maven 종료 A / B | A ↔ B 일치 / 대상 | 센터 일치 / 생성(A, B 각각) | 좌표별 차단 사유 |
|---|---:|---:|---:|---|
| [4.3.2](reproduction43.md) · macOS arm64 `clean package` | 1 / 1 | 27/28 | 0/27 | MVC 양쪽 미생성 1개, 해시 불일치 27개 |
| [Beta-2](jar-comparison.md) · Linux arm64 `clean verify` | 0 / 0 | 31/31 | 0/31 | 해시 불일치 31개 |

4.3.2는 14차 원본, Beta-2는 9차 Linux 전체 빌드 중 **빌드 전** 복사 권한을 맞춘 마지막 두 벌입니다. `normalized`는 사후 ZIP 표준화가 아닙니다. Validation 보충본, 별도 컴파일과 재포장, 센터 파일로 누락을 채우지 않습니다. Linux는 보관된 두 입력 지문을 대조하며 소스 트리 전체나 공급자의 실제 게시 명령을 인증하지 않습니다.

저장소 루트에서 [대조기](../tools/rebuild_report.py)를 실행합니다. 새 보고서를 만들 때는 아래 `--verify` 대신 `--json-output "$out/rebuild.json"`을 사용합니다(`out=$(mktemp -d build/phase15/14/run-XXXXXXXX)`). 출력은 기존 파일을 덮어쓰지 않습니다.

```sh
R=build/phase15/14/run-WGx71pWu/rebuild.json
mise exec python@3.12.16 -- python -B -m tools.rebuild_report --original-pair \
  --line43 build/phase14/14/run-aO1KCGvR/original --line51 build/phase9/12/line51-normalized \
  --repository build/phase7/center --verify "$R"
```

`--verify` 종료 0은 두 실행의 실물로 다시 만든 JSON이 보관본과 일치한다는 뜻입니다. 배포 가능 판정이 아닙니다. 검증한 같은 파일을 `tools.candidate --rebuild "$R"`에 넘깁니다. `lines[].original_pair.modules`의 각 좌표에 A·B 원시 해시와 센터 일치 여부(`center_match`), 후보 검토용으로 선택한 쪽(`selected`)을 남깁니다. 한쪽이라도 없으면 `null`과 누락 판정을 유지하고, 둘 다 생성됐지만 한쪽만 일치하면 불일치 쪽을 사용합니다. 두 벌을 두 좌표로 더하지 않습니다.

## Phase 14 · 46 — ZIP 세 속성만 통일하면 무엇이 같아지는가

2026-12-29 KST · **Beta-2 Linux 독립 컴파일 두 벌은 센터와 같은 규칙으로 정렬·시각·권한을 통일한 뒤 각각 31/31개가 일치했습니다. 원본 그대로는 각각 0/31개입니다.** macOS 전체 빌드는 두 계열 모두 세 속성을 통일해도 센터와 하나도 일치하지 않았습니다. 정규화 결과는 차이의 범위를 설명할 뿐 배포본 재현에 해당하지 않습니다. 두 계열과 `egov.3` 모두 **HOLD**입니다.

| 독립 빌드 A·B | 각 생성 / 대상 | A ↔ B 원시 → 표준화 일치 | 센터 ↔ A 원시 → 표준화 일치 | 센터 ↔ B 원시 → 표준화 일치 |
|---|---:|---:|---:|---:|
| [4.3.2 원본 · macOS](reproduction43.md) | 27/28 | 27 → 27 | 0 → 0 | 0 → 0 |
| 4.3.2 Validation 보충본 · macOS | 28/28 | 28 → 28 | 0 → 0 | 0 → 0 |
| Beta-2 · macOS 전체 `package` | 31/31 | 31 → 31 | 0 → 0 | 0 → 0 |
| [Beta-2 · Linux `compile` + `jar:jar`](reproduction51.md) | 31/31 | 31 → 31 | 0 → 31 | 0 → 31 |

- **입력:** 4.3.2는 Phase 14의 원본과 Validation을 따로 조립한 두 파생본을 구분했습니다. 원본의 MVC는 두 번 다 미생성이라 비교 불가(`null`)이며 파생본으로 채우지 않습니다. Beta-2는 아래 기존 macOS 전체 빌드(JAR 플러그인 3.5.0)와 Phase 13의 Linux 독립 컴파일(3.4.1)을 나눠 봤습니다. 같은 31개 좌표이므로 분모를 합치지 않습니다. 운영체제 외에도 빌드 조건이 달라 어느 한 요인의 효과를 측정한 것이 아닙니다.
- **방법:** [대조기](../tools/repro_profile.py)는 센터·A·B 각각에서 기존 `META-INF/`·`META-INF/MANIFEST.MF`를 먼저 두고 나머지는 경로 이름순으로 정렬합니다. 중앙 디렉터리와 로컬 레코드 순서를 맞추고 이동한 헤더의 위치를 다시 계산합니다. 양쪽 DOS 시각은 `2026-01-01 00:00:00`, UNIX 권한은 특수 비트를 포함해 파일 `0644`·디렉터리 `0755`로 고정합니다. 센터의 속성을 복사하지 않습니다.
- **보존:** 이 세 속성 외에는 압축 바이트, 매니페스트와 내장 POM, 파일 유형, 주석·추가 필드 등을 그대로 둡니다. 결과 ZIP의 전체 바이트를 순서대로 SHA-256에 넣을 뿐 JAR을 새로 쓰거나 원본·서명을 바꾸지 않습니다. 서명 관련 항목이 있거나 UNIX 권한을 판독할 수 없으면 표준화를 중단합니다. 예를 들어 Linux의 `egovframe-rte-fdl-logging`은 센터 `6c0139ca…`, A·B `ded2d912…`에서 셋 모두 표준화 후 `d7b657398040ce98b7266c90ca8d9228e2439257dbbca2010202fd24285e78be`가 됩니다.

저장소 루트에서 기존 입력만 읽습니다. 각 명령은 새 JSON을 남기며 `--strict`는 **표준화 전** 로컬 반복 조건으로 판단합니다. 아래 4.3.2의 Maven 종료 1·MVC 누락 때문에 두 조합 모두 종료 1입니다.

```sh
mkdir -p build/phase14/46
out=$(mktemp -d build/phase14/46/profile-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.repro_profile \
  --line43 build/phase14/14/run-aO1KCGvR/original --overlay43 build/phase14/14/run-aO1KCGvR/overlay \
  --linux51 build/phase13/34/jar-oxpocctr \
  --repository build/phase7/center --output "$out/linux.json" --strict
mise exec python@3.12.16 -- python -B -m tools.repro_profile \
  --line43 build/phase14/14/run-aO1KCGvR/original --line51 build/phase9/11/full51 \
  --repository build/phase7/center --output "$out/macos.json" --strict
```

`line43`·`overlay43`·`linux51` 또는 `line43`·`line51`의 `summary.normalized`에서 `a_b`·`center_a`·`center_b`별 비교 수와 원시·표준화 일치 수를 확인합니다. `modules`의 각 좌표 아래 `normalized.raw_sha256`과 `normalized.normalized_sha256`에 세 입력의 해시를 구분했습니다. `overlay43`과 `linux51`의 `local_pass`는 대조군 두 벌의 원시 해시 일치만 판정합니다. 아래 `standard_pass`는 실제 빌드가 ZIP 기준을 지켰는지 보는 기존 판정이며, 표준화한 해시가 같다고 통과로 바뀌지 않습니다.

## Phase 13 · 35 — ZIP 시각·권한·순서의 공통 기준

2026-12-29 KST · 아래 **기존** macOS arm64 원본 `a`·`b`와 센터 기본 JAR을 읽기 전용으로 대조했습니다. Maven을 다시 실행하거나 배포 JAR을 재포장하지 않았습니다. **생성된 두 로컬 사본끼리는 세 속성이 모두 같았지만, 두 계열 모두 공통 기준 미충족이며 센터 바이너리도 재현하지 못했습니다.** 두 계열과 `egov.3`은 HOLD입니다.

- **시각:** UTC 환경에서 `project.build.outputTimestamp=2026-01-01T00:00:00Z`. 디렉터리까지 중앙 디렉터리와 로컬 헤더의 DOS 날짜·시각을 각각 검사합니다. ZIP 자체에 시간대가 기록된 것으로 해석하지 않습니다.
- **권한:** `umask 022`와 별도로 일반 파일 `0644`, 디렉터리 `0755`를 기준으로 합니다. UNIX 생성 호스트의 중앙 외부 속성 상위 16비트 중 특수 비트 포함 `07777`만 비교합니다. 그 외 호스트는 미상으로 분리하고 기준 충족으로 세지 않습니다.
- **순서:** `META-INF/` → `META-INF/MANIFEST.MF`로 시작하고 중앙 나열 순서와 로컬 헤더 위치 순서가 같아야 합니다. 나머지 항목도 반복 간 순서를 유지해야 하지만 일괄 사전순 정렬은 요구하지 않습니다. 경로 증감과 **공통 경로의 상대 순서** 차이는 별도로 셉니다.

| 원본 | 실행당 생성 / 대상 | 고정 시각 위반 항목(중앙 / 로컬) | 권한 위반 / 전체 항목 | 순서 충족 JAR | 세 기준 충족 JAR |
|---|---:|---:|---:|---:|---:|
| 4.3.2 | 27/28 | 0 / 0 | 85/963 | 27/27 | 0/27 |
| 5.1.0-Beta-2 | 31/31 | 0 / 0 | 50/1,270 | 31/31 | 6/31 |

| 센터 → 로컬(각 실행) | 공통 항목 | 센터만 / 로컬만 | 시각 차이 항목(중앙 / 로컬) | 권한 차이 항목 | 순서 차이 JAR(중앙 / 로컬) | 전체 해시 일치 |
|---|---:|---:|---:|---:|---:|---:|
| 4.3.2 | 954 | 457 / 9 | 954 / 954 | 79 | 24 / 24 | 0/27 |
| 5.1.0-Beta-2 | 1,270 | 0 / 0 | 1,270 / 1,270 | 15 | 31 / 31 | 0/31 |

권한 미상은 모두 0입니다. `a`·`b`의 수치가 같으며 4.3.2 MVC 미생성은 비교 불가(`null`)입니다. 공통 경로만 비교한 센터 차이와 로컬 전체를 대상으로 한 기준 위반은 분모와 기준값이 다릅니다. 이 차이만으로 압축 내용이나 클래스 일치를 단정하지 않습니다.

```sh
mkdir -p build/phase13/35
out=$(mktemp -d build/phase13/35/profile-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.repro_profile \
  --line43 build/phase9/11/full43 --line51 build/phase9/11/full51 \
  --repository build/phase7/center --output "$out/report.json" --strict
```

`settings.zip_defaults`가 공통 기준이고 `modules`의 `zip_delta`는 `a_b`, `center_a`, `center_b` 순서쌍별 차이입니다. `summary.standard_pass`는 기존 `local_pass`와 모든 로컬 JAR의 `zip_defaults_match`를 함께 요구합니다. `--strict`는 아래 기존 로컬 반복 기준 그대로 **종료 1**입니다. 센터 일치는 정규화 없이 크기와 원시 SHA-256으로만 판단합니다.

## Phase 12 · 37 — 실행환경 원본의 반복 빌드 기준

2026-12-29 KST · [기존 macOS arm64 전체 반복](../verification/runtime/repeat.md)의 `a`와 `b`를 다시 대조했습니다. **Beta-2는 로컬 반복 조건 충족, 4.3.2는 두 번 모두 MVC 미생성으로 미충족**입니다. 두 계열 모두 센터와 일치하지 않아 보류(HOLD)입니다. 이번 대조에서 Maven을 새로 실행하지 않았습니다.

| 원본 | Maven 종료 a / b | 두 로컬 JAR의 전체 SHA-256 일치 / 대상 | 매니페스트 기준 충족¹ | 중앙·로컬 시각 모두 고정¹ | 센터 전체 SHA-256 일치¹ |
| --- | --- | ---: | ---: | ---: | ---: |
| 4.3.2 | 1 / 1 | 27/28 | 27/27 | 963/963항목 | 0/27 |
| 5.1.0-Beta-2 | 0 / 0 | 31/31 | 31/31 | 1,270/1,270항목 | 0/31 |

¹ 한 실행당 수치로 `a`와 `b`가 같습니다. 센터 비교의 분모는 실제 생성한 기본 JAR입니다. 클래스 없는 JAR도 포함합니다. validation을 보충한 파생본, 한 모듈만 재컴파일한 [4.3.2 실험](reproduction43.md), [Beta-2 재포장](reproduction51.md)은 합산하지 않습니다.

- **입력과 설정:** [반복 실행기](../tools/repeat_build.py)의 원본 전체 `clean package` 두 번을 한 쌍으로 둡니다. `result.json`의 태그·커밋·루트 POM을 [릴리스 원장](releases.csv)에, 아카이브와 [Maven 설정](../verification/web-sample/settings.xml) 해시를 실제 파일에 대조합니다. 기록상 UTC, `umask 022`, `project.build.outputTimestamp=2026-01-01T00:00:00Z`, 시험 생략입니다. 두 캐시의 초기 일치는 실행기에서 검사한 지문을 인용하며 현재 캐시나 소스 전체의 출처를 다시 인증하지 않습니다.
- **두 로그와 출력:** Maven 3.9.16, macOS arm64, `ko_KR`·UTF-8, JAR Plugin 3.5.0을 기준으로 합니다. 4.3.2는 Azul 1.8.0_514·compiler 3.14.0(validation 0.9는 3.15.0), Beta-2는 Adoptium 17.0.21.1·compiler 3.16.0입니다. 각 로그에서 종료 상태와 모듈별 플러그인 실행을 확인하고, 각 JAR의 내장 POM·기록된 해시와 매니페스트 `Created-By`·`Build-Jdk-Spec`·`Java-Version`(validation은 마지막 속성 없음)을 검사합니다.
- **로컬 판정:** 두 실행 모두 성공하고 모든 좌표에서 별도 파일의 전체 SHA-256이 같아야 합니다. 매니페스트와 디렉터리를 포함한 **모든 항목**의 중앙·로컬 DOS 시각도 지정값과 맞아야 합니다. 두 번 모두 빠졌거나 같은 잘못된 시각으로 만든 파일은 통과가 아닙니다. ZIP 자체에서 시간대를 알아낸 것은 아닙니다.
- **센터 대조:** [센터 원장](build-inputs.json)의 크기·SHA-256과 일치하는 캐시 파일을 기준으로 실행별 원시 해시를 비교합니다. 이 판정은 `local_pass`와 별개입니다. 로컬 반복은 센터 재현, 기능 시험 통과나 배포 승인이 아닙니다.

저장소 루트에서 [대조기](../tools/repro_profile.py)를 오프라인으로 실행합니다. 두 입력은 `source.tar`, `result.json`, 각각의 `a`·`b` 아래 `package.log`와 `source`가 있는 기존 작업 폴더입니다.

```sh
mkdir -p build/phase12/37
out=$(mktemp -d build/phase12/37/profile-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.repro_profile \
  --line43 build/phase9/11/full43 --line51 build/phase9/11/full51 \
  --repository build/phase7/center --output "$out/report.json" --strict
```

`summary`는 계열별 집계, `modules`는 좌표별 두 해시·센터 해시·시각 불일치 수입니다. 종료 0은 대조 완료, `--strict`의 **종료 1**은 로컬 반복 미충족(위 실측), 2는 대상·설정·도구·기록 불일치나 입출력 오류입니다. 기존 보고서를 덮어쓰지 않습니다.

## 관리 포크 · 태그별 결과와 공개 빌드 안내

2026-12-29 기준입니다. 태그 링크는 당시 커밋의 공식 README입니다. 네 문서 모두 **실행환경 프로젝트 루트에서** Maven 3.6 이상으로 `mvn clean install`을 안내합니다. 4.3 계열은 JDK 8 이상, 5.1 계열은 JDK 17 이상입니다. 이는 공개 안내이지 실제 배포에 쓴 도구의 정확한 버전이나 포크 재빌드 명령이 아닙니다.

| 태그 · 공식 안내 | 루트 모듈 수 | 컴파일 `release` / compiler 플러그인 | 관리 포크 JAR | 그중 3종 리비전 일치 | 그중 ZIP 시각 단일값¹ |
|---|---:|---|---:|---:|---:|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/README.md#maven) | 30 | 8 / 3.14.0 | 81 | 0 | 1 |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/README.md#maven) | 30 | 8 / 3.14.0 | 84 | 2 | 2 |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/README.md#빌드-및-설치) | 33 | 17 / 3.16.0 | 61 | 0 | 0 |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/README.md#빌드-및-설치) | 33 | 17 / 3.16.0 | 99 | 6 | 6 |

¹ 두 오른쪽 열의 분모는 각각 관리 포크 JAR 수입니다. ZIP 중앙 디렉터리에서 디렉터리를 제외한 항목들의 시각이 모두 같은 경우는 고유 9개입니다. 이 중 `spring-core` 5.3.39 두 차수와 `reactor-core` 3.7.19-egov.2의 날짜는 1980-02-01입니다. ZIP 시각에는 시간대가 없으며 단일값도, 여러 값도 재현 성공·실패의 증명이 아닙니다. 네 루트 POM 모두 `project.build.outputTimestamp` 직접 선언이 없습니다. 외부 설정이나 포크 빌드의 시각 정책까지 알 수는 없습니다.

- **공개 소스와 원본 대조:** [POM](poms.csv) 334개, [기본 JAR](checksums.csv) 322개, [소스 JAR](../upstream/sources.csv) 322개를 각각 관측 SHA-256과 대조해 일치했습니다. 기본 JAR 322개 모두 `Implementation-Version`이 GAV의 버전과 같습니다. BOM 12개는 POM 전용입니다. SHA-256은 공급자 서명도, 소스에서 나온 바이너리라는 증명도 아닙니다.
- **소스와 빌드 프로젝트:** 소스 JAR 322개 중 루트에 `pom.xml`, Gradle의 `build`·`settings` 스크립트(`.gradle`·`.gradle.kts`), `mvnw`·`gradlew` 실행 파일(Windows 포함)이 있는 것은 0개입니다. Data·AI·Batch 13개에는 자기 좌표의 `META-INF/maven/…/pom.xml`이 있지만 루트 프로젝트와 구별합니다. 다른 위치나 별도 저장소까지 조사한 결과가 아닙니다.
- **리비전과 빌더:** 아래 Micrometer 계열 8개에서만 POM `nebula_Full_Change`와 기본·소스 JAR 매니페스트 `Full-Change`의 40자리 값이 모두 일치합니다. 이 8개에 `Built-By`도 있지만 존재 여부만 기록합니다. 나머지 314개에서 이 리비전 근거를 찾지 못했습니다. 같은 선언의 반복은 독립 검증이 아니며 해당 리비전의 저장소·작업 트리와 배포물 간 연결도 확인해야 합니다.

## 계열별로 더 필요한 입력

공통으로 **해당 GAV를 만든 공개 저장소와 정확한 수정 커밋 또는 전체 소스 트리의 해시**, 미커밋 변경 유무, 빌드 명령·프로필과 모듈 순서, 빌드 도구·플러그인·전이 의존성의 버전과 해시가 필요합니다. 실행환경의 두 Beta는 루트 버전이 모두 `5.1.0`이므로 [태그별 커밋과 POM 해시](releases.csv)를 사용합니다. 실행환경 자체를 비교하려면 포크 목록과 별도로 태그별 실행환경 배포 파일의 원본 해시도 필요합니다.

| 포크 계열 · 고유 JAR 수 | 공개 파일에 남은 단서 | 추가로 대조할 입력 |
|---|---|---|
| Spring Framework 67 | `Created-By`는 5.3.39 차수 순서대로 Oracle JDK 17.0.6, 17.0.13이며 6.2.19-egov.2는 17.0.6 | 4.3 대상 컴파일 옵션과 실제 컴파일러, 6.2의 `spring-core` 다중 릴리스용 JDK별 작업·패키징 설정 |
| Spring Security 76 · Integration 156 | 두 제품 모두 4.3의 1·2차는 17.0.6·17.0.13, 5.1의 1·2차는 17.0.13·17.0.20.1 표기 | 제품별 빌드 도구 버전, 대상 Java·컴파일 옵션, 함께 사용한 Framework 좌표와 각 BOM 생성 설정 |
| Spring Data 4 | Commons 두 차수와 MongoDB의 JAR 플러그인 3.2.2 / JDK 사양 1.8, JPA는 3.5.0 / 17 | 부모 `spring-data-parent:2.7.18`, `spring-data-mongodb-parent:3.4.18-egov.1`, `spring-data-jpa-parent:3.5.13-egov.2` 원본과 상위 설정, 실제 Maven·JDK 배포판 |
| Spring AI 5 · Batch 4 | JDK 사양 17, Maven JAR / Source 플러그인은 AI 3.3.0 / 3.3.0, Batch 3.5.0 / 3.4.0 | 멀티 모듈 루트 POM, 활성 프로필, AI 1.1.8-egov.1의 두 Beta별 선택 모듈과 Batch 5.2.6-egov.2 BOM 생성 절차 |
| Reactor Core 2 | 3.4.41-egov.2는 Temurin 1.8.0_422, 3.7.19-egov.2는 GraalVM Community 17.0.6 표기 | 계열별 빌드 도구와 대상 JDK, 3.7의 다중 릴리스별 입력·작업 순서 |
| Micrometer 6 · Tracing 2 | 아래 세 리비전, Gradle 버전, 컴파일 대상 `1.8`, UTC 빌드 시각 | 각 리비전의 공개 출처·변경 상태, Gradle 배포본 해시와 도구 체인, 시각·환경 속성을 매니페스트와 POM에 넣은 규칙 |

| `-egov.2` 버전 | JAR 수 | `Full-Change` | Gradle / `Build-Java-Version` |
|---|---:|---|---|
| Micrometer 1.9.17 | 2 | `8ce5d12994f6bf306bb78bccd5e6e7a734a314ff` | 8.4 / 20 |
| Micrometer 1.15.12 | 4 | `d2178193ab7d70dcdaa7f2759b48d8d5a7b1ace3` | 8.14.5 / 21 |
| Micrometer Tracing 1.5.12 | 2 | `9e1e4472d6aeb808bf66d635b2dbc0682549d82b` | 8.14.5 / 21 |

`Created-By`의 JDK나 플러그인 이름만으로 컴파일 대상이나 실제 빌드 환경을 단정할 수 없습니다. 바이트 일치를 판정하려면 생성 자원·문자 인코딩, 시간대·로캘, ZIP 정렬·시각·압축 설정과 서명 단계를 고정하고, 독립된 환경에서 다시 만든 **원본 형태 그대로의** SHA-256을 배포 파일과 비교해야 합니다. 정규화 후 일치나 [검증 프로젝트](../verification/README.md)의 성공으로 대체하지 않습니다.

## 오프라인에서 다시 대조하기

Python 3.12 이상으로 저장소 루트에서 실행합니다. [원본 준비 절차](provenance.md)의 `<tag>.xml` 네 개를 `build/release-poms/`에 둡니다(`--inputs`로 변경 가능). POM 334개와 두 종류 JAR 각 322개는 Maven 경로 그대로 아래 저장소에 둡니다. BOM은 이 Maven 캐시에서 읽습니다. 네트워크 연결, Maven 실행이나 압축 해제는 필요하지 않습니다.

```sh
python3 -m tools.reproducibility --repository build/phase3/maven --output build/phase3/reproducibility.csv
```

CSV 한 행은 **태그 × GAV**입니다. [좌표 목록](coordinates.csv)의 MongoDB 하나와 AI 두 개가 각각 두 태그에 걸쳐 있어 325행이고 콘솔 집계는 고유 322개입니다. `runtime_commit`·`root_*`는 실행환경 근거이며 나머지 빌드 속성은 관리 포크 근거입니다.

- `source_reference`는 공개 조회 기록입니다. `pom_check`·`source_check`·`jar_check`의 `match`는 해당 캐시 파일 해시 일치입니다. 기본 JAR은 크기도 대조합니다. `local-missing`은 로컬 누락이지 공개 소스 부재가 아닙니다. 불일치 파일의 메타데이터는 쓰지 않습니다.
- `source_root_build`와 `source_embedded_pom`은 위 파일명 기준입니다. `created_by`·`source_created_by`는 정해진 제품·버전 형식만 남기고 나머지는 `redacted`로 표시합니다. 개인명·계정·호스트·경로는 내보내지 않습니다. `zip_first`·`zip_last`는 기본 JAR의 가장 이른 시각과 늦은 시각이고 `build_date_utc`는 매니페스트의 별도 선언입니다. 빈칸은 해당 근거를 확인하지 못했다는 뜻입니다.
- `revision_check`는 세 값이 모두 같으면 `match`, 확인된 값끼리 다르면 `mismatch`, 나머지는 `insufficient`입니다. `rebuild`는 `not-run`입니다. 종료 `0`은 대조를 마쳤으나 재빌드 증거가 부족한 상태(`insufficient-evidence`)입니다. `1`은 CSV에서 입력 미검증(`input-unverified`) 또는 버전·리비전 충돌(`evidence-conflict`)을 확인해야 합니다. `2`는 인자·원본 XML·BOM·목록·출력 오류 등으로 새 보고서를 만들지 못한 경우입니다. 기존 관측 해시를 로컬 값으로 덮어쓰지 않습니다.
