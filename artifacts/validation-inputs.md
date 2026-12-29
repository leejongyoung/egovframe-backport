# 실행환경 4.3.2 · validation 0.9의 빌드 입력 대조

2026-12-30 KST · `org.egovframe.rte:spring-modules-validation:0.9`

**Git 모듈과 센터 기본 JAR의 리소스 10개는 경로와 바이트가 모두 같다. 하지만 Git 모듈에는 Java 소스도 클래스도 없다.** 센터는 별도 소스 JAR에 Java 314개를 제공한다. 기본 JAR에 든 클래스 418개를 어느 소스·의존성·생성 절차로 만들고 리소스와 합쳤는지는 같은 POM만으로 확인할 수 없다.

## 어떤 입력이 다른가

[공식 태그 `v4.3.2-Final`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation) · [커밋 원장](releases.csv) · [센터 원본의 크기·SHA-256](build-inputs.json)

| 대상 | 바이트 | SHA-256 |
| --- | ---: | --- |
| [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L315-L319) | 48,165 | `b27544cfdecd73b18422b8bdaae34601542f90ad40f1d9dbdba3b38b024efbe3` |
| [MVC POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41) | 4,259 | `ffc6463990cd4d954931ade0a20c6245c83fe31938a42537d5bec7f2c58b7bb1` |
| [Git 모듈 POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/pom.xml) = [센터 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom) | 396 | `fe28d4e1a54b4c2472bec18014d5d0c2e2ef64948f87f4e360d41c2cf3e49df2` |
| [센터 기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | 475,072 | `0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e` |
| [센터 소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) | 442,632 | `8d7be5db6905c216bccaf24043fcd8124e4652d8c9c548a5cc57d336c16b5c33` |
| Git 모듈 부분 빌드 JAR (이번 관측만) | 21,000 | `72a87be46d112850c0b77d3f371b9aa2de958e7ce2f55aeacc4a0c10106662df` |

| 입력·산출물 | `.java` | `.class` | 리소스 | `commons/FieldChecks` | POM |
| --- | ---: | ---: | ---: | --- | --- |
| Git 모듈 (`target` 제외) | 0 | 0 | 10 | 없음 | 모듈 루트 |
| Git 모듈 부분 빌드 JAR | 0 | 0 | 10 | 없음 | 내장, 위 396바이트와 일치 |
| 센터 기본 JAR | 0 | 418 | 10 | `.class` | 내장, 위 396바이트와 일치 |
| 센터 소스 JAR | 314 | 0 | 10 | `.java` | 루트·내장 모두 없음 |

- [루트의 모듈 목록](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L46)과 [관리 버전](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L169)은 MVC의 의존성 선택을 설명한다. **집계와 부모 상속은 다르다.** 0.9 POM에는 `UTF-8` 인코딩과 `Fixed JBoss tld loading problem` 설명은 있지만 부모, 의존성, `build`, 플러그인, 프로필 선언은 없다. 루트의 컴파일 설정을 0.9에 그대로 적용했다고 볼 근거가 없다.
- [MVC의 `RteFieldChecks.java`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java#L21-L43)는 `org.springmodules.validation.commons.FieldChecks`를 가져와 상속한다. [부분 빌드](build-environment.md)에서 MVC가 찾지 못한 그 경로의 센터 `.class`는 13,603바이트(`6d2c7b35fe57670dbb19986d5b762f3f03a8249a8c2dd7da5450b7c3fc9c8f82`), `.java`는 32,806바이트(`c1c3c07ab3d8e6fa35179c695485f10c31a9ecbb5769136092b582434511fbdd`)다.
- 센터 JAR 사이에 패키지 경로와 확장자를 제외한 파일명이 함께 맞는 쌍은 314개다. 나머지 클래스 104개는 파일명에서 첫 `$`부터 떼면 해당 Java 경로가 있다. **경로 대응이지 이 소스로 컴파일했다는 증명은 아니다.** 기본 JAR 클래스의 major는 47이 350개, 49가 68개다. 기본 JAR의 `Created-By: Maven JAR Plugin 3.4.1`, `Build-Jdk-Spec: 17`과 소스 JAR의 `Created-By: 1.6.0_02-b06 (Sun Microsystems Inc.)`는 각 아카이브의 표기다. 단일 컴파일 JDK나 소스 개정판을 확정하지 않는다.

## 리소스와 파서

[Git의 `src/main/resources/`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main/resources) 아래 상대 경로를 JAR 루트에 맞췄다. 디렉터리와 `META-INF/MANIFEST.MF`, Maven 내장 `pom.xml`·`pom.properties`는 제외했다. 아래 10개는 부분 빌드·센터 기본 JAR에서 모두 Git과 바이트가 일치한다. **센터 소스 JAR에서만 8개가 다르다.**

| 소스 JAR 대 Git | 경로 (`V/` = `org/springmodules/validation/`) |
| --- | --- |
| 바이트 일치 2 | `META-INF/spring.handlers`, `placeholder.txt` (0바이트) |
| CRLF를 LF로 바꾸면 일치 2 | `V/commons/validwhen/ValidWhenParser.g`, `V/valang/parser/valang.jj` |
| 줄바꿈 외 차이 6 | `META-INF/spring-commons-validator.tld`, `META-INF/spring.schemas`, `META-INF/valang.tld`, `V/bean/conf/loader/xml/validation.xsd`, `V/bean/conf/namespace/validator-2.0.xsd`, `V/valang/javascript/valang_codebase.js` |

두 TLD 모두 바이트가 다르지만 `tag_bodies`에서 본문 선언이 달라지는 태그는 하나다. `META-INF/valang.tld`의 `codebase`는 소스 JAR에서 문자열 `None`, [Git](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main/resources/META-INF/valang.tld#L13-L15)과 기본 JAR에서 `empty`다. 같은 파일의 `validate`는 모두 `JSP`, `spring-commons-validator.tld`의 `javascript`는 모두 `empty`다. 소스 JAR로 리소스를 덮어쓰지 않는다. 본문 선언 대조만으로 JSP 동작까지 판단하지 않는다.

센터 소스 JAR의 첫 줄에는 `ValidWhenLexer`, `ValidWhenParser`, `ValidWhenParserTokenTypes` 3개에 `ANTLR 2.7.5 (20050128)` 표시가 있다. `ValangParser`·상수·토큰 관리자 등 8개에는 JavaCC 생성 표시가 있고 보조 파일에 `Version 3.0`과 `Version 4.0`이 섞여 있다. 문법 파일이 Git에 있어도 POM에는 생성 실행이 없다. `FieldChecks.java` 자체도 Commons Logging·Validator, Spring `Errors`, `ValidWhenLexer`·`ValidWhenParser`를 가져온다. `import`만으로 의존성 버전과 실제 클래스패스를 정할 수 없다.

## 같은 소스를 가리키는 클래스가 모두 일치하는가

**센터와 `javac -g` 조립본의 `SourceFile` 대응은 같지만, Java 314개 중 연결된 클래스가 모두 일치한 것은 178개다.** 한 클래스도 일치하지 않은 Java는 132개, 일부만 일치한 Java는 4개다. [보관 조립본](../verification/runtime/validation/options.md)은 센터 소스 JAR의 생성 Java도 그대로 썼다. 문법에서 파서를 새로 생성한 결과가 아니다.

| [소스 첫 줄](validation-sources.md) | Java별 클래스 일치 (전부 / 일부 / 없음) | 클래스 바이트 일치 / 불일치 |
| --- | ---: | ---: |
| ANTLR | 1 / 0 / 2 | 1 / 2 |
| JavaCC | 3 / 1 / 4 | 4 / 7 |
| 두 표시 없음 | 174 / 3 / 126 | 204 / 200 |
| 합계 | 178 / 4 / 132 | 209 / 209 |

센터와 PavLab은 클래스 418개가 경로·바이트까지 같다. 두 대조 후보 중 **209개는 PavLab과 조립본 모두**, 나머지 **209개는 PavLab만** 센터와 같다. 그러나 같은 Java에 연결된 클래스 전부를 한 묶음으로 보면 조립본만으로 일치하는 것은 **203개**다. 부분 일치 4개 묶음에 속한 클래스 43개 중 6개가 같고 37개가 다르기 때문이다. 클래스별 선별 복사나 서로 다른 소스·생성물의 혼합을 증명하지 않는다. 센터가 사용한 원본 개정판과 명령은 여전히 미확인(**HOLD**)이다.

먼저 확인할 차이는 다음과 같다. 방향은 센터 → 조립본이다.

- **MVC에서 쓰는 `FieldChecks`**: [지역변수 관련 상수 풀 항목 차이](../verification/runtime/validation/options.md)가 있다. 실제 소스 변경분과 컴파일러·디버그 옵션을 확인한다. 이 차이만으로 로직 변경을 단정하지 않는다.
- **ANTLR**: `ValidWhenLexer`는 상수 풀 배치, `ValidWhenParser`는 지역변수 관련 항목이 다르고 `ValidWhenParserTokenTypes`는 같다. `ValidWhenParser.g`의 개정판과 헤더의 2.7.5에 해당하는 실제 도구·옵션 및 생성 후 수정 여부가 필요하다.
- **JavaCC**: `ValangParser.java`를 가리키는 4개 중 `$JJCalls`만 같다. 본체는 `InnerClasses` 순서, `$1`·`$LookaheadSuccess`는 상수 풀 항목이 다르다. `JavaCharStream`은 디버그 표가 다르다. `valang.jj`의 생성 명령과 보조 파일 재사용 내역을 별도로 확인한다. 같은 패키지(`same-package`)라는 단서나 보조 파일의 버전으로 파서 생성기를 확정하지 않는다.

```sh
mise exec python@3.12.16 -- python -B -m tools.validation_inputs \
  --source build/phase9/05/original/source43 --repository build/phase7/center \
  --historical build/phase9/01 --assembly build/phase9/03 --entries |
  jq '.class_input_gaps | {by_header, by_source_match, first_differences,
       partial: [.by_source | to_entries[] | select(.value.javac_match == "partial") | .key]}'
```

`--assembly`는 `--historical`과 함께 사용한다. [복원 기록](../verification/runtime/recovery/module-results.json)에 고정한 조립 JAR과 `receipt.json`, 영수증의 입력 및 클래스 경로·major, [공개 트리와 센터 소스](validation-sources.md)를 대조한다. 양쪽 클래스의 패키지와 `SourceFile` 대응이 다르면 합산하지 않고 실패한다. `first_differences`는 각 표시별·부분 일치별 첫 차이와 MVC 소비 지점을 보여 준다. `--entries`를 붙이면 `by_source`에 클래스별 센터 `sha256`, `javac_sha256` 및 [대표 차이](../verification/runtime/validation/options.md)(`difference`, 동일하면 `null`)도 나온다. 별도 빌드나 다운로드를 하지 않는다.

## 마지막에 어느 리소스를 덮어썼는가

**네 후보 중 Git을 마지막에 적용한 16가지 순서만 센터 기본 JAR과 10/10 일치한다.** Git 단독도 포함되므로 먼저 다른 파일을 복사했는지, 복사했다면 어느 순서였는지는 알 수 없다. 기본 JAR은 정답 대조에만 쓰고 입력 후보에서 제외했다.

```sh
mise exec python@3.12.16 -- python -B -m tools.validation_inputs \
  --source build/phase9/05/original/source43 --repository build/phase7/center \
  --historical build/phase9/01
```

`--historical`은 센터 소스 JAR(`sources`)과 Git(`git`)에 [공개 포크의 태그 ZIP과 PavLab 보관 JAR](validation-sources.md)(`tag`, `pavlab`)을 추가한다. `tag.zip`과 `spring-modules-validation-0.9.jar`는 [기존 기준](../verification/runtime/validation/recipe.py)의 크기와 SHA-256을 확인했다. 이 옵션을 빼면 두 입력의 단독·정방향·역방향만 비교한다.

각 후보를 한 번 이하로 쓰고 빈 조합을 뺀 64가지 순서에서 메모리로 같은 경로의 앞 파일을 뒤 파일로 교체했다. 네 후보 모두 같은 10개 경로를 담고 있다. `resource_overlays.variants`에서 경로별 원본 바이트(`bytes`)와 CRLF만 LF로 바꾼 경우(`lf`)의 동률을 따로 읽는다.

| 위 표의 파일군 | 원본 바이트로 구별되는 묶음 (`=`는 구별 불가) | 줄바꿈 통일 후 |
| --- | --- | --- |
| `spring.handlers`, `placeholder.txt` | 모두 같음 | 모두 같음 |
| `ValidWhenParser.g`, `valang.jj` | 기본 JAR = Git = 태그 = PavLab / 소스 JAR | 모두 같음 |
| TLD 2개, `spring.schemas`, XSD 2개, JS 1개 | 기본 JAR = Git / 태그 = PavLab / 소스 JAR | 기본 JAR = Git / 태그 = PavLab = 소스 JAR |

마지막 여섯 파일은 **각각 하나만으로도** 세 가지 원본 결과를 구별한다. `resource_overlays.outcomes`는 일치 건수가 아니라 경로와 원본 바이트 전체가 같은 `orders`를 묶는다. `sources`가 마지막인 16가지는 2/10, `tag` 또는 `pavlab`이 마지막인 32가지는 4/10이다. 예컨대 `pavlab → git`과 `sources → git`은 같지만 역순은 각각 4/10과 2/10으로 다르다. 줄바꿈을 통일하면 역순 두 결과도 4/10으로 같아진다. 이 비교는 파일별 선별 복사·변환, 클래스 조립이나 공급자의 실제 명령을 입증하지 않는다. 재현 판정은 **HOLD**다.

## Git 모듈만 독립 빌드하기

목표는 **태그의 POM만으로 어떤 JAR이 나오는지** 확인하는 것이다. 아래는 [기존 부분 빌드](build-environment.md)와 분리한 재현 절차다. Bash, Python 3.12, JDK 8, Maven 3.9.16을 사용한다. [원본 빌드 A](../verification/runtime/line43.md)에서 준비한 Git 객체와 Maven 캐시 경로를 `objects`, `cache`에 지정한다. [센터 사본](build-environment.md)은 대조 전용이다. Maven에 넘기지 않는다.

```bash
set -euo pipefail
objects=build/phase5/runtime/objects.git
cache=build/phase7/maven43
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
name=spring-modules-validation
mvc=Presentation/org.egovframe.rte.ptl.mvc
mkdir -p build/phase8/03
run=$(mktemp -d "$PWD/build/phase8/03/run-XXXXXXXX")
mkdir "$run/src"
git -C "$objects" archive "$rev" "Presentation/$name" pom.xml "$mvc/pom.xml" \
  "$mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java" |
  tar -xf - -C "$run/src"
check=(python3 -m tools.validation_inputs --source "$run/src" --repository build/phase7/center)
"${check[@]}" >"$run/inputs.json"

jdk8=$(python3 -m tools.jdks --home 8)
export JAVA_HOME="$jdk8" PATH="$jdk8/bin:$PATH" TZ=UTC
mvn -v
cp -R "$cache" "$run/maven"
settings="$PWD/verification/web-sample/settings.xml"
module="$run/src/Presentation/$name"
stamp=$(git -C "$objects" show -s --format=%ct "$rev")
mvn -o -B -ntp -N -f "$module/pom.xml" -s "$settings" -gs "$settings" \
  -Dmaven.repo.local="$run/maven" -Dproject.build.outputTimestamp="$stamp" \
  -Dmaven.test.skip=true clean package | tee "$run/package.log"
"${check[@]}" --built-jar "$module/target/$name-0.9.jar" \
  --expect-resources-only --entries >"$run/result.json"
printf '대조 기록: %s\n' "$run"
```

- `mvn -v`에서 실제 JVM과 Maven 버전을 확인한다. 루트·MVC 파일은 대조에만 쓰며 `-f`는 0.9 POM을 직접 지정한다. `clean`으로 남은 클래스를 배제하고 `install`·`deploy`는 하지 않는다. 오프라인 플러그인 해석 실패는 입력 누락과 별개다. `outputTimestamp`는 이 실험의 포장 시각을 커밋 시각으로 지정한 것이지 센터의 설정이 아니다.
- 예상 결과는 컴파일할 Java가 없고 `local_build.git_resources_only`가 `true`인 JAR이다. 내장 POM 일치, Java·클래스 각각 0개, 리소스 10개 전부 경로·바이트 일치가 조건이다. 매니페스트와 해당 `pom.properties`는 판정에서 제외한다. **센터 클래스 재현에 성공했다는 뜻이 아니다.**
- 기존 부분 빌드 JAR로 이 조건을 대조하면 통과하고, 센터 기본 JAR을 `--built-jar`로 지정하면 클래스 418개가 있어 실패한다. [MVC 대조군](fieldchecks.md)처럼 센터 JAR을 소비해도 0.9를 소스에서 빌드한 것은 아니다.

2026-12-29 별도 실행에서 `clean package`와 `--expect-resources-only`가 모두 통과했다. JDK 8·Maven 3.9.16·UTC에서 위 방법으로 고정한 독립 JAR의 SHA-256은 `bf3b232f86ae144231084a74e6e821f2e04300027e3debd5bbd5a20a3c7afdd5`이다. 리소스만 담겼으며 센터 JAR이 아니다.

## 오프라인 대조

저장소 루트에서 Python 3.12로 실행한다. `--source`는 위 커밋의 원본 트리, `--repository`는 `org/egovframe/rte/`부터 Maven 경로를 유지한 센터 0.9 POM·기본 JAR·소스 JAR의 상위 폴더다. 로컬 산출물이 없으면 `--built-jar`를 생략한다.

```sh
python3 -m tools.validation_inputs --source build/phase7/source43 \
  --repository build/phase7/center \
  --built-jar build/phase7/source43/Presentation/spring-modules-validation/target/spring-modules-validation-0.9.jar \
  --entries
```

- 표준 출력은 JSON이다. `--entries`는 개별 경로·비압축 크기·원본 SHA-256까지 포함한다. 검사기는 내려받기·압축 해제 파일 작성·빌드·캐시 변경을 하지 않는다.
- 센터 3개와 Git 루트·MVC POM은 [원장](build-inputs.json)의 해당 URL에 고정한 크기·SHA-256과 대조한다. Git 0.9 POM은 센터와 바이트 비교한다. Git 모듈 전체는 최상위 `target/`을 제외하고 상대 경로순으로 `SHA-256 소문자 16진수`, 공백 두 칸, 경로, LF를 이은 UTF-8 목록의 SHA-256이 `17ec730bc686b4d4c9c539270a8dea988d84ea87a5eb19256566fde32edf5015`여야 한다. MVC `RteFieldChecks.java`의 기준은 `2ceddf8b43fa7ecedba5d147bbe8ba5e761b4ef4c85916441cf91100d6f2242f`다. 전체 Git 저장소나 배포자 서명 검증은 아니다.
- 필수 입력 누락·고정 바이트 불일치·중복 JAR 파일 경로는 종료값 1이다. 로컬 JAR 전체 해시는 고정하지 않는다. 기본값은 차이를 보고만 하며 `--expect-resources-only`를 붙이면 로컬 결과가 위 조건과 다를 때도 JSON 출력 후 1로 끝난다.

`tree_sha256`은 같은 목록 계산법을 JAR 루트 기준의 각 파일군에 적용한다. 없는 파일군은 건수 0으로만 표시한다. 소스 JAR 전체 해시와 **Java 입력 후보만의 해시**를 구별하고, [JAR 포장 차이](jar-comparison.md)와 무관하게 리소스 선택을 확인할 수 있다.

| 파일군 | 건수 | 목록 SHA-256 |
| --- | ---: | --- |
| `sources.tree_sha256.java` | 314 | `f295b07eafeb34513998525aac5554108e55a90d1008482a74e85815b49c332c` |
| `binary.tree_sha256.classes` | 418 | `430a069d953e1420eb918870e36359982697354afcdeaf341a13548e10ebb50c` |
| Git·부분 빌드·기본 JAR의 `tree_sha256.resources` | 10 | `ea62fd99099abdba3846b0d1c9b7902f017f88082176b944bf8c22ee33d2a0e2` |
| `sources.tree_sha256.resources` | 10 | `2cf04d8ca61879f7a6499205ef9c170de0456baf2e331e0b9c7a4988043e21eb` |

재빌드를 판정하려면 센터에 ① 사용한 소스 개정판과 변경분, ② 제공된 파서 사용 여부와 재생성 시 도구·옵션, ③ 클래스별 컴파일 대상·의존성 버전, ④ 리소스 선택과 클래스 조립 순서·명령을 확인한다. 그 전에는 센터 기본 JAR을 사용한 **소비 시험**과 Git에서의 **0.9 재빌드**를 분리한다.
