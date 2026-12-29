# 계열별 재빌드 환경 명세

**2026-12-29 KST 기준: 실행환경 태그의 빌드와 센터 포크 재현은 별개입니다.** [4.3.2](../verification/runtime/line43.md)는 독립 빌드 30/31, 센터 validation을 사용한 대조군 30/30입니다. [5.1.0 Beta-2](../verification/runtime/line51.md)는 패키징을 포함한 `verify` 34/34입니다. 두 빌드 모두 전체 시험을 생략했고 MVC 정상 기능만 별도로 확인했습니다. [포크 원장](integrity.md)의 수정 커밋이나 공급자 환경을 확정한 결과가 아닙니다.

| 작업 | 입력 | 비교 대상 |
|---|---|---|
| 실행환경 | [태그별 Git 커밋·루트 POM](releases.csv), 하위 모듈, 실제로 선택된 `-egov.N` 등 의존성 | 같은 태그의 실행환경 POM과 모듈별 배포 파일 |
| Spring 등 센터 포크 | 제품별 수정 커밋·전체 빌드 프로젝트, 생성 입력, 실제 의존성 | [배포 POM](poms.csv)·[기본 JAR](checksums.csv)·[소스 JAR](../upstream/sources.csv). BOM은 POM만 비교 |
| 공개 OSS 대조 | 같은 기본 버전의 공개 커밋과 그 래퍼 | 원본 설정과 수정본의 차이를 확인할 기준. 센터의 분기점·수정 커밋으로 대체 불가 |

## 1. 실행환경 루트에서 고정할 값

[릴리스별 커밋과 루트 POM 해시](releases.csv)로 작업 트리를 선택합니다. 표는 네 원본 POM의 `modules`, `properties`, `build` 선언을 대조한 값입니다. 같은 열의 두 태그에 공통인 값만 묶었습니다.

