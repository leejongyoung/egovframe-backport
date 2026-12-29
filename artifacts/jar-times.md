# JAR 기록 시각은 어디서 달라졌나

2026-12-29 KST · **센터 JAR 58개 모두 한 파일 안에 서로 다른 ZIP 시각이 있었다.** JAR마다 가장 많이 나온 시각을 골라 전체 항목에 적용해도 2,249개 중 최대 2,185개만 맞는다. `project.build.outputTimestamp`는 앞으로의 빌드를 일정하게 만드는 데 쓸 수 있지만, 그 설정 하나로 기존 배포본을 재현할 수는 없다.

## 센터와 재빌드의 공통 경로

[기존 JDK 17 · Maven 3.9.12 대조군](jar-comparison.md)의 기본 JAR만 비교했다. 4.3.2는 센터 validation 0.9를 의존성으로 사용해 MVC를 빌드한 **대조군**이다. 0.9 자체는 제외했고 클래스가 없는 JPA·MongoDB 두 JAR은 포함했다. Beta-2의 Maven 버전은 `5.1.0`이다.

| 계열 | JAR 쌍 | 공통 항목 | 중앙 시각 차이 | 로컬 시각 차이 | 센터 JAR별 고정값으로 가능한 최대 일치 | 최소 불일치 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 27 | 979 | 979 | 979 | 946 | 33 |
| 5.1.0-Beta-2 | 31 | 1,270 | 1,270 | 1,270 | 1,239 | 31 |
| 합계 | 58 | 2,249 | 2,249 | 2,249 | 2,185 | 64 |

- 공통 경로는 클래스 1,150개, 리소스 98개, 매니페스트·Maven 메타데이터 174개, 디렉터리 827개다. 재빌드 4.3.2에만 있는 [XSD 9개](source-comparison.md)는 분모에 넣지 않았다. 센터에만 있는 경로는 없다. 전체 SHA-256 일치는 0/58이다.
- 한 JAR **안에서** 중앙 디렉터리와 로컬 헤더가 서로 다른 시각을 기록한 공통 항목은 센터·재빌드 각각 0개였다. 두 헤더의 차이를 더해 4,498건의 별도 원인으로 세지 않는다. 양쪽 모두 공통 항목의 추가 필드 길이가 중앙·로컬에서 전부 0이었다. 단지 추가 필드가 서로 같다는 뜻보다 강하다.
- [ZIP APPNOTE §4.3.7·4.3.12·4.4.6](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)의 DOS 날짜·시각은 1980년 기준, **2초 단위**이며 UTC 오프셋을 담지 않는다. 확장 시각 `0x5455`나 NTFS `0x000a`로 보완할 근거도 없다. 아래 센터 값은 시간대 없는 표시값이다. UTC·KST로 단정하거나 파일 게시 시각으로 읽지 않는다.

### 시각이 갈리는 경로

| 관측 대상 | JAR 안의 시각 종류가 2개 / 3개인 수 | 내장 `pom.xml` | 나머지 공통 항목 |
| --- | ---: | --- | --- |
| 4.3.2 센터 | 26 / 1 | 2026-11-10 09:54:26 ~ 11-16 10:22:36 (18종) | 11-16 17:42:28 ~ 17:42:46 |
| 4.3.2 재빌드 | 22 / 5 | 2026-11-17 17:40:48 (1종) | 12-29 12:24:12 ~ 12:25:00 |
| Beta-2 센터 | 31 / 0 | 2026-09-28 16:44:38 ~ 11-13 13:35:38 (26종) | 11-16 17:41:26 ~ 17:41:50 |
| Beta-2 재빌드 | 28 / 3 | 2026-11-17 17:49:48 (1종) | 12-29 12:24:10 ~ 12:25:10 |

