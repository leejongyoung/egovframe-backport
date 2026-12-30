# 4.3.2 MVC 클래스 29개: 센터 배포본과 다섯 대조군

**2026-12-30 KST · 비공개 · HOLD.** 센터 MVC와 대조군은 같은 경로의 클래스 **29개 모두 SHA-256이 다르다**. 그러나 상수 풀 번호와 명령 폭을 해석하고도 명령열 차이가 남는 것은 **2개 클래스의 3개 메서드**다. 그중 하나는 센터에만 있는 비공개 합성 메서드다. `public`·`protected` 필드 24개와 메서드 168개는 이름·서술자·접근 플래그가 일치한다. 전부 디버그 정보 차이도, 실행 동작의 동등성 증명도 아니다.

## 무엇을 비교했나

[원장](build-inputs.json)의 센터 MVC를 기준으로, [13차 부분 빌드](fieldchecks.md#5-원본-mvc-소스에서-jar까지-오프라인으로-대조하기) 두 건과 14차 조립 리액터 한 건, [14차 전체 반복 빌드](reproduction43.md)의 파생본 두 건을 비교했다. `center`는 **센터 validation 의존성을 사용한 로컬 빌드**이지 센터 MVC가 아니다. 다섯 대조군끼리는 클래스 경로와 압축 해제 바이트가 29/29 일치해 아래 분석을 공통으로 적용했다.

| MVC 4.3.2 JAR | validation 0.9 공급 조건 | JAR SHA-256 |
|---|---|---|
| `official` | 센터 배포 MVC, 빌드 입력 미확정 | `400383d531467c826bf5a411a273fae92d0180e276f5734056952f8d6610882b` |
| `center` | 13차 센터 기본 JAR 의존성 | `2fea2695f50a7b1064dad98fe14a58e6ec9beace41db7432f4e4572dd095fde6` |
| `subset` | 13차 FieldChecks 5개 클래스 의존성 | `dc2eeb48f8bb581c6c8ce6cce946b1a2c541c9532aefe701596cd69103af3fdd` |
| `reconstructed` | 14차 로컬 조립 클래스 418개를 보충한 리액터 | `f7049d757718953e448bde7f395bfd25a456c54230e4d6b63a57d5e66bf6aee9` |
| `repeat_a`, `repeat_b` | 14차 독립 조립 파생본 두 번 | `cba44398630c5220d1ed7b7574c1586a9d1459dea7081eecf19aabb740e7cffe` |

부분 빌드와 조립 리액터의 `original`은 모두 Maven 종료 1, MVC 미생성이다. 대조군은 JDK 8u514·Maven 3.9.16에서 시험을 생략한 `package` 결과다. 대조군의 성공은 원본 복원이나 회귀 시험 통과가 아니다.

## 같은 MVC 출력이 가리는 `FieldChecks` 선택

13차 원본과 두 부분 빌드의 `maven.log`·선택 모듈·전용 캐시·JAR을 [15차 국소 컴파일 기록](fieldchecks.md#같은-이름의-jar-중-javac가-읽은-fieldchecks-확인)과 연결했다. **일반 Maven 로그에는 클래스 로드 경로가 없다.** 아래 마지막 열만 `javac -verbose`로 직접 관측한 선택이다. 센터가 사용한 빌드 명령·의존성은 아직 모른다.

| 13차 조건 | validation 0.9 JAR SHA-256 앞 12자리 | Maven에서 확인한 내용 | 15차 독립 `javac`의 `FieldChecks.class` SHA-256 앞 12자리 |
|---|---|---|---|
| `original` | `08e6fd34871b` | Git 리소스 10개, 클래스 0개. `-am`으로 먼저 만들었지만 `RteFieldChecks.java` 21·43행 실패 | 해당 JAR은 15차 경로에 없었다. 두 공급 JAR을 모두 뺀 `missing`은 같은 두 행에서 실패 |
| `center` | `0a777ae009f7` | validation 모듈 제외, 센터 의존성 캐시 | 단독과 `center-first`에서 `6d2c7b35fe57` |
| `subset` | `db06060530c2` | 같은 모듈 제외, 5개 클래스만 담은 별도 캐시 | 단독과 `subset-first`에서 `29a28247118e` |

성공한 네 국소 컴파일에서 `RteFieldChecks.class`는 모두 `6b3a46f1e246…`, `RteGenericValidator.class`는 `ba1d1d6cff47…`였다. 다른 상위 클래스를 읽어도 출력은 같다. 국소 컴파일의 `RteFieldChecks.class`를 Maven 부분 빌드(`176da51a4786…`)나 센터 MVC(`92ab4b673edf…`)의 산출물로 세지 않는다. 두 공급 JAR의 **순서 교환**은 앞 JAR에 클래스가 없어 뒤에서 찾는 **후순위 선택**과도 다르다.

## 명령과 선언에 남은 차이

비교 방향은 센터 → 대조군이다. 클래스 버전은 양쪽 모두 52.0이다. 클래스 헤더와 필드 89개는 일치하며 메서드는 219 → 218개, 본문은 212 → 211개다. 제네릭 `Signature`, 선언 예외, `ConstantValue`, 런타임 표시 애너테이션 차이는 없다.

* `SimpleUrlAnnotationHandlerMapping.remappingUrls(String[])`: 대조군은 반환 직전 `checkcast [Ljava/lang/String;`를 연속 두 번 수행한다. 0부터 센 명령 번호 48의 두 번째 검사를 빼면 앞뒤 명령과 참조 대상이 일치한다. 선언 차이는 없다.
* `EgovSubmitTokenException$Reason`: 센터의 `private static synthetic`(`0x100a`) `$values()`가 대조군에는 없다. 센터 `<clinit>`의 28번 `invokestatic` 자리에 `$values()` 본문에서 끝의 `areturn`만 뺀 명령열이 그대로 들어갔다. 두 방식 모두 열거 상수 4개를 배열에 넣는 형태다. 삭제된 본문에 딸린 한도·예외 표 기록도 사라진다. **공통 메서드**의 스택·지역변수 한도, 예외 처리 대상과 검증 프레임에는 차이가 없다.

나머지 공통 본문 중 **181개**는 상수 풀 번호만 달라지고 **9개**는 `ldc_w` → `ldc`로 짧아졌다. `EgovRestExceptionHandler` 8개 메서드의 30곳, `EgovCookies$Builder.canonicalSameSite`의 3곳이다. 분기·두 종류의 `switch` 키와 목적지, 예외 범위도 명령 번호로 대조했다. 나머지 19개 본문의 명령 바이트는 같다.

### 명령 차이 3건과 소스의 대응

다섯 사본의 `Presentation/org.egovframe.rte.ptl.mvc/src/main`을 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`의 고정 해시와 대조했다. 아래는 `java/org/egovframe/rte/ptl/mvc/` 기준이다. 양쪽 클래스의 `SourceFile`과 명령 번호별 `LineNumberTable`을 대조한 결과로, **센터가 이 소스를 사용했다는 증거는 아니다**.

| 메서드 | 대조군 소스 선언과 명령 위치 |
|---|---|
| `remappingUrls` | `handler/SimpleUrlAnnotationHandlerMapping.java` 90행 `protected String[] remappingUrls(String[] urlsArray)`의 105행 `return (String[]) remappedUrls.toArray(new String[remappedUrls.size()]);`에 양쪽 48번 명령이 대응한다. 소스에 명시된 형 변환은 한 번이다. |
| `$values()` | `token/EgovSubmitTokenException.java` 41행 `public enum Reason`에 센터의 첫 명령이 대응한다. 직접 선언한 메서드가 아니라 센터에만 있는 합성 코드다. |
| `<clinit>()V` | 같은 파일 41행에 양쪽 28번 명령이 대응한다. 열거 상수 필드와 초기화 행은 `NO_SESSION` 44행, `NO_PARAMETER` 47행, `TOKEN_NOT_ISSUED` 50행, `TOKEN_MISMATCH` 53행이다. |

`method_groups`는 풀·명령 폭 차이를 제외하고 메서드별로 센다. **디버그만 6개**, 명령 차이 3개, 선언 차이 1개, 구조 차이 1개, 메타데이터 차이 3개다. 선언(`signature`)은 이름·서술자·플래그와 `Signature`·선언 예외를 포함한다. `$values()` 삭제는 선언·명령·구조에 모두 들어가며 제네릭 `Signature` 변경은 아니다. `debug_only`는 다른 네 분류에 없는 경우만 센다.

## 디버그·메타데이터와 배치

행 번호와 지역변수 범위를 바이트 위치 대신 명령 번호에 대응시켜도 디버그 표 차이가 **7개 클래스**에 남는다. 앞 절의 분류와 겹치므로 더하지 않는다.

| 클래스 | 디버그 표 차이가 남은 메서드 | 그 밖의 차이 |
|---|---|---|
| `EgovRestExceptionHandler` | `handleTypeMismatch`, `resolveMessage` 행 번호 | 상수 적재 폭 |
| `EgovCookies$Builder` | `build` 행 번호 | 상수 적재 폭 |
| `SimpleUrlAnnotationHandlerMapping` | `remappingUrls` 지역변수·제네릭 지역변수 표 | 중복 형 변환 |
| `EgovSubmitTokenException$Reason` | `$values` 행 번호 표 소멸 | 합성 메서드와 초기화 본문 |
| `EgovRequestContext` | `servletRequestAttributes` 행 번호 | 대조군의 합성 람다 `lambda$getSession$1`, `lambda$getHeader$2`, `lambda$getParameter$3`에 `MethodParameters` 추가 |
| `HTMLTagFilterRequestWrapper` | 생성자 행 번호 | 상수 풀 |
| `EgovSessionExpiryCookieFilter` | `setExcludePathPatterns` 행 번호 | 상수 풀 |

나머지 **22개**에서 차이는 상수 풀과 배치에 국한됐다. 풀 번호와 참조값은 구별했다.

* 풀 항목 다중집합이 같은 10개: `CommandMap`, `AbstractAnnotationExceptionHandler`, `EgovCookies$1`, `EgovCookies`, `DefaultPaginationRenderer`, `PaginationInfo`, `PaginationManager`, `PaginationRenderer`, `EgovSubmitTokenException`, `RteFieldChecks`. `EgovCookies`는 `InnerClasses` 항목과 클래스 속성의 순서도 바뀌었다.
* 풀에 `CONSTANT_Class` 항목이 더 있는 12개: `AnnotationCommandMapArgumentResolver`, `CommandMapArgumentResolver`, `EgovRequestMappingHandlerAdapter`, `HTMLTagFilter`, `EgovSessionExpiry`, `PaginationTag`, `SubmitTokenTag`, `AbstractPaginationRenderer`, `DefaultPaginationManager`, `EgovSubmitTokenStore`, `EgovSubmitTokens`, `RteGenericValidator`.

## 읽기 전용 재현

저장소 루트에서 보관한 실행 디렉터리의 소스·JAR·기록과 `build/phase7/center`를 사용한다. [분석 도구](../tools/mvc_delta.py)는 원장과 빌드 기록, 각 JAR 해시, 소스 트리와 대조군끼리의 클래스 일치를 확인한다. `--reconstructed`와 `--repeat`를 모두 생략하면 13차 두 대조군만 비교한다. `paths`의 `source`에는 명령 차이가 있는 클래스의 파일 경로·해시와 메서드별 대응이 담긴다.

2026-12-30 읽기 전용 재실행(`build/phase16/13/run-HI7ceqJC`)에서도 위 명령과 같은 입력으로 **HOLD**, 명령 차이가 남는 클래스 9개·메서드 3개, 대조군 바이트 일치(`controls_bytecode_match`)가 재확인됐다. 판정은 바뀌지 않았다.

```bash
mise exec python@3.12.16 -- python -B -m tools.mvc_delta \
  --run build/phase13/10/run-j3a_jdve \
  --priority build/phase15/09/run-3cg9ls64 \
  --reconstructed build/phase14/12/run-gy1nx0rh \
  --repeat build/phase14/14/run-aO1KCGvR/overlay
```

종료 0은 **대조 완료**다. JSON의 `paths`에서 클래스별 해시 쌍, `declarations`, `code`, `structure`, `debug`, `metadata`, `layout`을 따로 읽는다. `pool_tags`는 풀 항목 증감이고 `code.pool_reindex`는 명령의 참조 번호만 바뀐 경우다. `invokedynamic`은 부트스트랩 메서드와 인수까지 해석한다. 미지원 속성·명령이나 증거 불일치는 종료 1이다. 이 비교는 센터의 컴파일러 버전이나 소스·옵션을 확정하지 않는다. **4.3.2·5.1.0-Beta-2와 `egov.3`의 HOLD 판정은 그대로다.**

## 원본 JAR 뒤에서 찾는 경우만 별도 재실행

`--priority`는 기존 절대 경로에서만 보관 로그·소스·캐시·출력과 영수증을 다시 대조한다. `fieldchecks.maven`은 원본 실패와 대조군의 입력, `fieldchecks.standalone_javac`는 실제 로드 경로와 국소 출력이다. 이 옵션을 생략하면 기존 클래스 비교만 한다.

아래 **`--record-fallback`에서만** 새 `build/phase16/03/run-*`에 국소 로그와 결과를 쓴다. JDK 8u514로 같은 Java 두 파일·외부 의존성 다섯 개를 사용하고 원본 리소스 JAR을 맨 앞에 둔다. `missing`은 뒤에 공급 JAR이 없어 두 행의 오류와 출력 없음이 필요하다. `center`·`subset`은 각각 두 번째 JAR에서만 상위 클래스를 읽고 원래 단독 조건과 같은 출력을 내야 한다. Maven·회귀 시험은 실행하지 않는다.

```bash
export JAVA_HOME="$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8)"
mvc() {
  mise exec python@3.12.16 -- python -B -m tools.mvc_delta \
    --run build/phase13/10/run-j3a_jdve --priority build/phase15/09/run-3cg9ls64 "$@"
}
trial=$(mvc --record-fallback | jq -er '.fieldchecks.fallback.directory')
mvc --fallback "$trial" | jq '.fieldchecks.fallback.runs | map_values({exit,provider,class_sha256})'
```

`--fallback`은 재컴파일하지 않는다. 첫 JAR의 검색 누락, 다른 캐시에서의 로드, 다른 조건의 출력 경로·로그 재사용은 거부한다. 이 대조에서 뒤쪽 의존성이 누락을 보완해도 원본만의 성공이나 센터의 실제 선택으로 인정하지 않는다.