| 항목 | [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml#L876-L997) · [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L890-L1011) | [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L903-L1024) · [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1027-L1179) |
| --- | --- | --- |
| 루트 `artifactId` / 버전 | `org.egovframe.rte.root` / `4.3.1` 또는 `4.3.2` | `egovframe-rte-root` / 둘 다 `5.1.0` |
| 루트 직속 모듈 | [30개](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L11-L56) · Boot 3, Presentation 3, AI 없음 | [33개](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L11-L61) · Boot 4, Presentation 2, AI 3 |
| `java.version` / 컴파일 `release` | `1.8` / `8` (`java.release.version`) | `17` / `17` (`java.version`) |
| Compiler / Lombok 처리기 | 3.14.0 / 1.18.36 | 3.16.0 / 1.18.48 |
| Source / Javadoc | 3.3.1 / 3.11.2 | 3.4.0 / 3.12.0 |
| Surefire / JaCoCo | 3.5.2 / 0.8.12 | 3.6.0 / 0.8.15 |

- 네 루트 모두 `org.egovframe.rte` 그룹의 `pom` 프로젝트이며 기본 목표는 `install`입니다. 소스·보고서 인코딩은 UTF-8, Compiler의 `parameters`는 `true`입니다. `release`는 컴파일 대상입니다. Maven 실행 JVM이나 실제 `javac` 버전은 이 값으로 정할 수 없습니다.
- 표에서 생략한 Batch 1, Foundation 12, Integration 2, Persistence 7, Parent 2개는 두 계열의 경로가 같습니다. 5.1에는 `Presentation/spring-modules-validation`이 없고 Boot 경로가 바뀌며 logging 스타터와 AI의 core·langchain4j·springai가 들어갑니다. 모듈 수가 같아도 해당 태그의 경로별 `pom.xml`과 대조합니다. 선언 순서가 실제 빌드 순서이거나 모든 모듈이 JAR을 만든다고 가정하지 않습니다.
- **두 Beta는 로컬 Maven 저장소를 공유하지 않습니다.** 루트 GAV가 같아도 Framework가 `6.2.19`에서 `6.2.19-egov.2`로 바뀝니다. [Beta-2의 Enforcer 3.6.3](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1150-L1177)은 Micrometer 전이 의존성까지 검사합니다. 일반판과 `-egov.2`를 허용하는 규칙만으로 실제 선택 버전을 확정하지 말고 모듈별 해석 결과를 보관합니다.

## 2. 실행환경 배포 파일과 Git의 대응

[추가 입력 기록](build-inputs.json)의 `runtime_comparisons`에는 **128개**의 공식 URL·크기·SHA-256 관측값이 있습니다. 기존 비교 파일 18개에 두 태그의 나머지 기본 JAR 56개와 소스 JAR 54개를 추가했습니다. 두 태그의 `jar` 모듈 59개에서 기본 JAR 59개, 소스 JAR 57개입니다. 4.3.2 `org.egovframe.rte.psl.data.jpa`와 `org.egovframe.rte.psl.data.mongodb`의 기본 JAR에는 매니페스트와 Maven 메타데이터만 있고 소스 JAR 요청은 404였습니다. 두 파일은 `metadata_only`로 별도 확인합니다. 클래스 비교 성공으로 해석하지 않습니다.

```sh
python3 -m tools.cache --runtime --repository build/phase7/center --fetch
python3 -m tools.cache --runtime --repository build/phase7/center
```

`--fetch`는 누락 파일만 받습니다. 기존 파일의 바이트가 바뀌면 덮어쓰지 않고 실패합니다. 센터의 게시 목록 전체나 독립적으로 서명된 원본 증명은 아닙니다. 아래 표의 두 POM은 각각 Git 원문과 센터 Maven 파일의 해시가 같고, 기본·소스 JAR 안의 `META-INF/maven/…/pom.xml`도 해당 MVC POM과 같았습니다.

| Git의 MVC POM | 센터 루트 POM | 센터 MVC POM · 기본 JAR |
|---|---|---|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/Presentation/org.egovframe.rte.ptl.mvc/pom.xml) | [4.3.1](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.root/4.3.1/org.egovframe.rte.root-4.3.1.pom) | [POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.1/org.egovframe.rte.ptl.mvc-4.3.1.pom) · [JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.1/org.egovframe.rte.ptl.mvc-4.3.1.jar) |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml) | [4.3.2](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.root/4.3.2/org.egovframe.rte.root-4.3.2.pom) | [POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2.pom) · [JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2.jar) |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/pom.xml) | [5.1.0](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-root/5.1.0/egovframe-rte-root-5.1.0.pom) | [POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.pom) · [JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.jar) |

- 조회한 `5.1.0`의 두 POM은 [첫 Beta 루트](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml)·[MVC](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/Presentation/org.egovframe.rte.ptl.mvc/pom.xml)와는 다릅니다. 첫 Beta 당시의 배포본은 별도로 확보해야 합니다. 현재 파일의 출처를 커밋까지 입증한 것은 아닙니다.
- 세 기본 JAR 모두 `Created-By: Maven JAR Plugin 3.4.1`, `Build-Jdk-Spec: 17`입니다. **4.3의 컴파일 목표 8과 구별**합니다. 각 Javadoc JAR의 `index.html`에는 Javadoc 17과 KST 생성 시각이 있습니다. 예를 들어 [4.3.2](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2-javadoc.jar)는 `Mon Nov 16 17:42:45 KST 2026`입니다. 이 값으로 JDK 패치 버전이나 ZIP 시각을 추정하지 않습니다.
- [4.3.2 MVC 소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2-sources.jar)의 `.java` 26개는 [Git의 `src/main/java`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java)와 상대 경로와 바이트가 모두 같았습니다. 의존 모듈의 입력까지 갖췄다는 뜻은 아닙니다.

### 같은 `5.1.0`에서 첫 Beta와 Beta-2를 구별하는 근거

