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

## 12차 08 · 같은 209개를 경로·메서드별로 대조 · 2026-12-29 KST

**11차와 다른 경로는 0개다.** 보관한 `delta.json`(SHA-256 `690066c4d00a09050004aa05aca221d6c6c5a15b8993c7b5e36cb81a94e05e28`)과 양쪽 JAR 해시, 집계, 418개 경로별 `group`·`changes`를 모두 대조했다. `paths`는 그대로 두고 불일치 209개만 `attribution`에 같은 전체 경로로 연결했다. `kinds`는 아래처럼 클래스당 한 번만 센다. 방향은 **센터 → `-g` 조립본**이다.

| 기존 분류 | 경로별 관측 |
|---|---|
| 선언 26 | `AbstractValidationRule$1`, `OperatorConstants$1`–`$24`의 클래스 플래그는 `0x0020` → `0x0030`(`final` 추가). `ExpressionScope.values()`는 `0x0019` → `0x0009`(`final` 제거). |
| 명령 33 | 명령 폭 차이만 관측한 클래스 29, 문자열 적재값 결합 2, 두 유형을 서로 다른 메서드에서 관측한 `SimpleValidationAnnotationHandlerRegistry` 1, 그 밖의 연산 차이 1. |
| 기타 속성 5 | `Exceptions` 1, `InnerClasses` 4. |
| 상수 풀 항목 93 | 86개는 센터에만 있는 `Utf8`(태그 1) 항목이 차이의 전부다. 7개는 조립본에 `Utf8`과 `Class`(태그 7)가 추가됐고 이 중 2개는 센터 쪽에만 있는 `Utf8`도 있다. 디버그용인지 단정하지 않는다. |
| 풀 배치 38 | 항목과 중복 수가 같고 배치가 다르다. 위 표의 `pool_layout`과 같다. |
| 디버그만 14 | 줄 번호만 8, 줄 번호와 지역변수 모두 6. 메서드 이름과 JVM 디스크립터로 나누면 총 22개 메서드다. |

### 명령 차이가 있는 34개 클래스 · 57개 메서드

선언에 먼저 집계한 `ExpressionScope`의 **`values()`가 아닌 `valueOf()`**에도 명령 차이가 있다. `methods`의 키에는 오버로드를 구분할 디스크립터를 붙였다. `bytes`는 메서드의 명령열 길이 쌍이고 `handlers_changed`는 예외 처리 표의 차이다.

- **`ldc_width` 52개:** `ldc_w` → `ldc` 76곳. 참조값과 나머지 명령을 대조하고, 분기 목적지와 예외 범위 시작·끝·처리 위치를 대응하는 명령 위치로 옮겨 비교했다. `HibernatePropertyValidationAnnotationHandler.handleAnnotation`의 예외 표 차이도 이 이동으로 설명된다. `switch`가 있는 메서드는 폭 차이만으로 판정하지 않는다.
- **`string_join` 3개:** `SimpleValidationAnnotationHandlerRegistry`와 `SimpleValidationRuleElementHandlerRegistry`의 `findObjectInApplicationContext`(각 86 → 81바이트), `AbstractInitializableFunction.getResult`(61 → 56바이트). 적재 순서상 두 문자열을 이어 붙인 값이 조립본의 한 문자열과 같고, 각 메서드에서 `ldc`와 `invokevirtual`이 하나씩 줄었다. 문자열 본문은 출력하지 않는다.
- **`operations` 2개:** `ValangParserTokenManager.jjMoveNfa_0`(17,327 → 17,325바이트)와 `ReInitRounds`(30 → 29바이트). 각각 `dup`·`iconst_1`·`isub`·`istore` 계열이 하나씩 줄고 `iinc`가 하나 늘었다. 전자는 예외 처리 표도 달랐다. `removed`·`added`의 키는 16진 명령 코드다. 명령 수 차이는 실행 결과의 판정이 아니다.

### 디버그만 다른 14개

`tables`는 표별로 메서드에서 빠진 행과 추가된 행을 중복 수까지 센다. 행 하나의 값이 바뀌면 양쪽에 하나씩 센다. 줄 번호 표는 17개 메서드에서 6행 제거·26행 추가, 지역변수 표는 6개 메서드에서 4행 제거·5행 추가다. 두 표가 모두 달라진 **같은 메서드**는 `ValidationContextFilter.doFilterInternal` 하나다. 예컨대 `OgnlFunctionExpressionParser$OgnlFunction`은 `evaluate`의 줄 번호와 생성자의 지역변수 표가 달랐다.

이 대조로 센터의 실제 컴파일러 버전·명령이나 동작 동등성이 확인되지는 않는다. 센터 빌드 기록과 대조하기 전까지 원본 재현·배포는 **보류(HOLD)**다.

## 13차 07 · 불일치 209개를 어디서 확인할까

