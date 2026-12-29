# 센터 JAR과 재빌드의 차이 줄이기

2026-12-29 KST · **두 계열의 `fdl.logging`을 각각 새로 컴파일해 센터와 다른 권한을 13개·14개에서 모두 0개로 줄였다.** 시각은 여전히 19항목 전부 다르다. 이 실험은 두 모듈에 한정된다. 기존 대조군 기본 JAR **58쌍 중 전체 SHA-256 일치는 0쌍**이다. 원본과 재빌드 JAR을 고치거나, 일부 바이트를 지운 해시를 일치로 인정하지 않았다. 배포·승인은 보류다.

## 11차 · 네 가지 포장 조건을 따로 보면

**원본 빌드에서는 네 조건을 맞춰 보아도 58쌍 전부에 차이가 남는다.** Temurin 17·Maven 3.9.12 대조군에서는 3쌍만 남지만, 이 결과는 원본 재현이나 해시 일치가 아니다. 표의 수는 왼쪽부터 조건을 누적 적용한 뒤에도 **다른 쌍**이다. 재빌드하지 못한 모듈은 분모 밖에 따로 표시했다. 두 조합 모두 실제 JAR의 SHA-256 일치는 0/58이다.

| 입력 · 계열 | 미생성 | 원시 차이 | 시각 후 | 권한 후 | 순서 후 | 매니페스트 생성 정보 후 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [원본 4.3.2](../verification/runtime/line43.md) · Maven 3.9.16 | MVC | 27/27 | 27 | 27 | 27 | 27 |
| [원본 Beta-2](../verification/runtime/line51.md) · Maven 3.9.16 | 없음 | 31/31 | 31 | 31 | 31 | 31 |
| 대조군 4.3.2 · Maven 3.9.12 | validation 0.9 | 27/27 | 27 | 3 | 3 | 3 |
| 대조군 Beta-2 · Maven 3.9.12 | 없음 | 31/31 | 31 | 0 | 0 | 0 |

- **원본 4.3.2**: validation은 센터에만 클래스 418개와 디렉터리 39개가 있다. 생성 도구 정보 차이를 구분해도 이 누락은 남는다. 다른 26쌍은 매니페스트 외에 클래스 457개의 내용이 다르다. 세 모듈에는 재빌드에만 XSD가 총 9개 있다.
- **원본 Beta-2**: 31쌍 모두 남는 파일 차이는 매니페스트 하나다. [빌드 설정 대조](manifest-build.md)에서 확인한 `Java-Version`은 컴파일 대상을 나타내므로 제거하지 않았다. 양쪽 원본에서 이 속성 차이는 각각 26쌍과 31쌍이다.
- **대조군**: 4.3.2는 센터 validation으로 MVC를 빌드했다. 남은 세 쌍은 아래의 XSD 차이다. 두 계열의 매니페스트는 처음부터 같았다.

[진단기](../tools/jar_repro.py)는 JAR을 새로 만들거나 변경하지 않는다. 중앙·로컬 DOS 시각, Unix 생성 항목의 rwx 9비트, 공통 경로의 중앙·로컬 순서를 각각 기록한 뒤 경로별로 비교한다. 위치·길이·CRC는 대응하는 레코드와 대조한다. 파일 유형·특수 권한, 추가 필드, 주석, 압축 방식, 같은 내용의 다른 압축 바이트도 잔차다. 매니페스트 주 절의 `Created-By`와 `Build-Jdk-Spec`만 값·배치를 분리하고, 키의 유무와 다른 속성·이름별 절은 보존한다. 값이 실제로 바뀐 주 속성 이름은 `manifest_main_changes`에 남긴다. 서명 관련 파일이 있는 JAR은 거부한다. 서명 유효성 검사가 아니다.

### 11차 재측정

저장소 루트에서 보관한 두 빌드와 센터 캐시만 읽는다. `summary.missing`은 빈 대상 경로의 좌표, `different_after`는 순서대로 `dos_time`, `unix_rwx`, `order`, `manifest_builder`까지 적용한 잔차다. `modules`에는 양쪽 원시 해시와 분류별 경로가 있다. 종료값 0은 진단 완료, 2는 입력·출력 오류다. 누락이나 차이를 합격으로 바꾸지 않는다.

```sh
mkdir -p build/phase11/35
out=$(mktemp -d "$PWD/build/phase11/35/diagnostics-XXXXXXXX")
mise exec python@3.12.16 -- python -m tools.jar_repro --repository build/phase7/center \
  --line43 build/phase8/04/source43 --line51 build/phase8/05/source51 --output "$out/original.json"
mise exec python@3.12.16 -- python -m tools.jar_repro --repository build/phase7/center \
  --line43 build/phase7/jdk17-43 --line51 build/phase7/jdk17-51 --output "$out/control.json"
mise exec python@3.12.16 -- python -m unittest discover -s tests -p 'test_jar_repro.py'
```

