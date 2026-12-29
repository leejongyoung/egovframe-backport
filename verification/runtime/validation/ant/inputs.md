# Validation 0.9 · 보관 입력과 도구 버전 대조

**2026-12-29 KST · 4.3.2 원본 판정 보류(HOLD).** 새 대조에서 소스 줄바꿈, Ant와 직접 `javac` 호출, 같은 업데이트의 JDK 배포판을 각각 바꿔도 클래스 바이트는 418개 모두 같았다. 디버그 옵션을 줄이면 센터 일치가 **209 → 84 → 0개**로 줄어든다. 이 범위에서는 `-g`를 유지한다. 센터 컴파일러나 원본 명령을 식별한 것은 아니다.

## 한 조건씩 바꿔 다시 컴파일하기

아래 [보관 입력](#오프라인-실행)과 [고정 Docker 이미지](../README.md), 같은 `java.version`에 공급자가 다른 JDK 8 두 개가 필요하다. 예시는 macOS의 [Zulu와 Corretto](../../../jdk-vendors.md)다. `tools.jdks`가 이미 Corretto를 골랐다면 첫 경로에 다른 공급자의 JDK를 직접 지정한다. 다운로드하지 않는다.

```sh
mkdir -p build/phase13/08 &&
out=$(mktemp -d build/phase13/08/run-XXXXXX) &&
base=$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8) &&
mise exec python@3.12.16 -- python -B -m verification.runtime.validation.ant.inputs \
  --home "$base" "$PWD/build/phase7/corretto8/Contents/Home" >"$out/paired.json" &&
jq '.paired | {jdks, matches: (.runs | map_values(.identical_classes)),
    changed: (.comparisons | map_values(.changed))}' "$out/paired.json"
```

[대조기](pairs.py)는 보관 기록을 검산한 뒤 새로 여덟 번 컴파일했다. 아래 첫 여섯 쌍은 네트워크가 없는 동일 이미지의 Temurin `1.8.0_504-b01`, 마지막 쌍은 macOS arm64의 Zulu와 Corretto `1.8.0_514-b01`이다. 태그와 센터의 Java 원문은 정규화하지 않았다. 매번 같은 3단계·12개 의존성과 빈 출력 경로를 쓰고, 센터 기본 JAR은 컴파일에 넣지 않았다.

| `paired.comparisons` | 왼쪽 → 오른쪽 (첫 행 외에는 센터 소스) | 두 출력 간 바뀐 클래스 / 418 | 센터 일치 수 |
| --- | --- | ---: | ---: |
| `source` | Ant `debug=true`에서 태그 → 센터 (314개 줄바꿈 차이) | 0 | 209 → 209 |
| `ant_debug` | Ant `debug=true` → `false` | 418 | 209 → 0 |
| `driver_full` | Ant `debug=true` → 직접 `javac -g` | 0 | 209 → 209 |
| `driver_none` | Ant `debug=false` → 직접 `javac -g:none` | 0 | 0 → 0 |
| `javac_default` | `javac -g` → 옵션 생략 | 333 | 209 → 84 |
| `javac_none` | `javac -g` → `-g:none` | 418 | 209 → 0 |
| `jdk_distribution` | 호스트 `javac -g`에서 Zulu → Corretto | 0 | 209 → 209 |

여덟 조건 모두 경로·major는 센터와 418/418개 일치했고, 클래스 트리 해시는 각각 대응하는 과거 `javac` 조건과 같았다. `FieldChecks.class`는 어느 조건에서도 센터와 다르다. `-g`에서 옵션을 생략할 때 바뀐 333개 중 125개는 센터 일치를 잃었고, 208개는 전후 모두 센터와 다르다. 어느 쌍에서도 새 센터 일치는 없었다.

- `paired.jdks`는 이번 실행에서 읽은 값이다. 이미지에서 `java`·`javac` 버전과 Ant의 실제 공급자·런타임 출력을 대조한다. 호스트 두 배포판은 VM 빌드와 부트 클래스 경로도 달라질 수 있다. 호스트와 이미지를 비교해 업데이트 하나의 효과로 해석하지 않는다.
- `runs`의 `identical_classes`는 **센터**와 일치한 수, `comparisons`의 `changed`는 **두 재컴파일본끼리** 바뀐 수다. `changed_paths`에는 센터 일치로 바뀐 `gained_vs_center`, 일치를 잃은 `lost_vs_center`와 두 번 다 센터와 다르지만 서로도 다른 경로(`changed_both_unmatched`개)가 포함된다. `field_checks_changed`도 두 출력 사이의 차이다.
- `same_tree_as_historical_mode`는 지정한 과거 `javac` 조건과 트리 해시만 대조한다. 기존 JSON의 JDK 누락을 이번 실행값으로 메우지 않는다. `recompiled=true`여도 원본 명령·공식 재현성·배포 승인을 뜻하지 않는다. 클래스 경로나 major, 입력, JDK 대조 또는 컴파일 실패는 종료 1이고, 바이트 차이는 측정값으로 남긴다.

## 서로 다른 버전 표기의 출처

| 자료 | 확인한 표기 | 대조 범위 |
| --- | --- | --- |
| [PavLab 보관본](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | Apache Ant 1.7.0, Apple `1.5.0_13-119` | 센터 기본 JAR과 클래스 418개는 같지만 Git 리소스 10개 중 6개는 다르다. |
| [Ant](https://repo.maven.apache.org/maven2/org/apache/ant/ant/1.7.0/ant-1.7.0.jar)·[Launcher](https://repo.maven.apache.org/maven2/org/apache/ant/ant-launcher/1.7.0/ant-launcher-1.7.0.jar) | 두 도구 JAR 모두 Apache Ant 1.7.0, Apple `1.5.0_06-68`. Ant 내부 `version.txt`는 `1.7.0`, `December 13 2006` | [기존 크기·해시](../README.md)와 일치한다. `Created-By`는 **도구를 포장한 환경**이지 validation 실행 JDK가 아니다. |
| 센터 [기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)·[소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) | 각각 Maven JAR Plugin 3.4.1·`Build-Jdk-Spec: 17`, Plexus Archiver·Sun `1.6.0_02-b06` | 두 매니페스트만으로 클래스의 컴파일 JDK나 원본 명령을 알 수 없다. |
| [Ant 재구성](./__main__.py) | [이전 관측](../README.md)은 Linux aarch64, Temurin `1.8.0_504-b01` | 보관 JSON에서 확인한 것은 이미지 식별자와 [빌드 파일](build.xml) 해시다. JDK 출력은 표준 오류로만 나가 `runtime_version_in_report`는 `null`이다. 이미지 내용은 재검사하지 않았다. |
| [별도 조립](../build.py)·[옵션 기록](../options.md) | `javac 1.8.0_514` | 영수증과 옵션 기록의 버전이 같고 [모듈 복원 기록](../../recovery/module-results.json)의 JDK와도 맞는다. JDK 실행 파일의 해시 증명은 아니다. |

[공개 포크](https://github.com/astubbs/spring-modules/tree/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation)의 Ant 릴리스 속성은 0.9지만 모듈 POM은 0.8이다. 포크와 센터 Java 314개는 경로가 같고 모두 줄바꿈만 다르다. 두 실험의 파일별 단계도 같다. 일반 246개는 `source=target=1.3`, tiger 67개는 1.5, `ValidatorNamespaceHandler` 1개는 1.3이다. [4.3.2 Git 모듈](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation)에는 이 Java가 없다.

[공통 Ant](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/common-build/common-targets.xml)의 기본값은 `modern`, `debug=true`, `optimize=false`, `deprecation=false`다. [Ivy 직접 선언](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/ivy.xml) 21개 중 재컴파일용 JAR 12개의 버전과 고정 해시를 대조했다. 나머지 9개는 `ivy_omitted`에 따로 표시한다. 당시의 Ivy 해석 결과나 JDK 5 부트 클래스 경로를 복원한 것은 아니다.

| 조건 | 센터 바이트 일치 / 418 | `-g` 대비 새 일치 / 탈락 |
| --- | ---: | ---: |
| Ant 재구성 기록 | 209 | 0 / 0 |
| `javac -g` 조립본 | 209 | 기준 |
| `javac` 기본값 기록 | 84 | 0 / 125 |
| `javac -g:none` 기록 | 0 | 0 / 209 |

Ant 기록과 `-g` 조립본의 클래스 트리 해시는 `d599968c103153f3604cdfa17295cd8a06a7315c2a8f40b180a64b43a5506a63`이다. 센터와 `-g` 클래스 원문을 다시 대조했다. Ant·기본값·`-g:none`의 임시 클래스는 보존하지 않아 기록의 경로·집계만 검산했다. 어느 조건도 `FieldChecks.class`가 센터와 같지 않다.

## 오프라인 실행

저장소 루트에서 [읽기 전용 대조 입력](../README.md)과 이전 실행 기록이 필요하다. [검사기](inputs.py)는 도구 실행·다운로드·재컴파일 없이 결과를 표준 출력으로 보낸다.

```sh
mise exec python@3.12.16 -- python -B -m verification.runtime.validation.ant.inputs
```

- 기본 경로: `--source build/phase9/12/pristine43`, `--repository build/phase7/center`, `--historical build/phase9/01`, `--assembly build/phase9/03`, `--deps build/phase9/03/deps`, `--ant-dir build/phase11/01`(`tools/`·`report.json`), `--variants build/phase10/02/options.json`.
- [센터 원장](../../../../artifacts/build-inputs.json), [릴리스·PavLab](../recipe.py), 도구 및 복원 기록의 기존 핀을 쓴다. `report.json`과 `options.json`의 SHA-256은 **이번에 보관본 기준으로 고정**했다. `records_sha256`에 영수증과 함께 표시한다. 기록 교체를 탐지하기 위한 값이지 독립 서명이 아니다.
- 종료 0은 보관 입력과 기록의 대조 성공일 뿐이다. 파일 누락·핀 불일치·단계나 결과 경로 불일치는 종료 1이다. 센터 빌드 명령, 당시 도구 원본과 조립 절차가 확인될 때까지 `original_center_command_verified=false`다.
