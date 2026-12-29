# 실행환경 · Git과 센터 소스 JAR의 파일별 대조

2026-12-30 KST · [태그·커밋 원장](releases.csv) · [센터 파일 크기·SHA-256](build-inputs.json) · [대조 도구](../tools/source_compare.py)

**MVC 4.3.2의 39개, 5.1.0의 37개 파일은 각각 해당 Git 모듈과 소스 JAR에서 경로와 SHA-256이 모두 같다.** 반면 4.3.2 MVC가 쓰는 validation 0.9는 Java 314개가 소스 JAR에만 있고, Git에도 있는 리소스 10개 중 8개는 바이트가 다르다. MVC 소스가 일치하더라도 이 의존 모듈을 Git만으로 재빌드할 수 있다는 결론은 나오지 않는다.

| Git 기준 모듈 | 센터 `sources` | 일치 `equal` | 변경 `changed` | Git에만 `missing` | JAR에만 `extra` |
| --- | --- | ---: | ---: | ---: | ---: |
| [v4.3.2-Final · MVC](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main) | [4.3.2](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2-sources.jar) | 39 | 0 | 0 | 0 |
| [v5.1.0-Beta-2 · MVC](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/main) | [5.1.0](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0-sources.jar) | 37 | 0 | 0 | 0 |
| [v4.3.2-Final · spring-modules-validation](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main) | [0.9](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) | 2 | 8 | 0 | 314 |

## 같은 `5.1.0` 주소에 남은 두 Beta의 단서

**공통 34좌표 중 30개는 보관한 파일에서 Beta-2에만 있는 내용이 확인되고, 4개는 두 태그를 구별할 수 없다.** 원장에 고정한 두 Git 커밋과 센터 보관본 한 묶음의 대조다. 두 차례 게시를 관측한 것이 아니다. 첫 Beta 시점의 원본·미게시 여부, 파일별 교체 또는 유지 이력, 실제 조립 커밋은 [공급자 기록](../contribution/supplier.md)이 필요하다. **HOLD**를 유지한다.

| 소스 JAR의 전체 소스 트리 | 소스·기본 JAR에 각각 내장된 POM 원문 | JAR 좌표 | 예시 |
| --- | --- | ---: | --- |
| Beta-2만 | 양쪽 JAR 모두 Beta-2만 | 10 | MVC, Batch |
| Beta-2만 | 두 태그 공통 | 14 | `egovframe-rte-fdl-access`, `egovframe-rte-fdl-excel` |
| 두 태그 공통 | 양쪽 JAR 모두 Beta-2만 | 3 | Boot Logging, Spring AI, JPA |
| 두 태그 공통 | 두 태그 공통 | 4 | Data MongoDB, Reactive MongoDB·R2DBC·Redis |

- JAR 31좌표 중 **27개**에서 차수를 구별하는 단서가 있다. 단, 기본 JAR 자체에서 구별되는 것은 내장 POM 13개다. 소스만 구별되는 14개에 그 결과를 옮겨 기본 JAR의 빌드 커밋을 추정하지 않는다. 바이트코드 및 JAR 전체 일치는 [재빌드 대조](jar-comparison.md)의 별도 기준이다.
- POM 전용인 루트·Boot 부모·웹 부모 3개는 별도 게시 POM 원문이 Beta-2에만 일치한다. 별도 POM은 이 셋과 JAR 좌표 10개에서 관측했고 **21개는 미관측**이다. 내장 POM을 별도 게시 건으로 세지 않는다. POM은 주석·공백을 포함한 원문 기준이며 [XML 선언 차이](build-environment.md)와 다르다.
- 역할이 반대 태그를 가리키거나 POM 원문끼리 다른 `contradictory`, 두 태그 모두와 불일치한 `neither`, 필수 근거가 없는 `missing`은 이번 좌표별 종합 판정에서 각각 0개다. 셋이 겹치면 앞선 판정을 우선하고 각 역할의 결과는 남긴다. JAR 좌표는 전체 소스와 두 내장 POM이 필수이고, 별도 POM은 있을 때만 종합에 반영한다. POM 전용은 별도 POM만 본다. `both`는 관측했으나 구별할 수 없는 경우다.

```sh
mkdir -p build/phase16/04
out=$(mktemp -d build/phase16/04/run-XXXXXXXX)/publications.json
mise exec python@3.12.16 -- python -B -m tools.source_compare \
  --beta-objects build/phase5/runtime/objects.git --sources build/phase7/center \
  --beta-publications --beta-poms build/phase5/web/run-nny7_fmv/maven \
  --beta-poms build/phase9/26/repo --output "$out"
jq '.publications.counts' "$out"
jq -r '.publications.coordinates | to_entries[] | .key as $gav | .value |
  [$gav,.roles.source_tree,.roles.source_pom,.roles.binary_pom,.roles.pom,.joint] | @tsv' "$out"
```

