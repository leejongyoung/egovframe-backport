# 4.3.2 MVC 클래스 29개: 센터 배포본과 세 대조군

**2026-12-29 KST · 비공개 · HOLD.** 센터 MVC와 대조군은 같은 경로의 클래스 **29개 모두 SHA-256이 다르다**. 그러나 상수 풀 번호와 명령 폭을 해석하고도 명령열 차이가 남는 것은 **2개 클래스의 3개 메서드**다. 그중 하나는 센터에만 있는 비공개 합성 메서드다. `public`·`protected` 필드 24개와 메서드 168개는 이름·서술자·접근 플래그가 일치한다. 전부 디버그 정보 차이도, 실행 동작의 동등성 증명도 아니다.

## 무엇을 비교했나

[원장](build-inputs.json)의 센터 MVC를 기준으로, [13차 부분 빌드](fieldchecks.md#5-원본-mvc-소스에서-jar까지-오프라인으로-대조하기) 두 건과 14차 조립 리액터 한 건의 MVC를 비교했다. `center`는 **센터 validation 의존성을 사용한 로컬 빌드**이지 센터 MVC가 아니다. 세 대조군끼리는 JAR 전체 해시는 다르지만 클래스 경로와 압축 해제 바이트가 29/29 일치해 아래 분석을 공통으로 적용했다.

| MVC 4.3.2 JAR | validation 0.9 공급 조건 | JAR SHA-256 |
|---|---|---|
| `official` | 센터 배포 MVC, 빌드 입력 미확정 | `400383d531467c826bf5a411a273fae92d0180e276f5734056952f8d6610882b` |
| `center` | 13차 센터 기본 JAR 의존성 | `2fea2695f50a7b1064dad98fe14a58e6ec9beace41db7432f4e4572dd095fde6` |
| `subset` | 13차 FieldChecks 5개 클래스 의존성 | `dc2eeb48f8bb581c6c8ce6cce946b1a2c541c9532aefe701596cd69103af3fdd` |
| `reconstructed` | 14차 로컬 조립 클래스 418개를 보충한 리액터 | `f7049d757718953e448bde7f395bfd25a456c54230e4d6b63a57d5e66bf6aee9` |

두 실행의 `original`은 모두 Maven 종료 1, MVC 미생성이다. 대조군은 JDK 8u514·Maven 3.9.16에서 시험을 생략한 `package` 결과다. 대조군의 성공은 원본 복원이나 회귀 시험 통과가 아니다.

## 명령과 선언에 남은 차이

비교 방향은 센터 → 대조군이다. 클래스 버전은 양쪽 모두 52.0이다. 클래스 헤더와 필드 89개는 일치하며 메서드는 219 → 218개, 본문은 212 → 211개다. 제네릭 `Signature`, 선언 예외, `ConstantValue`, 런타임 표시 애너테이션 차이는 없다.

* `SimpleUrlAnnotationHandlerMapping.remappingUrls(String[])`: 대조군은 반환 직전 `checkcast [Ljava/lang/String;`를 연속 두 번 수행한다. 0부터 센 명령 번호 48의 두 번째 검사를 빼면 앞뒤 명령과 참조 대상이 일치한다. 선언 차이는 없다.
* `EgovSubmitTokenException$Reason`: 센터의 `private static synthetic`(`0x100a`) `$values()`가 대조군에는 없다. 센터 `<clinit>`의 28번 `invokestatic` 자리에 `$values()` 본문에서 끝의 `areturn`만 뺀 명령열이 그대로 들어갔다. 두 방식 모두 열거 상수 4개를 배열에 넣는 형태다. 삭제된 본문에 딸린 한도·예외 표 기록도 사라진다. **공통 메서드**의 스택·지역변수 한도, 예외 처리 대상과 검증 프레임에는 차이가 없다.

나머지 공통 본문 중 **181개**는 상수 풀 번호만 달라지고 **9개**는 `ldc_w` → `ldc`로 짧아졌다. `EgovRestExceptionHandler` 8개 메서드의 30곳, `EgovCookies$Builder.canonicalSameSite`의 3곳이다. 분기·두 종류의 `switch` 키와 목적지, 예외 범위도 명령 번호로 대조했다. 나머지 19개 본문의 명령 바이트는 같다.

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

저장소 루트에서 보관한 두 실행 디렉터리와 `build/phase7/center`를 사용한다. [분석 도구](../tools/mvc_delta.py)는 원장 해시, 원본 실패와 대조군 성공 기록, 각 JAR의 해시와 클래스별 차이 목록, 대조군끼리의 클래스 일치를 확인한다. `--reconstructed`를 생략하면 13차 두 대조군만 비교한다.

```bash
mise exec python@3.12.16 -- python -B -m tools.mvc_delta \
  --run build/phase13/10/run-j3a_jdve \
  --reconstructed build/phase14/12/run-gy1nx0rh
```

종료 0은 **대조 완료**다. JSON의 `paths`에서 클래스별 해시 쌍, `declarations`, `code`, `structure`, `debug`, `metadata`, `layout`을 따로 읽는다. `pool_tags`는 풀 항목 증감이고 `code.pool_reindex`는 명령의 참조 번호만 바뀐 경우다. `invokedynamic`은 부트스트랩 메서드와 인수까지 해석한다. 미지원 속성·명령이나 증거 불일치는 종료 1이다. 이 비교는 센터의 컴파일러 버전이나 소스·옵션을 확정하지 않는다. **4.3.2·5.1.0-Beta-2와 `egov.3`의 HOLD 판정은 그대로다.**