11차의 경로별 결과와 12차의 `attribution`까지 다시 대조해 **변경 0건**을 확인했다. 12차 보관본 SHA-256은 `ce54df33ddd65654a30ad977989c83a6071401a14249eb5d532eb43e67f01c4a`다. 새 `review.by_path`는 불일치한 경로만 담는다. `cause`는 경로당 하나인 대표 차이(**16종**, `review.causes`), `methods`는 그 경로에서 함께 확인할 메서드별 차이다. **175개 경로에서 서로 다른 메서드 634개**를 찾았다. 나머지 34개(클래스 선언 24, 내부 클래스 표 2, 빈 `Utf8` 제거 8)는 메서드 차이를 관측하지 않아 빈 목록으로 둔다.

| 대표 차이 | 경로 | 확인할 내용 |
|---|---:|---|
| 선언 | 25 + 1 | 클래스와 메서드의 플래그 방향은 같은 경로의 `attribution.access_flags`에서 확인한다. |
| 명령 | 29 + 2 + 1 + 1 | 폭, 문자열 결합, 두 종류 공존, 감소 명령 순이다. `ValangParserTokenManager`는 아래 두 위치부터 대조한다. |
| 기타 속성 | 4 + 1 | `InnerClasses_order` 4개는 내부 클래스 행의 값·중복 수가 같고 순서가 다르다. `Exceptions`는 `AbstractFunction$1`의 생성자다. |
| 상수 풀 항목 | 51 + 34 + 1 + 5 + 2 | 빈 `Utf8` 제거 51, 센터 지역변수 표의 이름·서술자와 같은 `Utf8` 제거 34, 두 종류 모두 1, `Class`와 해당 이름 `Utf8` 쌍 추가 5, 쌍 추가와 지역변수 관련 제거 모두 2. 항목의 유일한 용도까지 밝힌 것은 아니다. |
| 풀 배치 | 38 | 구성·중복 수가 같아도 번호가 달라진 메서드는 `pool_reindex`로 찾는다. |
| 디버그만 | 8 + 6 | 줄 번호만, 줄 번호와 지역변수 모두. 행 수는 `attribution.tables`에 있다. |

`review.signals`는 **중복 포함**이다. 상수 풀 번호를 참조값으로 바꿨을 때 명령이 같은 `pool_reindex`는 97개 클래스·443개 메서드다. 명령 차이가 남는 57개 메서드는 `ldc_width` 52, `string_join` 3, `decrement_to_iinc` 2다. 줄 번호 표 149, 지역변수 표 158, 지역변수 타입 표 5, 예외 처리 표 2, 선언 1, 선언된 예외 1개 메서드는 앞 항목과 겹칠 수 있다.

`decrement_sites`에서 `jjMoveNfa_0(II)I`는 양쪽 PC 17245·슬롯 8, `ReInitRounds()V`는 양쪽 PC 11·슬롯 1이다. 첫 opcode 차이에서 같은 슬롯을 읽은 뒤 `dup; iconst_1; isub; istore` 계열이 같은 슬롯의 `iinc -1`로 바뀐 것을 확인했다. 해당 위치의 관측이지 전체 분기·예외 처리나 실행 결과의 동등성 판정은 아니다. 원 컴파일러와 옵션은 미확인으로 남기며 **HOLD**를 유지한다.

## 오프라인 재현

저장소 루트에서 [조립](../recovery/README.md)한 `-g` JAR을 읽는다. 클래스 대조에는 JDK나 재컴파일이 필요 없다. `--baseline`은 11차, `--previous`는 같은 `--baseline` 조건으로 만든 12차 보관본과 대조한다. 불일치하면 종료 1이다. 보관본 없이 새 분석만 할 때는 두 인자를 모두 뺀다. 이때 `baseline_sha256`과 `previous_sha256`은 나오지 않는다.

```bash
set -euo pipefail
mkdir -p build/phase13/07
mise exec python@3.12.16 -- python -B -m tools.validation_delta \
  --assembly build/phase10/integration/assembly \
  --baseline build/phase11/02/delta.json \
  --previous build/phase12/08/delta.json \
  > build/phase13/07/delta.json
jq -e '(.review.by_path|keys)==(.paths|with_entries(select(.value.group!="identical"))|keys)
  and (.review.causes|add)==209 and (.review.causes|length)==16
  and (.review.by_path|map(.methods|length)|add)==634' build/phase13/07/delta.json
```

세 컴파일 옵션과 `javap` 분류를 다시 구할 때는 Python 3.12와 JDK 8에서 [조립용 캐시 준비](../recovery/README.md) 후 실행한다. 이 단계에는 이전 조립 JAR이 필요 없다.

```bash
set -euo pipefail
export JAVA_HOME="$(python3 -m tools.jdks --home 8)"
mkdir -p build/phase12/08
python3 -m verification.runtime.validation.options \
  --repository build/phase7/center --deps build/phase9/03/deps \
  > build/phase12/08/options.json
```

`modes`에는 각 조건의 클래스 목록 해시, `FieldChecks` 해시, major별 일치 수와 `-g` 대비 추가·탈락 경로가 있다. `full_differences`는 각 분류의 클래스 경로 목록이다. 임시 소스와 컴파일 결과는 실행 후 삭제한다. JSON은 로컬 `build/`에만 둔다.