센터의 57개 JAR에서는 `pom.xml` 하나만 다른 시각이다. 나머지 4.3.2 `org.egovframe.rte.fdl.logging`은 POM 1개 외에 클래스 5개와 디렉터리 7개가 `17:42:28`, 디렉터리 4개와 매니페스트·`pom.properties`가 `17:42:30`이다. 따라서 JAR별 최빈값을 사용해도 POM 58개와 이 6개가 남는다. 이는 **중앙 DOS 시각만의 계산상 상한**이지 58개를 다시 빌드한 결과가 아니다.

재빌드 작업 트리의 파일 수정 시각을 `+09:00`으로 표시하고 2초 단위로 내리면, 중앙 DOS 시각과 클래스 **1,150/1,150**, 리소스 **107/107**, 모듈 `pom.xml` **58/58**, `target/maven-archiver/pom.properties` **58/58**이 일치한다. 클래스·리소스는 `target/classes` 기준이며 이 관측에만 추가 XSD 9개가 들어 있다. 생성된 매니페스트와 디렉터리는 제외했다. 현재 파일의 수정 시각과 대조한 결과라 복사·재컴파일 뒤에는 달라질 수 있다. 센터 작업 트리나 그 시각의 출처는 확인하지 못했다.

## `outputTimestamp`와 시간대를 바꾼 패키징 실험

