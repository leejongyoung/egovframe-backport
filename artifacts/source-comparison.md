# 실행환경 · Git과 센터 소스 JAR의 파일별 대조

2026-12-29 KST · [태그·커밋 원장](releases.csv) · [센터 파일 크기·SHA-256](build-inputs.json) · [대조 도구](../tools/source_compare.py)

**MVC 4.3.2의 39개, 5.1.0의 37개 파일은 각각 해당 Git 모듈과 소스 JAR에서 경로와 SHA-256이 모두 같다.** 반면 4.3.2 MVC가 쓰는 validation 0.9는 Java 314개가 소스 JAR에만 있고, Git에도 있는 리소스 10개 중 8개는 바이트가 다르다. MVC 소스가 일치하더라도 이 의존 모듈을 Git만으로 재빌드할 수 있다는 결론은 나오지 않는다.

| Git 기준 모듈 | 센터 `sources` | 일치 `equal` | 변경 `changed` | Git에만 `missing` | JAR에만 `extra` |
| --- | --- | ---: | ---: | ---: | ---: |
| [v4.3.2-Final · MVC](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main) | [4.3.2](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2-sources.jar) | 39 | 0 | 0 | 0 |
| [v5.1.0-Beta-2 · MVC](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/main) | [5.1.0](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0-sources.jar) | 37 | 0 | 0 | 0 |
| [v4.3.2-Final · spring-modules-validation](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main) | [0.9](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) | 2 | 8 | 0 | 314 |

5.1.0의 센터 버전과 Git 태그명은 다르다. 여기서는 `v5.1.0-Beta-2`의 고정 커밋과 비교했다. 소스 일치가 정식 출시 여부나 실제 빌드에 쓴 커밋을 확정하지는 않는다.

## 전체 모듈에서의 차이

기본 JAR 59개 중 센터 소스 JAR을 받은 **57개**에서 경로와 SHA-256을 비교했다. POM 모듈과 생성된 빌드 디렉터리는 제외했다. [실행환경 비교 원장](build-environment.md)의 파일만 사용했다.

| Git 태그 | JAR 모듈 | 소스 JAR 비교 | 모든 파일 일치 | 파일 차이 | 소스 JAR 미관측 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2-Final | 28 | 26 | 22 | 4 | 2 |
| 5.1.0-Beta-2 | 31 | 31 | 31 | 0 | 0 |

4.3.2에서 validation 외에 차이가 난 세 모듈은 `fdl.access`·`fdl.crypto`·`fdl.security`다. 각 모듈의 4.2.0·4.3.0·4.3.1 XSD 세 개씩, 총 아홉 개가 Git에만 있었다. Java 파일이 빠진 경우와 구분한다. `psl.data.jpa`·`psl.data.mongodb`는 센터 기본 JAR에 메타데이터만 있고 소스 JAR 요청은 404여서 일치율의 분모에 넣지 않았다. [바이너리 비교](jar-comparison.md)는 별도 결과다.

## MVC · 어느 파일이 일치하는가

두 모듈 모두 `src/main/java/`의 Java 26개, 같은 트리의 `package.html` 12개(4.3.2)·10개(5.1.0), `src/main/resources/META-INF/taglib.tld` 1개를 포함한다. 아래는 **각 버전 안에서** Git과 JAR의 해시가 같은 사례다. `M/`은 `org/egovframe/rte/ptl/mvc/`다.

| 버전 | JAR 경로 | Git = 센터 SHA-256 |
| --- | --- | --- |
| 4.3.2 | `M/validation/RteFieldChecks.java` | `2ceddf8b43fa7ecedba5d147bbe8ba5e761b4ef4c85916441cf91100d6f2242f` |
| 4.3.2 | `M/filter/HTMLTagFilter.java` | `a6eed02831a400d226f714970ca5c8d03c1607bc1969de89feb2a3037001a666` |
| 5.1.0 | `M/filter/HTMLTagFilter.java` | `9e3642ffe3a41c8e568163a22fcfe23dff8e307dbc871f8ade0567be11c75ac6` |
| 5.1.0 | `M/upload/EgovMultipartFiles.java` | `9570fdbbb15000e02827e34a69cc2e1b4aae3add0cdaad3a45f4050af048cfc0` |
| 두 버전 | `META-INF/taglib.tld` | `f402b50a786c89e7c09dd9012c4990102e2e61e43790facaeced87c7e3edaf96` |

**버전 간**에는 공통 경로 30개 중 위 TLD와 `M/` 아래 `context`, `cookie`, `session`, `token`, `validation`의 `package.html`만 바이트가 같다. 두 버전에 공통인 Java 20개는 모두 다르다. 따라서 두 계열을 같은 소스로 간주하거나 파일 수 26만으로 패치 적용 여부를 판단할 수 없다.

## validation · Git에 없는 Java와 서로 다른 리소스

