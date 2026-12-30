# FieldChecks 선언·의존성 대조와 MVC 상속 확인

2026-12-29 KST, `javac 1.8.0_514`에서 **센터 기본 JAR, 전체 소스 조립본, 소스 5개 단독 컴파일본**의 `FieldChecks` 공개·보호 선언 25개와 참조 심벌 92개가 일치했다. [조립본의 클래스 바이트는 센터와 다르다](../recovery/README.md). 세 경우 모두 4.3.2 원본 `RteFieldChecks.java`와 `RteGenericValidator.java`를 수정 없이 컴파일했다.

| MVC에 넣은 validation | 판정 |
|---|---|
| 없음 · 나머지 의존성은 유지 | 컴파일 실패. `RteFieldChecks.java` 21행에서 패키지 누락, 43행에서 상위 클래스 `FieldChecks` 누락 |
| 센터 0.9 기본 JAR | 컴파일 성공. 상위 생성자와 `extractValue`, `rejectValue` 참조 확인 |
| [전체 소스 조립 JAR](../recovery/README.md) | 컴파일 성공. `RteFieldChecks` 선언·참조가 센터 사용 시와 일치 |
| 센터 소스 5개 → 클래스 5개 | 컴파일 성공. `RteFieldChecks` 선언·참조가 센터 사용 시와 일치 |

첫 행은 누락을 따로 확인한 컴파일 대조군이다. **[Git 모듈만 사용하는 원본 빌드 실패](../line43.md)는 그대로다.** 보조 소스 4개와 외부 JAR 4개를 하나씩 뺀 기존 단독 컴파일 대조 8회와 MVC의 SLF4J API를 뺀 1회도 모두 해당 이름 또는 패키지를 찾지 못했다.

## 조립 클래스와 MVC 호출 연결 (Phase 12-09)

2026-12-29 KST, 로컬 JDK 8에서 새로 만든 조립 JAR과 그 안에서 꺼낸 클래스 5개를 각각 별도 경로에 넣었다. 두 경로로 컴파일한 MVC 두 클래스의 바이트가 일치했다. [호출자](MvcCaller.java)는 추출본과 그 MVC 출력으로 한 번만 컴파일한 뒤 두 조합에서 `-Xverify:all`로 실행했다. 센터 validation JAR이나 단독 컴파일본은 이 경로에 넣지 않았다. 두 번 모두 `RteFieldChecks`를 생성하고 `validateEnglish("Backport", null, null, null)`에서 `true`를 얻었다.

| 추출본에서 하나씩 제외한 입력 | 실제 실패 지점 |
|---|---|
| commons-validator · spring-context · slf4j-api | MVC 컴파일에서 각각 `org.apache.commons.validator` · `org.springframework.validation` · `org.slf4j` 누락 |
| `FieldChecks.class` | 실행 시 `NoClassDefFoundError`로 상위 클래스 누락 |
| antlr · spring-jcl · slf4j-api | 실행 시 각각 `antlr/TokenStream` · `org/apache/commons/logging/LogFactory` · `org/slf4j/LoggerFactory` 누락 |

ANTLR 없이도 추출본으로 MVC와 호출자를 컴파일했지만 JVM 검증을 켠 실행에는 필요했다. `mvc.json`의 `mvc_linkage`에 조립 클래스별 크기·SHA-256, 호출자 소스·출력 지문, 컴파일·실행별 의존성 해시, 제거 대조와 실행 결과를 남긴다. 필수 입력 누락·해시 불일치, 다른 예외나 잘못된 반환값은 실패다. 이 호출은 문자열 성공 분기만 지난다. `rejectValue`의 동작, 다른 규칙이나 센터 배포본과의 동등성을 입증하지 않는다.

## 로컬 JAR 조립 표준 (Phase 13-09)

[조립 명령](assemble.py)은 아래 전체 검사에서 **이미 성공한 출력**을 읽기만 한다. `mvc.json`은 Phase 12-09 기준 SHA-256 `52abef81f06a39892bdb54c30af647150a3e99b44feff022d12fba60ad7accf7`로 고정했다. 이 영수증으로 `receipt.json`, 전체 조립 JAR, 조립본으로 만든 MVC 클래스 두 개와 호출자 소스·출력을 확인한다. 기존 결과가 없으면 먼저 아래 **전체 검사**를 실행하고 `baseline`에 그때의 `$work`를 지정한다.

```bash
set -euo pipefail
py=$(mise exec python@3.12.16 -- which python3)
export JAVA_HOME="$("$py" -B -m tools.jdks --home 8)"
baseline=build/phase12/09/run-EQjvgVCl
mkdir -p build/phase13/09
out=$(mktemp -d build/phase13/09/run-XXXXXXXX)
"$py" -B -m verification.runtime.fieldchecks.assemble \
  --baseline "$baseline" --repository build/phase10/03/repo --work "$out/local"
```