Beta-2 `egovframe-rte-fdl-logging`의 루트·모듈 POM과 컴파일된 `target/classes`를 수정 시각을 보존해 복사했다. 각자 빈 출력 위치에서 Temurin 17.0.21.1, Maven 3.9.12, Maven JAR Plugin 3.4.1의 `jar` 목표만 실행했다. 센터의 19항목 중 18개가 `2026-11-16 17:41:30`, `pom.xml`만 `2026-09-29 09:34:30`이다. [플러그인의 `outputTimestamp`](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html#outputTimestamp) 기본 표현식은 3.4.1 JAR의 `META-INF/maven/plugin.xml`에서도 `${project.build.outputTimestamp}`였다. `Z`는 실험 입력 형식이지 센터가 UTC였다는 뜻이 아니다.

| 입력 | JVM·프로세스 시간대 | 결과 시각 종류 | 센터와 다른 중앙 / 로컬 시각 | 센터와 다른 중앙 / 로컬 순서 |
| --- | --- | ---: | ---: | --- |
| 지정 안 함 | UTC | 3 | 19 / 19 | 없음 / 없음 |
| 지정 안 함 | Asia/Seoul | 3 | 19 / 19 | 없음 / 없음 |
| `2026-11-16T17:41:30Z` | UTC | 1 | 1 / 1 | 다름 / 다름 |
| `2026-11-16T17:41:31Z` | UTC | 1 | 1 / 1 | 다름 / 다름 |
| `2026-11-16T17:41:30Z` | Asia/Seoul | 1 | 1 / 1 | 다름 / 다름 |

- 미지정 시 같은 POM이 UTC에서 `08:49:48`, 서울에서 `17:49:48`로 기록됐다. 클래스 5개와 그 디렉터리 7개도 `03:24:24`와 `12:24:24`로 9시간 달랐다. 새로 생긴 6항목은 실행 시각까지 달라 이 계산에 넣지 않았다.
- 고정한 세 번은 모두 19개 전체가 `17:41:30`으로 기록돼 홀수 초와 시간대 차이가 사라졌다. 세 JAR의 SHA-256은 모두 `8dc10058e3a039bf51ca2bd21d0e7cd195af9de1f2af6eca4808dc728dbd350f`였다. 센터의 `6c0139ca2c12b0fb39fe99dc4977c6437952862f13af87bb3a659e724e8bccc1`과는 다르다.
- 다섯 번 모두 센터 대비 압축 데이터 차이는 0개, 외부 속성 차이는 13개였다. 고정한 경우에는 POM의 기록 시각과 항목 순서도 달랐다. **기존 클래스의 재포장 시험**으로, 독립 소스 빌드·다른 플러그인 버전·전체 계열에서의 재현을 입증하지 않는다. 센터 JAR이나 기존 재빌드 파일의 헤더를 수정하지 않았다.

## 다시 확인하기

저장소 루트에서 Python 3.12로 실행한다. [루트 POM 원장](releases.csv)의 해시와 [센터 원장](build-inputs.json)의 동일 버전 기본 JAR 좌표·크기·SHA-256을 확인한다. `tools.jar_compare.inventory`의 [입력 한계](jar-comparison.md#입력-한계)가 적용된다. 네트워크나 Maven을 사용하지 않는다.

```sh
python3 -m tools.jar_times \
  --line43 build/phase7/jdk17-43 --line51 build/phase7/jdk17-51 \
  --repository build/phase7/center --output build/phase9/07/times.json
python3 -m unittest discover -s tests -p 'test_jar_times.py'
```

태그별 `counts`의 `date_time`·`local_date_time`은 양쪽 비교, `*_header_disagreements`는 한쪽 내부 불일치다. `*_best_fixed_matches`는 JAR별 최빈 항목 수의 합이다. `modules`에 좌표별 해시, `central_times`의 시각별 항목 종류·수, `header_disagreements`의 예외 경로와 `central_extra_ids`·`local_extra_ids`의 식별자별 항목 수가 있다. 추가 필드의 실제 시각 값은 해석하지 않는다. `rebuilt_mtimes`는 `matched`·`different`·`unavailable`을 나누며 0인 항목은 생략한다. 종료값 0은 비교 완료, 2는 인수·입출력·원장 오류다. 실패한 경우 기존 JSON을 새 결과로 쓰지 않는다.

다음은 별도 **패키징 실험**이다. 위 대조군의 플러그인·의존성이 준비된 오프라인 캐시가 필요하다. macOS에서 실행한 예로, 매번 새 작업 폴더에 캐시 사본을 둔다. `cp -cR`은 APFS 복제이며 다른 파일시스템에서는 `cp -R`을 쓸 수 있다.

```sh
set -eu
export JAVA_HOME="$(python3 -m tools.jdks --home 17)"
export PATH="$JAVA_HOME/bin:$PATH"
mkdir -p build/phase9/07
work=$(mktemp -d "$PWD/build/phase9/07/pack.XXXXXX")
cp -cR build/phase7/cache-jdk17-51 "$work/repo"
settings="$PWD/verification/web-sample/settings.xml"
src=build/phase7/jdk17-51
mod=Foundation/org.egovframe.rte.fdl.logging
name=egovframe-rte-fdl-logging
jar=$name-5.1.0.jar
for trial in default-utc default-seoul even-utc odd-utc even-seoul; do
  root="$work/$trial"; dir="$root/$mod"
  mkdir -p "$dir/target"
  cp -p "$src/pom.xml" "$root/"
  cp -p "$src/$mod/pom.xml" "$dir/"
  cp -Rp "$src/$mod/target/classes" "$dir/target/"
  case $trial in *utc) zone=UTC;; *) zone=Asia/Seoul;; esac
  case $trial in
    default*) set -- ;;
    even*) set -- -Dproject.build.outputTimestamp=2026-11-16T17:41:30Z ;;
    odd*) set -- -Dproject.build.outputTimestamp=2026-11-16T17:41:31Z ;;
  esac
  MAVEN_OPTS="-Duser.timezone=$zone" TZ="$zone" \
    build/phase7/apache-maven-3.9.12/bin/mvn -B -o -ntp -s "$settings" -gs "$settings" \
    -Dmaven.repo.local="$work/repo" -f "$dir/pom.xml" "$@" \
    org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
  python3 -m tools.jar_compare \
    --official "build/phase7/center/org/egovframe/rte/$name/5.1.0/$jar" \
    --rebuilt "$dir/target/$jar" --output "$root/compare.json"
  python3 - "$dir/target/$jar" <<'PY'
from collections import Counter
from pathlib import Path
import sys
from tools.jar_compare import inventory

print(Counter(e.date_time for e in inventory(Path(sys.argv[1])).entries.values()))
PY
done
```