`--beta-publications`는 누락 좌표도 출력한다. `files`에 원장 없음(`unpinned`), 원장 파일 없음(`cache-missing`), 원장 대조 완료(`verified`), 추가 Maven 캐시(`maven-cache`)를 구분한다. 추가 캐시의 별도 POM은 `_remote.repositories`에 `>egovframe=`가 있는 것만 쓴다. 이 표시는 출처 인증이 아니다. 원장과 크기·해시가 다르거나 별도 POM 보관본끼리 다르면 입력 오류로 중단한다. 종료 0은 대조 완료이지 배포 승인이나 게시 이력 확정이 아니다.

## 5.1.0 소스 JAR로 두 Beta를 구별할 수 있는가

**보관한 한 묶음 31개 중 24개는 Beta-2에만 일치하고, 7개는 두 태그 모두와 일치한다.** 각 게시 시점의 소스 JAR을 따로 확보한 것이 아니다. 첫 Beta 당시 파일과 Maven 게시·교체 시점, 실제 빌드 커밋, 정식 출시 여부는 미확인이다. [기본 JAR](jar-comparison.md) 판정이나 배포 보류를 바꾸지 않는다.

| 같은 5.1.0 소스 JAR 31개와 대조한 태그 | 모듈 전체 일치 | 일치 파일 | 변경 | Git에만 | JAR에만 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/tree/cd9938f5471a0f17afc8fbb234b15703f1d8f918) | 7 | 610 | 118 | 0 | 0 |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1) | 31 | 728 | 0 | 0 | 0 |

- 두 태그에서 같은 610개 경로로는 구별할 수 없다. 전부 같은 모듈은 `boot.starter.logging`, `rte.ai.springai`, `rte.psl.data.jpa`, `rte.psl.data.mongodb`, `rte.psl.reactive.mongodb`, `rte.psl.reactive.r2dbc`, `rte.psl.reactive.redis`다(디렉터리의 `org.egovframe.` 생략).
- 첫 Beta와 다른 118개는 Java 116개와 `org/egovframe/rte/fdl/` 아래 `access/config/package.html`·`security/config/package.html`이다. 두 태그 모두 비교 범위에서 누락된 소스 파일은 없다. MVC 37개 중 28개는 공통이고 9개가 다르다. 예를 들어 `upload/EgovMultipartFiles.java`의 SHA-256 앞 12자리는 첫 Beta `ff8cbd58f8cb`, Beta-2와 보관본 `9570fdbbb150`이다. `filter/HTMLTagFilter.java` 자체는 공통이지만 같은 폴더의 `HTMLTagFilterRequestWrapper.java`는 다르다.
- 아래 명령은 로컬 태그의 커밋과 루트 POM을 원장에 맞추고 Git 객체에서 직접 읽는다. 두 태그의 JAR 모듈 좌표와 원장의 소스 좌표가 다르거나 보관 JAR이 없거나 크기·해시가 다르면 실패한다. POM 전용 모듈과 생성 메타데이터는 일치 근거로 쓰지 않는다. JSON의 `matches`는 **모든 비교 파일**이 일치한 태그 목록이다. 두 번째 명령은 차이가 있는 경로와 양쪽 해시를 모두 출력한다.

```sh
mkdir -p build/phase15/06
out=$(mktemp -d build/phase15/06/run-XXXXXXXX)/betas.json
mise exec python@3.12.16 -- python -B -m tools.source_compare \
  --beta-objects build/phase5/runtime/objects.git --sources build/phase7/center --output "$out"
jq -r '.modules[] | .tags[] | .module as $m | .files | to_entries[] |
  select(.value.status != "equal") |
  [$m,.key,.value.status,.value.git_sha256,.value.sources_sha256] | @tsv' "$out"
```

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

- `--module`은 네트워크나 Git 이력을 조회하지 않는다. 입력 JAR 자체의 `sources_sha256`을 기록하지만 원장 검사는 위 `cache` 단계에서 한다. 출력은 입력 모듈과 JAR 밖에 둔다.
- `src/main/java/`와 `src/main/resources/` 아래 일반 파일의 상대 경로를 JAR 루트에 맞춘다. `src/test`, `target`, 모듈 루트 POM은 대상이 아니다. JAR을 디스크에 풀지 않고 압축을 푼 각 파일의 바이트를 해시한다. 줄바꿈·공백·인코딩을 변환하지 않는다.
- 디렉터리 항목은 세지 않는다. Git에 같은 경로가 없는 `META-INF/MANIFEST.MF`와 `META-INF/maven/<그룹>/<아티팩트>/pom.xml`·`pom.properties`만 `metadata`로 분리한다. 두 MVC는 각각 3개, validation은 매니페스트 1개다. TLD와 Spring 설정 파일은 비교에 남는다.
- `files`의 키는 JAR 기준 상대 경로다. 값은 `status`, 모듈 기준 `git_path`, `git_sha256`, `sources_sha256`이며 없는 쪽은 `null`이다. `counts`가 네 상태의 합계를 보여 준다. 종료값 0은 **대조 완료**다. 차이가 있어도 JSON을 쓴다. JAR 경로 중복, 두 Git 루트의 같은 경로, 비교할 Git 파일 부재 등 입력 오류는 종료값 1이다.