- `$out/local/fieldchecks-local.jar`: 전체 조립본에서 아래 다섯 Java에 해당하는 `.class`만 경로순으로 복사한다. 리소스·매니페스트 없이 무압축, 시각 `1980-01-01 00:00:00` 고정이다. 다시 열어 경로·순서·클래스별 지문을 대조한다. Phase 12-09 입력으로 계산한 기준은 **39,617바이트**, SHA-256 `db06060530c218f72834d75f9f50a117fac5db937e4ccf389243b81ad2e5aef0`이다.
- `$out/local/fieldchecks.json`: 입력 영수증·조립본과 출력 JAR의 지문, 다섯 클래스와 MVC 두 클래스, 호출자와 실행 의존성 지문, 호출·제거 대조 결과를 담는다. 실행 경로나 시각은 기록하지 않는다. 다른 새 경로에 반복해 두 파일을 각각 `cmp`로 비교할 수 있다.
- 오프라인에서 `MvcCaller.java`만 새로 컴파일한다. 검증된 MVC 두 클래스만 임시 경로로 복사하고, 로컬 JAR과 아래 의존성 다섯 개로 `-Xverify:all` 실행 시 `validateEnglish=true`, 로컬 JAR만 제외하면 `FieldChecks`의 `NoClassDefFoundError`여야 한다. 두 대조를 통과하면 종료 0, 입력·지문·호출 불일치나 출력 경로 재사용은 종료 2다.

**#10과의 경계:** 이 JAR은 단일 호출 대조용이다. validation 0.9 전체나 MVC 원본 JAR이 아니며 Maven에 설치하지 않는다. MVC 소스 전체 재빌드·패키징, 배포본 일치 및 원본 빌드 실패 해소는 여기서 판정하지 않는다. **HOLD 유지.**

## FieldChecks 전체 의존성 복원 (Phase 14-11)

[의존성 조립기](closure.py)는 위 선별 목록을 시작점으로 쓰지 않는다. Phase 12-09의 고정된 조립 JAR(418개 클래스)에서 `FieldChecks` 하나로 시작해 `Class` 상수와 선언·멤버 참조의 JVM 서술자에 등장하는 validation 타입을 더 이상 늘지 않을 때까지 따라간다. 배열 원소도 포함하고 문자열·디버그 정보는 제외한다.

- 실제 조립본에서 `FieldChecks` → `MessageUtils`, `ValidWhenLexer`, `ValidWhenParser` → 두 파서 관련 클래스가 공통으로 참조하는 `ValidWhenParserTokenTypes`까지 **5개**였다. 클래스별 지문과 새로 조립한 JAR의 바이트가 Phase 13-09 선별본과 같다. 기존 JAR에 내부 클래스가 부족했던 것은 아니다.
- JDK와 validation을 제외한 참조 **34개**를 아래 표의 validation 의존성 **4개**에 각각 한 번씩 연결했다. 이 네 JAR에서 고정한 POM의 명시적 `compile`·`runtime` 의존성을 따라가면 **11개**다. 추가된 것은 `commons-beanutils:1.11.0`(4.3.2 루트 관리 버전), `commons-collections:3.2.2`, `commons-digester:2.1`과 Spring `aop`, `beans`, `core`, `expression`(모두 `5.3.39-egov.2`)이다. Commons Logging API는 `spring-jcl`만 공급한다. MVC 전용 SLF4J는 이전 경로 대조에만 쓴다.
- 이는 이 버전 조합의 의존성 복원이다. 11개가 모든 호출에서 각각 필수라는 뜻은 아니다. 선택 의존성·별도 설정에 따른 동적 로딩, 센터의 원래 빌드 절차나 배포 가능 여부를 판정하지 않는다. **HOLD 유지.**

```bash
set -euo pipefail
py=$(mise exec python@3.12.16 -- which python3)
export JAVA_HOME="$("$py" -B -m tools.jdks --home 8)"
mkdir -p build/phase14/11
out=$(mktemp -d build/phase14/11/run-XXXXXXXX)
"$py" -B -m verification.runtime.fieldchecks.closure \
  --baseline build/phase12/09/run-EQjvgVCl \
  --repository build/phase13/10/run-j3a_jdve/subset/maven --work "$out/local"
"$py" -B -m unittest tests.test_fieldchecks_closure verification.runtime.fieldchecks.test_check
```

