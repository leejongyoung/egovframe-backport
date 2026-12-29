# 같은 소스에서 두 번 만든 기본 JAR 비교

**2026-12-29 KST · macOS arm64 · Maven 3.9.16**에서 각 계열의 Foundation 로깅 모듈을 두 번씩 패키징했다. 네 실행 모두 종료 코드 0이고 계열별 두 파일의 전체 SHA-256이 같았다. **두 로컬 빌드 사이의 일치**다. [센터 배포본 대조](../../artifacts/jar-comparison.md)나 전체 프로젝트의 성공 건수에 더하지 않는다.

| 원본 태그 · JDK | 단일 모듈 `artifactId` | 기본 JAR 한 개의 크기 | 두 실행 공통 SHA-256 |
| --- | --- | ---: | --- |
| `v4.3.2-Final` · 1.8.0_514 | `org.egovframe.rte.fdl.logging` | 7,722 B | `b115d8646197cd736905b64085b23cf2e7ba8e0e0d38f1cc3b44159a32b020b2` |
| `v5.1.0-Beta-2` · 17.0.21.1 | `egovframe-rte-fdl-logging` | 7,975 B | `f68890ebf39ccabf16ad88c082927ace1e46a910708dc9dd55a4cb3252701fed` |

각 파일에서 클래스 5개, 메타데이터 3개를 읽었다. 매니페스트의 생성 도구는 Maven JAR Plugin 3.5.0이고 ZIP 중앙 디렉터리의 모든 항목 시각은 `2026-01-01 00:00:00`이었다. 이는 비교를 위해 지정한 값이지 커밋·릴리스·실제 빌드 시각이 아니다.

## 전체 비교 · 2026-12-29 KST

| 입력 | macOS arm64 두 번 | Linux arm64 두 번 | macOS ↔ Linux | 판정 |
| --- | ---: | ---: | ---: | --- |
| 4.3.2 Git 원본 | 27/28 | 27/28 | 27/28 | 네 실행 모두 MVC 컴파일 실패. 양쪽 누락은 일치에서 제외 |
| 4.3.2 독립 재컴파일 파생본 | 28/28 | 미실행 | 미실행 | 두 번 모두 패키징 성공. 원본 대체 불가 |
| 5.1 Beta-2 Git 원본 | 31/31 | 31/31 | 31/31 | 네 실행 모두 성공 |

분모는 기본 JAR의 수, 분자는 같은 좌표에서 전체 SHA-256이 같은 수다. 네이티브에서는 `package`, [격리 컨테이너](container/README.md)에서는 계열별로 `package`와 `verify`를 사용했다. 시험은 생략했다. 파생본은 매번 컴파일한 418개 클래스의 조립 영수증도 일치했다.

처음에는 플랫폼 간 비교 가능한 58개 모두 압축 해제한 내용은 같아도 전체 해시가 달랐다. ZIP에서 관찰한 차이는 `external_attr`뿐이었다. 내장 POM·리소스의 권한이 `0600/0700`과 `0644/0755`로 달랐다. 이전에 시험에 쓴 5.1 트리에는 달라진 Excel 시험 데이터도 18개 있었다. 최종 비교에서는 **동일 Git 아카이브를 다시 풀어** 두 계열의 원본 파일 1,416개·1,655개와 실행 비트를 각각 대조하고, 컨테이너의 소스 복사 단계에서 권한을 맞췄다. ZIP을 사후 편집하지 않았다.

두 플랫폼에서 각각 `a`와 `b`를 대조한 뒤 아래처럼 같은 계열의 첫 번째 실행끼리 대조한다. Linux의 `--pair` 경로는 실제 실행에 맞춘다.

```sh
python3 - <<'PY'
from pathlib import Path
from tools.repeat_build import compare
root = Path('build/phase9')
for n in (43, 51):
    result = compare(f'line{n}', root / f'11/full{n}/a/source', root / f'12/line{n}/a/source')
    print(n, {k: v for k, v in result.items() if k != 'jars'})
PY
```
## 로컬 실행

저장소 루트에서 Python 3.12, Git, Maven 3.9.16을 사용한다. [4.3.2](line43.md)와 [5.1 Beta-2](line51.md)의 원본 빌드용 Git 객체와 전용 Maven 캐시가 필요하다. `build/phase5/runtime/objects.git`이 기본 Git 경로이며 다른 보관본은 `--objects`로 지정한다. 캐시가 없으면 해당 계열 문서의 온라인 준비 절차를 별도 경로에서 먼저 수행한다. 사용자 `~/.m2`나 센터 validation JAR을 넣은 대조군 캐시는 사용하지 않는다.

```sh
# 빠른 확인: 각각 한 모듈만 두 번 빌드한다.
JAVA_HOME=$(python3 -m tools.jdks --home 8) python3 -m tools.repeat_build \
  --line line43 --repository build/phase7/maven43 \
  --module org.egovframe.rte.fdl.logging --work build/phase9/11/logging43
JAVA_HOME=$(python3 -m tools.jdks --home 17) python3 -m tools.repeat_build \
  --line line51 --repository build/phase7/maven51 \
  --module egovframe-rte-fdl-logging --work build/phase9/11/logging51

# 전체 비교: --module을 생략한다. 각 명령은 독립적으로 실행한다.
JAVA_HOME=$(python3 -m tools.jdks --home 17) python3 -m tools.repeat_build \
  --line line51 --repository build/phase7/maven51 --work build/phase9/11/full51
JAVA_HOME=$(python3 -m tools.jdks --home 8) python3 -m tools.repeat_build \
  --line line43 --repository build/phase7/maven43 --work build/phase9/11/full43
```

