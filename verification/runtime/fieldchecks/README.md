# FieldChecks 단독 컴파일과 MVC 상속 확인

2026-12-29 KST, `javac 1.8.0_514`에서 **센터 소스 5개 → 클래스 5개**를 만들고 이 결과로 4.3.2 MVC의 `RteFieldChecks.java`와 `RteGenericValidator.java`를 수정 없이 컴파일했다. 보조 소스 4개와 외부 JAR 4개를 하나씩 뺀 8회 모두 해당 이름 또는 패키지를 찾지 못했다. MVC 컴파일에서만 추가한 SLF4J API를 뺀 1회도 같은 방식으로 실패했다. 이 결과는 [Git 모듈만 사용하는 원본 빌드 실패](../line43.md)를 바꾸지 않는다.

## 재현

저장소 루트, Python 3.12, JDK 8, Bash 기준이다. `runtime`은 [공식 실행환경 저장소](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)를 해당 커밋으로 풀어 둔 디렉터리다. 두 MVC 파일은 SHA-256으로 확인하므로 줄바꿈도 바꾸지 않는다.

```bash
export JAVA_HOME="$(python3 -m tools.jdks --home 8)"
runtime=build/phase8/04/source43
python3 -m verification.runtime.fieldchecks.check --runtime "$runtime" --fetch
python3 -m verification.runtime.fieldchecks.check --runtime "$runtime"
```

첫 명령은 누락된 파일만 내려받아 검증하고 컴파일한다. 둘째는 오프라인 재실행이다. 전용 캐시는 `build/phase9/02/repo/`이며 기존 파일의 해시가 다르면 덮어쓰지 않고 중단한다. Maven이나 `~/.m2`를 쓰지 않는다. `build/phase9/02/`의 임시 디렉터리에 지정한 Java 파일만 풀며, 각 대조는 빈 출력 디렉터리에서 시작한다. `-proc:none`, 빈 소스·확장·endorsed 경로와 명시한 클래스 경로만 사용한다. 기존 validation 클래스나 매니페스트 `Class-Path`가 있는 의존 JAR은 거부한다. 생성물과 임시 소스는 실행 후 삭제한다.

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

## MVC가 실제로 요구하는 선언

[원본 RteFieldChecks](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java)는 `FieldChecks`를 상속하고 12개 검증 메서드에서 아래 두 정적 메서드를 호출한다. 컴파일 뒤 `javap -protected`로 새 상위 클래스의 접근 범위·반환형·인수 순서도 확인한다.

```text
protected static java.lang.String extractValue(java.lang.Object, org.apache.commons.validator.Field);
public static void rejectValue(org.springframework.validation.Errors, org.apache.commons.validator.Field, org.apache.commons.validator.ValidatorAction);
```

검증 규칙 실행, 나머지 소스 컴파일, JAR 조립 및 배포본 바이트 일치는 이 실험의 판정 대상이 아니다. [원본 입력과 파서의 출처](../../../artifacts/validation-inputs.md)는 별도로 구분한다.