**센터 보관본과 두 고정 커밋을 대조하면 34개 좌표 중 16개는 POM 원문이 Beta-2에만 일치합니다. 이 중 XML 선언으로도 구별되는 좌표는 루트·Boot 부모·웹 부모·Batch 4개입니다.** 첫 Beta에만 일치하거나 둘 다 불일치한 좌표는 없습니다. 2026-12-30 KST 센터 루트 재조회는 HTTP 400이어서 아래는 현재 서버가 아닌 기존 파일의 결과입니다.

| 근거 | 좌표 수 | 원문: Beta-2만 / 양쪽 | XML: Beta-2만 / 양쪽 |
|---|---:|---:|---:|
| 별도 게시 `.pom` | 13 | 7 / 6 | 3 / 10 |
| 기본 JAR 내장 POM | 31 | 13 / 18 | 1 / 30 |
| 소스 JAR 내장 POM | 31 | 13 / 18 | 1 / 30 |
| 중복을 뺀 루트와 하위 모듈 | 34 | 16 / 18 | 4 / 30 |

기본·소스 JAR의 POM은 31쌍 모두 같고 별도 POM까지 있는 10개도 일치했습니다. 나머지 **21개는 내장 POM만** 확인했습니다. 별도 POM 13개 중 루트·MVC는 [원장](build-inputs.json)으로도 대조하고, Maven 캐시에서는 `_remote.repositories`의 `>egovframe=` 표기가 있는 파일만 집계했습니다. 로컬 `install`이나 해당 표기 자체가 게시 출처를 인증하지는 않습니다.

- **직접 선언 차이:** 루트의 Spring Framework BOM 버전은 `6.2.19` → `6.2.19-egov.2`입니다. 루트와 [Boot 부모](../contribution/boot-review.md)·[웹 부모](../verification/web-sample/versions.md)에는 `micrometer.egov.version=1.15.12-egov.2`가 추가됐습니다. Batch의 내장 POM에는 `spring-data-commons` 및 Micrometer `commons`·`core`·`observation` 직접 의존성이 추가됐습니다.
- **원문만 구별되는 12개:** AI 3개, Boot 스타터 4개, Foundation의 FileHandling·String, Integration의 Integration, Persistence의 JPA, Presentation의 MVC입니다. 이 중 별도 POM으로도 확인한 것은 Boot Logging·FileHandling·String·MVC입니다. 나머지 18개 좌표는 원문도 같아 모듈 POM만으로 차수를 구별할 수 없습니다.
- **상속과 판정 한계:** XML은 주석과 텍스트 양끝 공백을 제외한 표준화 비교입니다. JAR 모듈 31개 모두 같은 `egovframe-rte-root:5.1.0`을 부모로 선언합니다. 자식 XML이 같아도 어느 시점의 부모·BOM을 해석했는지에 따라 입력이 달라집니다. 실제 유효 POM, 해석된 의존성, 게시 시각별 커밋과 조립 명령은 미확인입니다. **HOLD**입니다.

저장소 루트에서 [두 커밋](releases.csv)의 Git 객체와 센터 보관본만 읽습니다. `modules`의 `urls`는 확인한 파일 종류별 주소, `raw`와 `xml`은 일치하는 태그(`both`는 양쪽, `neither`는 어느 쪽도 아님)입니다. `git_changes`는 직접 선언한 속성 값과 의존성 그룹·이름의 증감만 보여 줍니다. 캐시 간 불일치나 내장 POM 누락은 오류이며 종료 0은 비교 완료만 뜻합니다.

```sh
mkdir -p build/phase15/05
out=$(mktemp -d build/phase15/05/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.build_matrix \
  --objects build/phase5/runtime/objects.git --input build/phase7 \
  --beta-poms build/phase5/web/run-nny7_fmv/maven --beta-poms build/phase9/26/repo \
  --output "$out/beta.json"
```

### 4.3.2에서 추가 입력이 필요한 사례