`--work`는 입력과 분리된 `build/` 아래 **없는 경로**여야 한다. 재실행할 때 새 이름을 지정한다. `--module`은 `-pl :artifactId`로 선택하고 다른 모듈을 함께 빌드하지 않는다. 따라서 다른 reactor 모듈이 필요한 경우에는 전체 비교를 쓴다. 전체 분모는 POM 전용 프로젝트를 제외한 4.3.2의 28개, Beta-2의 31개다. 4.3.2에서는 [원본 MVC의 FieldChecks 컴파일 실패](line43.md)를 숨기기 위해 모듈을 빼거나 클래스를 보충하지 않는다. 같은 실패가 반복돼도 성공이 아니다.

## 4.3.2 파생본의 독립 재컴파일

[독립 조립](recovery/README.md)에서 컴파일 전용 의존성 12개를 준비한 뒤 아래 명령을 사용한다. 이미 컴파일한 클래스나 조립 JAR은 입력으로 쓰지 않는다. 각 실행에서 Git 원본 검사를 마친 다음, 센터 소스 JAR의 Java 314개를 별도 디렉터리에서 컴파일하고 리소스가 검증된 클래스 418개를 해당 트리에만 보충한다.

```sh
JAVA_HOME=$(python3 -m tools.jdks --home 8) python3 -m tools.repeat_build \
  --line line43 --repository build/phase7/maven43 --work build/phase9/11/derived43 \
  --rebuild-validation build/phase9/03/deps --center build/phase7/center
```

`comparison=derived-validation-builds`는 두 조립 기록(`validation`)까지 대조한다. 두 원본 빌드의 결과(`independent-builds`)를 이 파생 결과로 보완하거나 원본의 성공으로 집계하지 않는다.

## 입력과 격리 범위

- [릴리스 원장](../../artifacts/releases.csv)의 커밋에서 Git 대체 객체와 자동 줄바꿈 변환을 끄고 `git archive`를 만든다. `a/source`, `b/source`에 따로 풀고 두 트리 모두 Git의 파일별 blob ID와 실행 비트, 루트 POM SHA-256을 대조한다. 위 실행에서 원본 파일은 각각 1,416개와 1,655개였다. 전체 커밋·트리 ID와 아카이브 SHA-256은 `result.json`의 `source`에 기록한다.
- 빌드 대상 좌표가 캐시에 이미 있거나 캐시에 심볼릭 링크가 있으면 중단한다. 해당 계열 `spring-core`가 있어야 하고, 캐시에 있는 [체크섬 원장](../../artifacts/checksums.csv)의 확인 가능 JAR을 대조한다. 두 로깅 사례의 대조 건수는 각각 29개와 39개다. Maven 플러그인 등 나머지 파일의 출처까지 인증한 것은 아니다.
- 첫 실행 전에 두 전용 `repository`에 캐시를 각각 복사한다. 상대 경로 순서로 파일명·NUL·SHA-256 바이트를 묶은 지문과 파일 수가 일치해야 진행한다. 홈과 임시 경로도 분리한다. 공통 [Maven 설정](../web-sample/settings.xml)을 사용자·전역 설정으로 지정하고 `-o -B -ntp -fae -Dmaven.test.skip=true -Dmaven.javadoc.skip=true clean package`를 실행한다. 시험·Javadoc·설치·배포 검증이 아니다.
- Maven 프로세스에 `umask 022`, UTC, `-Dproject.build.outputTimestamp=2026-01-01T00:00:00Z`를 적용한다. 모든 플러그인이 이 값을 사용한다는 보장은 없다. 같은 호스트의 도구와 OS를 공유하며 Maven의 오프라인 모드가 모든 네트워크 접근을 차단하지는 않는다. 네트워크를 끈 별도 실험은 [컨테이너 절차](container/README.md)를 따른다.

## 결과 읽기

[실행기](../../tools/repeat_build.py)는 첫 Maven 빌드가 실패해도 두 번째 실행을 별도로 시도한다. `result.json`에는 실행별 종료 코드(`builds`의 순서는 `a`, `b`), 기대 수 `expected`, 실제 비교 수 `compared`, 전체 SHA-256 일치 `identical`, 차이 `different`, 한쪽 이상 누락 `missing`을 남긴다. `jars`에서 좌표별 양쪽 해시·크기와 `missing-left`·`missing-right`·`missing-both`를 구분한다. 차이가 나면 비압축 항목 종류와 ZIP 차이를 별도로 본다. 기본 파일명과 내장 POM을 확인하므로 소스·Javadoc·시험 JAR로 누락을 대신하지 않는다.

종료 코드 `0`은 두 빌드가 같은 도구 버전으로 성공하고 선택한 기본 JAR이 모두 일치한 경우다. `1`은 빌드 실패·차이·누락, `2`는 입력·실행 환경·대조 오류다. `2`이면 새 비교 결과로 쓰지 않는다. 로그(`a/package.log`, `b/package.log`)·원본·캐시·생성 파일은 작업 디렉터리에만 둔다. 이 결과는 다른 환경에서의 반복 가능성이나 센터의 빌드 출처를 증명하지 않는다.