`--repository`는 4.3.2 MVC의 JAR과 POM이 모두 있는 오프라인 캐시다. `--work`는 입력과 분리된 `build/` 아래 없는 경로여야 한다. 성공하면 `fieldchecks-closure.jar`와 `lib/`의 외부 JAR을 분리해 남긴다. 사용 시 클래스 경로는 `"$out/local/fieldchecks-closure.jar:$out/local/lib/*"`다. 기존 `assemble` 명령·산출물은 그대로다.

[호출자](DependencyCaller.java)는 센터·전체 조립본·MVC를 클래스 경로에 넣지 않고 실제 폼의 속성을 읽어 `validateValidWhen`을 두 번 호출한다. `Backport`는 통과하고 `Other`는 `value` 필드의 거절 값·오류 코드 `probe.invalid`·메시지 인수 `probe.value`까지 맞아야 한다. `-Xverify:all` 실행에서 새 JAR만 빼면 `FieldChecks`, 이전 외부 JAR 5개로 되돌리면 Commons `Field` 생성 중 `FastHashMap` 누락이어야 한다. 세 대조가 모두 맞아야 `closure.json`에 클래스별 참조·외부 공급자·POM 요청과 실제 적용 좌표·파일 지문·호출 결과를 쓰고 종료 0이다. 입력·대조 불일치와 경로 재사용은 종료 2다.

## 전체 검사 재현

저장소 루트, Python 3.12.16, `javac 1.8.0_514`, Bash 기준이다. `runtime`은 [공식 실행환경 저장소](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)를 해당 커밋으로 풀어 둔 디렉터리다. 루트·MVC POM, 두 MVC 소스와 validation 모듈을 SHA-256으로 확인한다. 전체 Git 트리의 출처 증명은 아니다.

```bash
set -euo pipefail
py=$(mise exec python@3.12.16 -- which python3)
export JAVA_HOME="$("$py" -B -m tools.jdks --home 8)"
runtime=build/phase9/12/pristine43
repository=build/phase10/03/repo
mkdir -p build/phase13/09
work=$(mktemp -d build/phase13/09/full-XXXXXXXX)
cp -R build/phase9/03/deps "$work/deps"
"$py" -B -m verification.runtime.fieldchecks.check \
  --runtime "$runtime" --repository "$repository" --work "$work"
"$py" -B -m unittest verification.runtime.fieldchecks.test_check
```

위 예시는 오프라인 실행이다. **최초 수집**은 `repository`를 새 전용 경로로 지정하고 `cp` 대신 실행 명령에 `--fetch`를 붙인다. 누락된 센터 기본·소스 JAR과 선별 컴파일 입력은 `--repository`, [전체 조립기](../validation/build.py)의 의존성 12종은 `$work/deps`에 받는다. 기존 파일의 해시가 다르면 중단한다. 다음 실행은 새 작업 경로에 `deps`만 복사하고 같은 `--repository`를 지정한다. Maven이나 `~/.m2`를 쓰지 않는다.

2026-12-30 재실행(`build/phase16/11/full-jkYY64np`, 위 명령 그대로)에서 전체 검사가 통과했다. 이어 `test_check` 7건이 모두 OK다. 판정(HOLD)은 그대로다.

`--work`는 저장소 `build/` 아래 입력과 분리된 새 경로다. 기존 조립본은 받지 않는다. 센터 Java 314개를 `-g`로 다시 컴파일하고 Git 리소스를 더한다. [기록된 조립본](../recovery/module-results.json)의 JAR SHA-256 `b3c06ac97846a959057ab1ae196ee5f534ff9f7acb5a3f2373a351b4bc9f50a8` 및 [복원 도구](../../../tools/recovery43.py)의 영수증 조건을 모두 요구한다. 센터 클래스 대체나 다른 컴파일 조건은 허용하지 않는다. 각 컴파일은 빈 출력 경로, `-proc:none`, 빈 소스·확장·endorsed 경로와 명시한 클래스 경로만 사용한다.

- `spring-modules-validation-0.9.jar`와 `receipt.json`은 조립 단계 출력이다. 이것만으로 MVC 성공을 판정하지 않는다.
- `mvc/`에는 조립본으로 컴파일한 MVC 두 클래스만 남긴다. 센터·조립본·선별본 사이에서 **두 MVC 클래스**의 선언·참조와 클래스별 바이트가 모두 일치하고 위 호출·누락 대조를 통과한 뒤에만 `mvc.json`을 쓴다. 조립 영수증 해시, 입력·출력 해시, 상위 클래스 호출, 선언·참조 수, 제거한 입력을 기록한다. 임시 소스와 대조군 출력은 삭제한다.
- 파생 컴파일과 제한된 호출 결과다. 센터 MVC 배포본과 비교하거나 원본 전체 시험을 대체하지 않는다. 후보는 **HOLD**다.

## 어떤 입력이 필요했나