## 58쌍의 차이는 어디에 있나

[기존 Temurin 17 · Maven 3.9.12 대조군](jar-comparison.md)과 [센터 원장](build-inputs.json)의 기본 JAR을 대조했다. 4.3.2는 센터 validation 0.9를 의존성으로 써서 MVC를 생성한 조합이다. validation 자체는 제외하고 클래스 없는 JPA·MongoDB는 포함했다. Beta-2의 Maven 버전은 `5.1.0`이다.

| 계열 | 전체 일치 | 포장만 다름 | 내용 차이 | 공통 ZIP 항목 | 중앙 / 로컬 시각 차이 | 외부 속성 차이 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 0/27 | 24 | 3 | 979 | 979 / 979 | 774 |
| 5.1.0-Beta-2 | 0/31 | 31 | 0 | 1,270 | 1,270 / 1,270 | 1,115 |

공통 경로의 압축 데이터와 비압축 내용은 모두 같다. 센터에만 있는 파일은 없고 4.3.2의 `fdl.access`·`fdl.crypto`·`fdl.security`에 [구버전 XSD가 세 개씩](source-comparison.md) 더 들어갔다. 이 세 쌍은 길이와 위치가 달라진다. 처음부터 같은 오프셋끼리 세면 각각 26,102·37,673·39,734바이트가 다르지만, 밀려난 뒤쪽 데이터까지 세므로 추가 파일 크기나 내용 변경량으로 해석할 수 없다. 세 쌍을 아래 필드별 합계에 넣지 않았다.

**나머지 55쌍은 헤더 위치가 대응한다.** 아래는 항목 수가 아니라 양쪽에서 값이 다른 **바이트 위치 수**다. 55쌍의 1,982,222바이트 중 14,395바이트가 다르고, 그중 시각이 12,618바이트, Unix 권한이 1,777바이트다.

| 계열 | 쌍 | 대조 바이트 | 다른 위치 | 로컬 DOS 시각 | 중앙 DOS 시각 | Unix rwx | 그 밖의 차이 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 24 | 740,528 | 5,660 | 2,499 | 2,499 | 662 | 0 |
| 5.1.0-Beta-2 | 31 | 1,241,694 | 8,735 | 3,810 | 3,810 | 1,115 | 0 |

[ZIP APPNOTE §4.3.7·4.3.12](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT) 기준으로 로컬·중앙 헤더의 DOS 날짜·시각 4바이트씩과 중앙 외부 속성의 Unix 권한 9비트만 구분했다. 한 바이트에 파일 유형 등 다른 비트도 함께 바뀌면 그 바이트는 잔차다. 두 헤더에 반복된 시각을 바이트 수에는 각각 포함하되 원인이 둘이라는 뜻은 아니다. **잔차 0은 원본 일치가 아니다.** [시각 고정 실험](jar-times.md)에서도 한 JAR 안에 서로 다른 시각이 있어 일괄 고정으로 센터 기록을 재현하지 못했다.

## 생성 마스크만 달리한 소규모 빌드

macOS arm64, Temurin 17.0.21.1, Maven 3.9.12, Maven JAR Plugin 3.4.1. 매번 새 Git 아카이브에서 루트 POM과 `Foundation/org.egovframe.rte.fdl.logging`만 풀었다. 추출 시점과 Maven 실행 시점의 `umask`를 분리해 소스 4개를 컴파일하고 기본 JAR만 만들었다. 4.3.2는 `release 8`, Beta-2는 `release 17`이다. 기존 `target` 복사, 센터 JAR 재포장, 권한·시각 사후 수정은 하지 않았다.

| 추출 → 컴파일·패키징 | 4.3.2 외부 속성 차이 / 다른 바이트 | Beta-2 외부 속성 차이 / 다른 바이트 |
| --- | ---: | ---: |
| `077 → 077` | 13 / 127 | 14 / 128 |
| `077 → 022` | **0 / 114** | 1 / 115 |
| `022 → 022` | 1 / 115 | **0 / 114** |