위 커밋의 실행환경 루트에서 JDK 8·Maven 3.9.16, 별도 로컬 저장소로 실행한 **부분 빌드**입니다. 아래는 저장소 경로 등을 뺀 모듈 선택과 옵션입니다. 공개 [CI의 `package`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/.github/workflows/mavenBuild.yml#L19-L43)나 전체 `clean install` 결과가 아닙니다.

```sh
mvn -pl :org.egovframe.rte.ptl.mvc,:org.egovframe.rte.psl.dataaccess,:org.egovframe.rte.fdl.idgnr,:org.egovframe.rte.fdl.property \
  -am -DskipTests -Dmaven.javadoc.skip=true -Dmaven.source.skip=true install
```

1. [루트의 0.9 선언](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L169)과 [MVC 의존성](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41)에 따라 `-am`이 `org.egovframe.rte:spring-modules-validation:0.9`도 빌드했습니다. [이 모듈](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main)에는 리소스만 있고 [POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/pom.xml)은 루트 부모를 선언하지 않습니다. Compiler 3.15.0은 `No sources to compile`을 기록했고 JAR 플러그인 3.5.0이 만든 21,000바이트 JAR에는 `.class`가 없었습니다. MVC [RteFieldChecks.java](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java#L21-L43)에서 `org.springmodules.validation.commons.FieldChecks`를 찾지 못했습니다.
2. 센터 [0.9 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)은 Git과 같지만 [기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)은 475,072바이트, `.class` 418개이며 `FieldChecks.class`가 있습니다. [소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)에도 `FieldChecks.java`를 포함한 `.java` 314개와 `valang.jj`, JavaCC 생성 표시가 있는 `ValangParser.java`가 있습니다.
3. **공개 소스가 없는 것이 아니라 Git 모듈에 어떻게 반영했는지가 미확인**입니다. 원본 트리와 변경분, 소스·리소스 배치, 제공된 파서 사용 여부 또는 생성기 버전·옵션, 컴파일 의존성과 조립 절차가 필요합니다. 배포 JAR을 별도 입력으로 쓰는 소비 시험은 가능하지만 그 경우 0.9 자체를 재빌드했다고 세지 않습니다.

### Phase 14 · 45 — 센터 기본 JAR의 포장 도구를 어디까지 식별할 수 있나

**센터 59개 모두 `Created-By: Maven JAR Plugin 3.4.1`, `Build-Jdk-Spec: 17`입니다. Maven 본체나 압축 라이브러리의 실제 버전은 미확인입니다.** 2026-12-29 KST에 [원장](build-inputs.json)의 크기·SHA-256과 일치하는 기본 JAR 4.3.2 계열 28개(Validation 0.9 포함)와 Beta-2 31개를 읽었습니다. 이 표기는 실행환경 JAR에 한정하며 내장 의존성이나 Spring 포크의 제작 도구로 확대하지 않습니다.

| 독립 반복 A·B의 입력 | 로컬 로그의 JAR 플러그인 / 매니페스트의 JDK 규격 | 로컬 A ↔ B 전체 해시 | 센터와 매니페스트 일치 | 센터와 ZIP 필드 일치 / 공통 항목 | 센터와 압축 데이터 일치 / 같은 내용의 파일 | 센터와 전체 해시 일치 |
|---|---|---:|---:|---:|---:|---:|
| [4.3.2 macOS 원본](reproduction43.md) | 3.5.0 / 1.8 | 27/27 | 0/27 | 954/954 | 109/109 | 0/27 |
| [Beta-2 macOS 원본](reproducibility.md) | 3.5.0 / 17 | 31/31 | 0/31 | 1,270/1,270 | 778/778 | 0/31 |
| [Beta-2 Linux 독립 컴파일](reproduction51.md) | 3.4.1 / 17 | 31/31 | 31/31 | 1,270/1,270 | 809/809 | 0/31 |

센터 대비 수치는 A와 B **각각**의 결과입니다. 4.3.2는 두 번 다 종료 1로 MVC가 없어 비교하지 못했습니다. Validation 보충 빌드와 섞지 않았습니다. Beta-2 두 행은 같은 좌표의 별도 실험입니다.

- **플러그인과 본체:** 세 실험 모두 Maven **3.9.16**입니다. macOS `package`의 `default-jar`와 Linux `jar:jar`의 `default-cli`는 서로 다른 버전을 사용했습니다. [이전 대조](manifest-build.md)에서는 Maven **3.9.12**의 기본 바인딩도 3.4.1이었습니다. 즉 같은 매니페스트를 두 Maven 버전으로 만들 수 있습니다. `Build-Jdk-Spec`만으로 컴파일 대상·공급사·패치 수준을 정할 수도 없습니다.
- **플러그인 설명자:** 로컬 캐시의 `META-INF/maven/plugin.xml`에서 Maven Archiver / Plexus Archiver / Commons Compress 선언은 3.4.1이 **3.6.2 / 4.9.2 / 1.26.1**, 3.5.0이 **3.6.5 / 4.10.4 / 1.28.0**입니다. 캐시의 선언이지 센터나 로컬 JVM이 실제로 읽은 클래스의 출처 증명은 아닙니다.
- **ZIP 필드:** 센터 파일 1,853개와 디렉터리 883개의 [중앙 디렉터리](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)에서 생성 호스트 코드 3(UNIX), 생성 형식 20, 플래그 `0x0800`이었습니다. 추출 형식은 파일 20·디렉터리 10, 중앙·로컬 압축 방식은 각각 파일 8(DEFLATE)·디렉터리 0(무압축), 추가 필드 길이는 모두 0이었습니다. 표는 종류까지 포함한 이 필드만 경로별로 비교합니다. **다른 플러그인에서도 같아** OS·빌드 도구를 특정할 수 없습니다. 생성 형식 20은 ZIP 2.0을 뜻합니다.
- **압축 데이터:** 같은 경로에서 비압축 SHA-256이 같은 파일만 압축 방식과 압축 바이트의 SHA-256을 대조했습니다. 매니페스트 차이처럼 입력부터 다른 파일은 압축기 차이로 세지 않습니다. 압축 수준·구현 버전을 역산할 근거는 없으며, [시각·권한·순서](reproducibility.md)까지 재현한 것도 아닙니다.

센터 확인에는 배포 해시와 연결된 **유효 POM·실행 명령과 로그, Maven·JDK 배포본 해시, 실제 플러그인과 해석된 의존성 해시, 조립 전후 처리 내역**이 필요합니다. 두 계열 및 `egov.3` 모두 **HOLD**입니다.

저장소 루트에서 [판독기](../tools/packager_evidence.py)로 기존 두 벌과 센터 파일을 읽습니다. 빌드나 다운로드는 하지 않습니다.

```sh
mkdir -p build/phase14/45
out=$(mktemp -d build/phase14/45/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.packager_evidence \
  --line43 build/phase14/14/run-aO1KCGvR/original --line51 build/phase9/11/full51 \
  --linux51 build/phase13/34/jar-oxpocctr --repository build/phase7/center \
  --plugins build/phase7/maven51 --linux-plugins build/phase7/cache-jdk17-51 \
  --output "$out/report.json"
```

`reference_plugins`에는 대조용 플러그인의 좌표·SHA-256·선언 버전을, `lines`에는 실험별 `builds`(로그), `modules`(좌표별 입력과 비교), `summary`(쌍별 합계)를 기록합니다. 생성되지 않은 입력과 해당 비교는 `null`입니다. 종료 0은 판독 완료일 뿐 일치나 출처 인증이 아닙니다. 원장·로그 불일치, 기존 출력 경로 등 입력·출력 오류는 종료 2입니다.

## 3. 비교용 도구와 실행 조건

[도구별 URL·공개 체크섬](build-inputs.json)의 `reference_tools`는 **비교 실험용 선택**입니다. Maven은 `bin.tar.gz` SHA-512, Gradle은 `bin.zip`, Eclipse Temurin HotSpot은 Linux x64 JDK `tar.gz`의 SHA-256입니다. `checksum_url`은 각 공급자의 버전별 원문입니다. 체크섬을 조회했으며 이 배포본 전부를 내려받아 시험한 것은 아닙니다. 위 부분 빌드나 센터의 실제 설치본을 가리키지 않습니다.

- **실행환경 기준:** Maven 3.9.16, Temurin `17.0.21.1+2`로 Maven·`javac`·Javadoc·시험 JVM을 통일하고 1절의 `release`를 유지합니다. 4.3의 최소 JDK 비교만 `8u514-b01`로 분리합니다. `JAVA_HOME`과 `PATH`를 같은 배포본으로 고정하고 외부 도구 체인·프로필 없는 전용 설정을 사용합니다. 루트에 직접 선언된 `profiles`는 없지만 하위 POM과 자동 활성화 결과도 대조합니다. 기준은 [공개 안내](reproducibility.md)의 루트 `mvn clean install` 전체이며 별도 `-P`, `-pl`, 테스트·소스·Javadoc 생략은 없습니다. 오프라인 실행은 `mvn -B -o -ntp -s "$SETTINGS" -Dmaven.repo.local="$REPO" clean install`입니다. [호환성 시험](../verification/jdks.md)의 `line43`·`line51`은 실행환경 배포 프로필이 아닙니다.
- **공개 Spring 비교 기준:** 아래 링크는 원본 커밋의 `gradle-wrapper.properties`입니다. `distributionUrl`이 가리키는 버전만 고정하며 센터 포크에 이 래퍼를 임의로 적용하지 않습니다.

| 공개 프로젝트 | 이전 계열 → Gradle | 이후 계열 → Gradle |
|---|---|---|
| [Framework](../upstream/framework.md) | [5.3.39 → 7.5.1](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/gradle/wrapper/gradle-wrapper.properties) | [6.2.19 → 8.14.3](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/gradle/wrapper/gradle-wrapper.properties) |
| [Security](../upstream/security.md) | [5.8.16 → 7.5.1](https://github.com/spring-projects/spring-security/blob/506e5b7f11fe10e6bf6405bfcf3b2a1a447354cc/gradle/wrapper/gradle-wrapper.properties) | [6.5.11 → 8.14.5](https://github.com/spring-projects/spring-security/blob/73b077790fcb04ac3712033d3e939daf42264545/gradle/wrapper/gradle-wrapper.properties) |
| [Integration](../upstream/integration.md) | [5.5.20 → 7.4.2](https://github.com/spring-projects/spring-integration/blob/90f81a979854b07c9fd9535983df20782a3bf236/gradle/wrapper/gradle-wrapper.properties) | [6.5.10 → 8.14.5](https://github.com/spring-projects/spring-integration/blob/5624e08f74a436c5709db81888f552a19ed779d1/gradle/wrapper/gradle-wrapper.properties) |

- **센터 포크:** [Micrometer 1.9.17-egov.2](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.9.17-egov.2/micrometer-core-1.9.17-egov.2.pom)는 Gradle 8.4·Java 20, [1.15.12-egov.2](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2.pom)와 [Tracing 1.5.12-egov.2](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing/1.5.12-egov.2/micrometer-tracing-1.5.12-egov.2.pom)는 8.14.5·21 표기입니다. [소스 JAR](../upstream/sources.csv)의 `Created-By` 순서대로 비교용 JDK는 `20.0.2+9`·`21.0.9+10`·`21.0.8+9`입니다. 세 계열의 `compile_target_jdk=1.8`은 실행 JVM 버전이 아닙니다. [세 리비전 선언](reproducibility.md)만으로 수정 트리나 실행 작업을 결정하지 않습니다.
- **다중 릴리스:** Beta-2 [spring-core](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/6.2.19-egov.2/spring-core-6.2.19-egov.2.jar)는 `META-INF/versions/21/`에 `.class` 1개, [reactor-core](https://maven.egovframe.go.kr/maven/io/projectreactor/reactor-core/3.7.19-egov.2/reactor-core-3.7.19-egov.2.jar)는 11에 1개·21에 9개입니다. [공개 Spring의 17·21 설정과 JavaPoet·Objenesis 재포장](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/spring-core/spring-core.gradle#L13-L72)을 참고하되 포크의 버전별 컴파일러·소스 경로·재포장 입력과 조립 순서는 따로 확인합니다.

### 로컬 6개 조합의 Maven·JDK·컴파일러 고정

[기존 비교표](build-matrix.md)의 macOS arm64 환경을 다시 준비할 때는 아래 명령으로 **설치 파일과 실행별 캐시를 함께** 확인합니다. Maven이나 Java를 실행하거나 내려받지 않습니다. `mise where`는 설치 경로만 찾습니다. Maven 3.9.12는 `build/phase7/apache-maven-3.9.12`에 보관한 설치본입니다.

```sh
mkdir -p build/phase16/05
out=$(mktemp -d build/phase16/05/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.build_matrix --input build/phase7 \
  --toolchains "$(mise where maven@3.9.16)/apache-maven-3.9.16" \
  "$(mise where java@zulu-8.98.0.201)" "$(mise where java@temurin-17.0.21.1+2)" \
  --output "$out/toolchains.json"
```

| JSON | 대조하는 입력 |
|---|---|
| `maven` | 3.9.16(`2bdd9fddda4b`), 3.9.12(`848fbb4bf2d4`)의 `bin`, `boot`, `lib`, `conf`. `maven-core`의 전체 빌드 번호를 기록하고 실행별 JAR 기본 바인딩을 확인 |
| `jdk` | Zulu `8.98.0.201`(8u514), Temurin `17.0.21.1+2`의 `release`, `bin`, `lib`, `jre`, `conf` 중 존재하는 파일. 실행기 외에 8의 `tools.jar`, 17의 `modules`·`ct.sym` 포함 |
| `compilers` | Compiler 3.14.0·3.16.0과 각 루트가 지정한 Lombok, 별도 부모 없는 Validation의 3.15.0(처리기 없음). 각 플러그인 설명자에 있는 `plexus-compiler-javac` 등 의존성까지 JAR·POM 대조 |
| `builds` | 작업 트리별 캐시·Maven·JDK·JAR 플러그인·결과와 모듈별 Compiler, 소스 수, `javac`의 `debug parameters release` 확인. 4.3은 JDK 17에서도 대상 8이며, 원본 MVC는 컴파일 실패, 소스 없는 모듈은 `release: null` |

[판독기](../tools/build_matrix.py)는 상대 경로순으로 `UTF-8 경로 + NUL + 파일 SHA-256 원시 32바이트`를 이어 해시합니다. 같은 버전이라도 다른 빌드나 다른 캐시 내용이면 중단합니다. 파일별 해시와 묶음별 기준 해시를 기록하며, 새 출력만 허용합니다. 종료 0은 기존 비교와 입력 대조 완료, 2는 입력·출력 오류입니다.

이 값은 **로컬 재실행의 기준**입니다. 보관 로그에는 당시 Maven·JDK 바이너리 해시나 실제 클래스 로딩 기록이 없습니다. 현재 대조한 설치본·캐시가 그때 사용됐다는 증명이나 센터의 빌드 환경 확인, 원본 JAR 재현 성공이 아닙니다. 공급자 빌드 기록과 연결된 별도 해시가 필요하며 **HOLD**입니다.

## 4. 재빌드 전에 확정할 입력

작업별로 아래 기록을 고정합니다. 비교용 선택과 배포 당시 값이 다르면 덮어쓰지 말고 별도 실행으로 구분합니다. 계정·호스트·개인 경로가 든 로그와 비밀키·인증 정보는 공유하지 않습니다.

| 구분 | 필요한 기록 |
|---|---|
| 소스 | 원격 주소·커밋·트리, 서브모듈·외부 소스와 미커밋 변경분, 적용 순서와 최종 파일별 경로·권한·SHA-256. 모듈 경로 → GAV·형식·classifier와 비교할 배포본의 URL·크기·해시 |
| 도구 | OS·아키텍처·이미지 digest, 래퍼 스크립트·JAR·설정과 도구 배포본 해시. Maven 실행 JVM 또는 Gradle 데몬, 컴파일러·Javadoc·시험 JVM별 공급사·빌드 번호·해시, `toolchains.xml` 또는 Gradle toolchain 선택 결과 |
| 실행 | 작업 디렉터리·인자·환경 변수, 활성 프로필과 활성화 조건, 모듈·작업 순서, 건너뛴 단계, 모듈별 유효 POM 또는 Gradle 설정·작업 그래프. Maven 전역·사용자 설정, Gradle 초기화 스크립트·속성도 포함 |
| 해석된 입력 | 저장소·미러 순서, 부모·BOM·플러그인과 그 의존성·처리기·전이 의존성·외부 도구의 정확한 버전·형식·classifier·URL·해시. 루트가 지정하지 않은 JAR 플러그인도 포함. 유동 버전은 실제로 선택한 파일과 해석에 쓴 메타데이터까지 고정 |
| 생성 파일 | 입력 경로·해시 → 생성기·버전·옵션·실행 순서 → 출력 경로·해시. Lombok 처리, 파서, 필터링한 리소스, 재배치한 클래스, 라이선스·NOTICE, 소스·Javadoc 포함·제외 규칙을 구분 |
| 배포 메타데이터 | POM·BOM·`pom.properties`·매니페스트·Gradle 모듈 정보의 생성 규칙, Git 리비전·버전·시각의 출처와 삽입 위치. 로캘·시간대·인코딩·줄바꿈·권한, ZIP 정렬·시각·압축·서명 전후 비교 지점. 네 루트 모두 `project.build.outputTimestamp` 직접 선언이 없어 외부 설정도 필요 |

## 5. 단계별 진행 조건

1. **원본 대조.** [루트와 BOM](provenance.md), [배포 파일 캐시](../upstream/cache.md)를 준비하고 저장소 루트에서 아래 두 검사를 순서대로 실행합니다. 누락·불일치가 있으면 원본을 교체하지 말고 중단합니다.

   ```sh
   python3 -m tools.provenance check --inputs build/release-poms
   python3 -m tools.cache --repository build/phase3/maven --all
   ```

2. **입력 확정.** [재현성 CSV](reproducibility.md)의 `tag`와 `runtime_commit`을 먼저 선택하고 `group,artifact,version`으로 포크를 구분합니다. Phase 3의 325행 모두 `rebuild=not-run`, `assessment=insufficient-evidence`입니다. 위 캐시 978개는 배포 근거이지 완전한 빌드 저장소가 아닙니다. 위 두 검사는 추가 JSON을 읽지 않습니다. 별도로 선택한 도구와 비교 파일을 해당 URL의 원래 이름으로 보관하고 크기(기록된 경우)와 지정 해시를 대조합니다. 4절의 필수 입력과 비교 대상이 확보되지 않으면 해당 작업은 보류합니다.
3. **독립 실행.** 준비가 끝난 작업만 새 작업 트리 A·B에서 각각 수행합니다. 고정한 입력만 복제하고 로컬 저장소와 출력 디렉터리를 분리합니다. 빌드 캐시 재사용·외부 통신·배포는 차단합니다. 특히 다시 만들 대상의 기존 결과물을 입력에 섞지 않습니다. 미등록 의존성이 필요하거나 모듈·프로필·도구가 예상과 다르면 중단합니다.
4. **파일별 판정.** `태그 + GAV + 형식 + classifier`별로 원본·A·B의 크기와 SHA-256을 기록합니다. 예정 파일이 모두 있고 **원본 = A = B**일 때만 그 범위에서 바이트 일치로 판정합니다. A와 B만 같으면 반복 결과만 같을 뿐입니다. 서명 제거·ZIP 재포장 후의 비교는 차이 분석에만 사용하며, POM·기본 JAR·소스 JAR의 결과를 서로 대신하지 않습니다.
