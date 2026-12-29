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

## `-g`에서 바이트가 다른 209개 · `javap` 출력

[비교 도구](options.py)는 양쪽을 같은 JDK의 `javap -p -s -constants -c`로 읽는다. `Compiled from` 줄을 제외한 **텍스트**만 아래와 같이 분류했다. 클래스 파일은 수정하거나 다시 조립하지 않는다.

| 분류 (`full_differences`) | 수 | 관측 예 |
|---|---:|---|
| `listing_equal` | 55 | `AbstractJpaAnnotationHandler` 등은 출력이 같다. 이 출력에 없는 속성까지 같다는 뜻은 아니다. |
| `pool_indices_only_in_listing` | 94 | `FieldChecks` 등은 참조 대상 주석을 유지하고 명령의 상수 풀 번호와 정렬 공백만 무시하면 출력이 같다. |
| `code_listing_differs` | 33 | 선언은 같지만 위 비교 후에도 차이가 남는다. `AnnotationBeanValidationConfigurationLoader`의 `Validatable` 참조는 센터가 `ldc_w #10`, 재컴파일본이 `ldc #10`이다. |
| `declarations_differ` | 27 | 클래스·멤버 선언 또는 디스크립터가 다르면 먼저 이쪽에 넣었다. `ExpressionScope.values()`는 센터에만 `final`이 있고, `OperatorConstants$1` 클래스는 재컴파일본에만 `final`이 있다. |

이 분류는 공개 API에 한정하지 않는다. 비공개 멤버, 내부 클래스와 선언 순서도 포함한다. 출력 일치를 바이트 일치나 동작 호환으로 합산하지 않는다. 원 컴파일러·정확한 옵션을 식별하거나 4.3.2 원본 빌드와 배포 보류 판정을 바꾸는 근거도 아니다.

## 같은 418개를 클래스 파일에서 대조 · 2026-12-29 KST

**전체 바이트 일치 209개, 디버그 표만 다른 14개, 그 밖의 차이 195개**다. 특히 `javap` 출력이 같던 55개 중 41개는 디버그 표만의 차이로 볼 수 없다. [클래스 대조 도구](../../../tools/validation_delta.py)는 [센터 입력](../../../artifacts/build-inputs.json)의 크기·SHA-256과 [조립 기록](../recovery/module-results.json)의 `javac` 입력 JAR SHA-256을 확인한 뒤 같은 418개 경로를 비교한다. 센터는 `0a777ae0…`, `-g` 조립본은 `b3c06ac9…`다. Maven이 다시 포장한 출력 JAR과 구분한다.

아래 행은 이전 `full_differences`의 경로 목록이고 열은 새 `groups`다. 여러 차이가 있으면 왼쪽부터 하나만 센다. 바이트가 같은 209개는 표에서 뺐다.

| `javap` 분류 | 선언 | 명령 | 기타 속성 | 상수 풀 항목 | 풀 배치 | 디버그만 | 합계 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `listing_equal` | 0 | 0 | 2 | 39 | 0 | 14 | 55 |
| `pool_indices_only_in_listing` | 0 | 0 | 2 | 54 | 38 | 0 | 94 |
| `code_listing_differs` | 0 | 33 | 0 | 0 | 0 | 0 | 33 |
| `declarations_differ` | 26 | 0 | 1 | 0 | 0 | 0 | 27 |
| **합계** | **26** | **33** | **5** | **93** | **38** | **14** | **209** |

- **선언 `declarations`**: 클래스 헤더 25개, 메서드 선언 1개(`ExpressionScope`). `javap`의 나머지 선언 차이 1개는 `AbstractFunction$1`의 `Exceptions` 속성이다.
- **명령 `instructions`**: `Code` 내부 명령 바이트가 다른 128개 중 상수 풀 번호를 참조값으로 바꿔도 34개가 달랐다. `ExpressionScope` 1개를 선언에 먼저 세어 이 열은 33개다. 명령 폭·분기 거리·패딩은 유지했다. `HibernatePropertyValidationAnnotationHandler`와 `ValangParserTokenManager`는 예외 처리 표도 달랐다. 명령 차이 없이 스택·지역 슬롯 한도나 예외 처리 표로 먼저 분류된 경우(`code_structure`)는 없다.
- **기타 속성 `metadata`**: `Exceptions` 1개와 `InnerClasses` 4개다. 선언된 예외 목록과 `Code` 내부 예외 처리 표는 별개다.
- **상수 풀 `pool_entries` / `pool_layout`**: 참조를 따라 태그·값·중복 수를 비교했다. 93개는 항목 구성이 달랐고, 38개는 구성이 같아도 풀 바이트가 달랐다. 둘 다 디버그 표 차이가 동반될 수 있다. `FieldChecks`는 전자다. 명령의 상수 풀 참조값은 같지만 번호가 달랐고, `LineNumberTable`과 `LocalVariableTable`도 달랐다. 상수 풀에는 디버그용 문자열도 있어 구성 차이만으로 실행 내용이 바뀌었다고 볼 수 없다.
- **디버그만 `debug_only`**: 상수 풀까지 같고, 줄 번호 표만 다른 8개와 줄 번호·지역변수 표가 다른 6개다. 이 밖에 분류되지 않은 배치 차이(`other_layout`)는 없다.

`paths`에는 모든 경로의 분류와 중복 포함 차이(`changes`)가 있다. 예컨대 전체에서 풀 바이트 차이 169개, 풀 항목 구성 차이 128개, 줄 번호 표 차이 109개, 지역변수 표 차이 119개, 지역변수 타입 표 차이 5개다. 속성 중 `Signature`·`ConstantValue`·`SourceFile`·`Exceptions`·`EnclosingMethod`·`InnerClasses`·지역변수 표 두 종류는 상수 풀 참조를 풀고 나머지 일반 속성은 원문 바이트로 비교한다. 해석하지 않은 속성에 포함된 번호의 참조 대상까지 같다는 뜻은 아니다. **동작 동등성·원 빌드 재현·재배포 적합성을 판정하지 않으며 보류(HOLD)를 유지한다.**

## 오프라인 재현

저장소 루트에서 [조립](../recovery/README.md)한 `-g` JAR을 읽는다. 아래는 실측 디렉터리다. 클래스 대조에는 JDK나 재컴파일이 필요 없다.

```bash
set -euo pipefail
mkdir -p build/phase11/02
mise exec python@3.12.16 -- python -m tools.validation_delta \
  --assembly build/phase10/integration/assembly \
  > build/phase11/02/delta.json
```

세 컴파일 옵션과 `javap` 분류를 다시 구할 때는 Python 3.12와 JDK 8에서 [조립용 캐시 준비](../recovery/README.md) 후 실행한다. 이 단계에는 이전 조립 JAR이 필요 없다.

```bash
set -euo pipefail
export JAVA_HOME="$(python3 -m tools.jdks --home 8)"
mkdir -p build/phase10/02
python3 -m verification.runtime.validation.options \
  --repository build/phase7/center --deps build/phase9/03/deps \
  > build/phase10/02/options.json
```

`modes`에는 각 조건의 클래스 목록 해시, `FieldChecks` 해시, major별 일치 수와 `-g` 대비 추가·탈락 경로가 있다. `full_differences`는 각 분류의 클래스 경로 목록이다. 임시 소스와 컴파일 결과는 실행 후 삭제한다. JSON은 로컬 `build/`에만 둔다.