- 여섯 결과 모두 클래스 5개와 매니페스트·Maven 파일 3개의 경로·내용이 같았다. 시각은 중앙 57바이트, 로컬 57바이트가 달랐다. 실행 시점에 따라 이 바이트 수와 JAR 해시는 달라질 수 있다.
- 추출 마스크를 `077`로 두고 Maven만 `022`로 바꾸면 두 계열 모두 클래스 5개와 `pom.properties`가 `0600 → 0644`, 디렉터리 7개가 `0700 → 0755`로 바뀌어 센터에 맞는다. 추출 마스크까지 바꾸면 내장 `pom.xml`이 `0700 → 0755`가 된다. 센터 POM이 4.3.2는 `0700`, Beta-2는 `0755`라서 마지막 1건은 방향이 다르다.
- **이 두 모듈에만** 해당 조합을 쓸 수 있다. [전체 권한 분포](jar-modes.md)에는 `0644`·`0664` POM도 있다. 센터의 실제 생성 마스크를 확인한 것이 아니며, 생성 마스크를 바꿔도 XSD 포함 범위는 해결되지 않는다. 유저 기본 설정은 바꾸지 않고 외부에서 접근할 수 없는 별도 작업 폴더의 하위 셸에서만 실행한다.

## 재측정

저장소 루트에서 Python 3.12로 실행한다. 첫 절차는 네트워크나 Maven 없이 기존 파일을 읽는다. [루트 POM 해시](releases.csv), 좌표, 센터 크기·SHA-256을 검사한다. [JAR 입력 제한과 파일 분류](jar-comparison.md)가 적용된다.

```sh
mkdir -p build/phase10/25
work=$(mktemp -d "$PWD/build/phase10/25/compare.XXXXXX")
python3 -m tools.jar_delta --line43 build/phase7/jdk17-43 --line51 build/phase7/jdk17-51 \
  --repository build/phase7/center --output "$work/delta.json"
python3 -m unittest discover -s tests -p 'test_jar_delta.py'
```

`summary.classification`은 전체 일치(`identical`), 파일 내용·경로가 같고 포장만 다름(`archive_only`), 파일 차이(`content`)의 쌍 수다. 0건인 종류는 생략한다. 매니페스트와 서명 파일도 내용이다. `modules`에는 좌표별 양쪽 SHA-256, 파일 차이와 ZIP 필드별 경로를 보존한다. `bytes_delta.different_positions`는 공통 길이의 서로 다른 위치 수에 길이 차이를 더한다. 파일 길이·중앙 시작점·항목 수·순서·경로·로컬 헤더 위치·중앙 가변 필드 길이가 대응하지 않으면 `aligned`는 `null`이며 `summary.aligned_bytes`에서 제외한다. 출력은 입력 밖의 새 `.json`만 허용한다. 종료값 0은 비교 완료, 2는 입력·출력 오류다. 같은 입력으로 두 번 생성한 JSON은 바이트가 같았다.

### 별도 실험 재실행

위 `work` 아래 새 위치를 쓴다. macOS의 `cp -cR`로 오프라인 의존성 캐시만 복제한다. 다음은 Bash 기준이다.

```bash
set -euo pipefail
export JAVA_HOME="$(python3 -m tools.jdks --home 17)" MAVEN_SKIP_RC=1
settings="$PWD/verification/web-sample/settings.xml"
mod=Foundation/org.egovframe.rte.fdl.logging
for n in 43 51; do
  case $n in
    43) rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9 ;;
    51) rev=617153f5854ed707b93a3783f2b95743035460b1 ;;
  esac
  for masks in 077-077 077-022 022-022; do (
    dir="$work/$n-$masks"
    mkdir "$dir" "$dir/home" "$dir/tmp"
    cp -cR "build/phase7/cache-jdk17-$n" "$dir/repo"
    export HOME="$dir/home" TMPDIR="$dir/tmp"
    export MAVEN_OPTS="-Duser.home=$dir/home -Djava.io.tmpdir=$dir/tmp -Duser.timezone=Asia/Seoul"
    umask "${masks%-*}"
    git --git-dir=build/phase5/runtime/objects.git archive "$rev" pom.xml "$mod" |
      tar -xf - -C "$dir" --no-same-permissions
    umask "${masks#*-}"
    build/phase7/apache-maven-3.9.12/bin/mvn -B -o -ntp -s "$settings" -gs "$settings" \
      -Dmaven.repo.local="$dir/repo" -f "$dir/$mod/pom.xml" compile \
      org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
  ); done
done
python3 - "$work" <<'PY'
import sys
from pathlib import Path
from tools import cache, jar_delta, phase2

pins = cache.runtime_pins(phase2.ROOT)
for tree in sorted(Path(sys.argv[1]).glob('*-*-*')):
    target, = tree.glob('Foundation/*/target/*.jar')
    pin, = (p for p in pins if p.relative.name == target.name)
    pair = jar_delta.compare(Path('build/phase7/center') / pin.relative, target)
    if (pair['official']['bytes'], pair['official']['sha256']) != (pin.size, pin.sha256):
        raise ValueError('센터 원장 불일치')
    print(tree.name, pair['classification'], pair['zip']['changed_counts'],
          pair['bytes_delta'], pair['rebuilt']['sha256'])
PY
```
