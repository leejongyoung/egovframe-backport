# Validation 0.9 · 디버그 옵션별 센터 클래스 대조

**`-g`에서 209/418개가 센터와 바이트까지 같았다.** `javac` 기본값으로 바꾸면 그중 125개를 잃고, `-g:none`으로 바꾸면 209개를 모두 잃었다. 두 경우 모두 새로 일치한 경로는 없었다. 따라서 이 세 조건 중에서는 [기존 조립](../recovery/README.md)의 `-g`를 유지한다. 나머지 209개 차이는 디버그 정보를 줄여서 해결되지 않았다.

## 2026-12-29 KST 실측 · macOS arm64, javac 1.8.0_514

[센터 0.9 소스와 기본 JAR](../../../artifacts/validation-inputs.md)을 [고정 크기·SHA-256](../../../artifacts/build-inputs.json)으로 확인했다. 세 번 모두 클래스 **경로와 경로별 major가 418/418개 일치**했다. 아래 분자는 압축을 푼 `.class` 전체 바이트가 같은 수다. `FieldChecks.class`는 센터 13,603바이트와 세 경우 모두 달랐다.

| 조건 | major 47 | major 49 | 전체 일치 | FieldChecks 크기(바이트) |
|---|---:|---:|---:|---:|
| `-g` (`full`) | 176/350 | 33/68 | 209/418 | 13,567 |
| 옵션 생략 (`default`) | 54/350 | 30/68 | 84/418 | 10,779 |
| `-g:none` (`none`) | 0/350 | 0/68 | 0/418 | 9,473 |

[컴파일 단계](build.py)는 매번 빈 출력 디렉터리에서 시작한다. 센터 Java 314개를 줄바꿈이나 생성 파서까지 그대로 두고, [릴리스 소스 구분](../../../artifacts/validation-sources.md)에 따라 `-source`와 `-target`을 함께 1.3(246개) → 1.5(67개) → 1.3(핸들러 1개)으로 지정했다. JDK, 컴파일 전용 JAR 12개의 순서와 해시, UTF-8, `-proc:none`, 빈 소스·확장·endorsed 경로를 고정했다. 센터 기본 JAR은 비교에만 썼다. 옛 부트 클래스 경로를 복원하지 않아 JDK 8의 관련 경고가 나온다.

## `-g`에서 바이트가 다른 209개

[비교 도구](options.py)는 양쪽을 같은 JDK의 `javap -p -s -constants -c`로 읽는다. `Compiled from` 줄을 제외한 **텍스트**만 아래와 같이 분류했다. 클래스 파일은 수정하거나 다시 조립하지 않는다.

| 분류 (`full_differences`) | 수 | 관측 예 |
|---|---:|---|
| `listing_equal` | 55 | `AbstractJpaAnnotationHandler` 등은 출력이 같다. 이 출력에 없는 속성까지 같다는 뜻은 아니다. |
| `pool_indices_only_in_listing` | 94 | `FieldChecks` 등은 참조 대상 주석을 유지하고 명령의 상수 풀 번호와 정렬 공백만 무시하면 출력이 같다. |
| `code_listing_differs` | 33 | 선언은 같지만 위 비교 후에도 차이가 남는다. `AnnotationBeanValidationConfigurationLoader`의 `Validatable` 참조는 센터가 `ldc_w #10`, 재컴파일본이 `ldc #10`이다. |
| `declarations_differ` | 27 | 클래스·멤버 선언 또는 디스크립터가 다르면 먼저 이쪽에 넣었다. `ExpressionScope.values()`는 센터에만 `final`이 있고, `OperatorConstants$1` 클래스는 재컴파일본에만 `final`이 있다. |

이 분류는 공개 API에 한정하지 않는다. 비공개 멤버, 내부 클래스와 선언 순서도 포함한다. 출력 일치를 바이트 일치나 동작 호환으로 합산하지 않는다. 원 컴파일러·정확한 옵션을 식별하거나 4.3.2 원본 빌드와 배포 보류 판정을 바꾸는 근거도 아니다.

## 오프라인 재현

저장소 루트, Python 3.12와 JDK 8에서 [조립용 캐시 준비](../recovery/README.md) 후 실행한다. 이전에 만든 클래스나 조립 JAR은 필요 없다.

```bash
set -euo pipefail
export JAVA_HOME="$(python3 -m tools.jdks --home 8)"
mkdir -p build/phase10/02
python3 -m verification.runtime.validation.options \
  --repository build/phase7/center --deps build/phase9/03/deps \
  > build/phase10/02/options.json
```

`modes`에는 각 조건의 클래스 목록 해시, `FieldChecks` 해시, major별 일치 수와 `-g` 대비 추가·탈락 경로가 있다. `full_differences`는 각 분류의 클래스 경로 목록이다. 임시 소스와 컴파일 결과는 실행 후 삭제한다. JSON은 로컬 `build/`에만 둔다.