4.3.2의 [RteFieldChecks.java](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java#L21-L43)가 상속하는 `org/springmodules/validation/commons/FieldChecks.java`는 0.9 소스 JAR에서 `extra`다. Git 쪽 해시는 없고 센터 쪽은 `c1c3c07ab3d8e6fa35179c695485f10c31a9ecbb5769136092b582434511fbdd`다. 나머지 `extra` 313개도 모두 Java다.

`V/` = `org/springmodules/validation/`. 아래는 Java를 뺀 전체 경로다. 두 열은 SHA-256 앞 12자리이며, 판정과 JSON은 64자리 전체를 쓴다.

| 경로 | Git | 센터 소스 JAR | 판정 |
| --- | --- | --- | --- |
| `META-INF/spring.handlers` | `2a234d1d9c3f` | `2a234d1d9c3f` | equal |
| `placeholder.txt` (0바이트) | `e3b0c44298fc` | `e3b0c44298fc` | equal |
| `META-INF/spring-commons-validator.tld` | `6d64b4932549` | `246ba56c2671` | changed |
| `META-INF/spring.schemas` | `b7063568f2fd` | `f0219aad743d` | changed |
| `META-INF/valang.tld` | `5973ec8ff0da` | `880c830d7017` | changed |
| `V/bean/conf/loader/xml/validation.xsd` | `a7306afe4f51` | `09da8f7eedf2` | changed |
| `V/bean/conf/namespace/validator-2.0.xsd` | `e6b495822b52` | `d78718637104` | changed |
| `V/commons/validwhen/ValidWhenParser.g` | `403e5492dbbe` | `b790c2b1441e` | changed |
| `V/valang/javascript/valang_codebase.js` | `dac705cd5567` | `2922cdb1c9d9` | changed |
| `V/valang/parser/valang.jj` | `ac0f2e5bc0f3` | `1771403c22a6` | changed |

`spring.schemas`는 줄 끝의 CR을 빼고 보면 센터 소스 JAR의 마지막 매핑 앞에 빈 줄이 하나 더 있다. 모든 `changed`가 동작 차이를 뜻하지는 않는다. 반대로 `valang.tld`에는 태그 선언 차이도 있으므로 소스 JAR의 리소스로 Git 파일을 일괄 교체하지 않는다. [validation 입력 대조](validation-inputs.md)에서 **기본 JAR**의 리소스와 클래스, 파서 생성 단서를 별도로 확인할 수 있다.

## 같은 입력으로 다시 비교하기

저장소 루트에서 Python 3.12를 사용한다. `build/phase7/source43`과 `build/phase7/source51`에는 위 두 커밋의 원본 트리를 각각 준비한다. 줄 끝을 자동 변환하거나 파일을 덧붙이지 않는다. 첫 명령은 [비교 원장](build-inputs.json)의 `runtime_comparisons` 전체를 대상으로 누락 파일을 받고 크기·SHA-256을 검사한다. 캐시가 이미 있으면 `--fetch`를 빼고 오프라인으로 검사한다.

```sh
python3 -m tools.cache --runtime --repository build/phase7/center --fetch
repo=build/phase7/center/org/egovframe/rte
mvc=org.egovframe.rte.ptl.mvc
out=build/phase7/13
python3 -m tools.source_compare --module "build/phase7/source43/Presentation/$mvc" \
  --sources "$repo/$mvc/4.3.2/$mvc-4.3.2-sources.jar" --output "$out/mvc-4.3.2.json"
python3 -m tools.source_compare --module "build/phase7/source51/Presentation/$mvc" \
  --sources "$repo/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0-sources.jar" \
  --output "$out/mvc-5.1.0.json"
python3 -m tools.source_compare --module build/phase7/source43/Presentation/spring-modules-validation \
  --sources "$repo/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar" \
  --output "$out/validation-0.9.json"
```

- `source_compare`는 네트워크나 Git 이력을 조회하지 않는다. 입력 JAR 자체의 `sources_sha256`을 기록하지만 원장 검사는 위 `cache` 단계에서 한다. 출력은 입력 모듈과 JAR 밖에 둔다.
- `src/main/java/`와 `src/main/resources/` 아래 일반 파일의 상대 경로를 JAR 루트에 맞춘다. `src/test`, `target`, 모듈 루트 POM은 대상이 아니다. JAR을 디스크에 풀지 않고 압축을 푼 각 파일의 바이트를 해시한다. 줄바꿈·공백·인코딩을 변환하지 않는다.
- 디렉터리 항목은 세지 않는다. Git에 같은 경로가 없는 `META-INF/MANIFEST.MF`와 `META-INF/maven/<그룹>/<아티팩트>/pom.xml`·`pom.properties`만 `metadata`로 분리한다. 두 MVC는 각각 3개, validation은 매니페스트 1개다. TLD와 Spring 설정 파일은 비교에 남는다.
- `files`의 키는 JAR 기준 상대 경로다. 값은 `status`, 모듈 기준 `git_path`, `git_sha256`, `sources_sha256`이며 없는 쪽은 `null`이다. `counts`가 네 상태의 합계를 보여 준다. 종료값 0은 **대조 완료**다. 차이가 있어도 JSON을 쓴다. JAR 경로 중복, 두 Git 루트의 같은 경로, 비교할 Git 파일 부재 등 입력 오류는 종료값 1이다.