[센터 0.9 소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)의 SHA-256은 [비교 원장](../../../artifacts/build-inputs.json)의 `8d7be5db6905c216bccaf24043fcd8124e4652d8c9c548a5cc57d336c16b5c33`이다. `org/springmodules/validation/commons/`에서 `FieldChecks.java`와 다음 파일만 읽는다.

- `MessageUtils.java`: `rejectValue`의 메시지 키와 인수 처리.
- `validwhen/ValidWhenLexer.java`, `validwhen/ValidWhenParser.java`, `validwhen/ValidWhenParserTokenTypes.java`: `validateValidWhen`에서 쓰는 어휘 분석기·파서 및 토큰 정의. 소스 JAR에 실린 생성 Java 그대로이며 Git의 `.g`를 다시 생성하거나 Valang 파서를 넣지 않는다.

| 단계 | 좌표 | 필요한 이름 |
|---|---|---|
| validation | [antlr:antlr:2.7.7](https://repo.maven.apache.org/maven2/antlr/antlr/2.7.7/) | `antlr.*`, `antlr.collections.impl.BitSet` |
| validation | [commons-validator:commons-validator:1.9.0](https://repo.maven.apache.org/maven2/commons-validator/commons-validator/1.9.0/) | `Field`, `ValidatorAction`, `ValidatorUtils` 등 |
| validation | [org.springframework:spring-context:5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-context/5.3.39-egov.2/) | `Errors`, `MessageSource`, `DefaultMessageSourceResolvable` 등 |
| validation | [org.springframework:spring-jcl:5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-jcl/5.3.39-egov.2/) | `org.apache.commons.logging.Log`, `LogFactory` |
| MVC에서 추가 | [org.slf4j:slf4j-api:2.0.17](https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.17/) | `RteGenericValidator`의 `Logger`, `LoggerFactory` |

Spring은 [센터 체크섬](../../../artifacts/checksums.csv), Central 파일과 MVC 파일은 [검사 코드](check.py)의 SHA-256을 사용한다. `dependencies()`는 validation 단계의 네 `tools.cache.Pin`을 반환한다. 여기서 최소란 **이 좌표 조합과 컴파일 단계에서 하나씩 제외할 수 없다**는 뜻이다. 대체 라이브러리, 원 공급자의 의존성 버전 또는 실행 시 전이 의존성까지 확정한 것은 아니다.

## 무엇이 일치해야 하나

기준은 [센터 0.9 기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)([원장](../../../artifacts/build-inputs.json) SHA-256 `0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e`)이다. 단독 컴파일도 조립본의 다섯 클래스와 같은 `-source 1.3 -target 1.3`을 사용한다. 기본 타깃이 달라지면 문자열 연결 등에서 컴파일러가 생성하는 참조도 달라지기 때문이다.

`javap -protected -constants -s -verbose`로 다섯 클래스 각각을 대조한다.

- 클래스·인터페이스 선언, 공개·보호 멤버의 접근 범위, 정적 여부, 상수 값, 인수 순서와 반환형을 포함한 선언 및 JVM 서술자를 비교한다. `FieldChecks`의 25개는 상수 3개, 생성자 1개, 메서드 21개다.
- 상수 풀의 `Class`, `Fieldref`, `Methodref`, `InterfaceMethodref`를 참조하는 클래스별로 구분하고 종류와 대상 이름, 멤버의 JVM 서술자를 비교한다. 92개는 JDK·자기 클래스 참조도 포함한 고유 심벌 수이지 라이브러리 수나 호출 횟수가 아니다.
- 순번·출력 순서와 무관하게 빠지거나 추가된 항목이 있으면 실패한다. 선언 수가 같아도 상수 값이 바뀌거나 의존 메서드의 오버로드가 달라지면 통과하지 않는다.

## MVC가 실제로 요구하는 선언

[원본 RteFieldChecks](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java)는 `FieldChecks`를 상속하고 12개 검증 메서드에서 아래 두 정적 메서드를 호출한다. 컴파일 뒤 `javap -protected`로 새 상위 클래스의 접근 범위·반환형·인수 순서도 확인한다.

```text
protected static java.lang.String extractValue(java.lang.Object, org.apache.commons.validator.Field);
public static void rejectValue(org.springframework.validation.Errors, org.apache.commons.validator.Field, org.apache.commons.validator.ValidatorAction);
```

상위 클래스의 기본 생성자와 위 두 호출은 컴파일된 `RteFieldChecks`의 실제 `Methodref`로도 확인한다. 같은 심벌이 같은 동작을 보장하지 않으며, 나머지 클래스의 API·전체 실행 시 전이 의존성·배포본 바이트 일치는 판정 대상이 아니다. [원본 입력과 파서의 출처](../../../artifacts/validation-inputs.md)는 별도로 구분한다.
