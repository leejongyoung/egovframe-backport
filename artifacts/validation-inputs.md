# 실행환경 4.3.2 · validation 0.9의 빌드 입력 대조

2026-12-29 KST · `org.egovframe.rte:spring-modules-validation:0.9`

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

예를 들어 `META-INF/valang.tld`의 `codebase` 태그에서 소스 JAR의 `body-content`는 `None`, [Git](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main/resources/META-INF/valang.tld#L13-L15)과 기본 JAR은 `empty`다. 소스 JAR 전체를 그대로 풀어서 리소스까지 덮어쓰면 배포본과 달라진다. 나머지 바이트 차이 전부를 동작 차이로 보지는 않는다.

센터 소스 JAR의 첫 줄에는 `ValidWhenLexer`, `ValidWhenParser`, `ValidWhenParserTokenTypes` 3개에 `ANTLR 2.7.5 (20050128)` 표시가 있다. `ValangParser`·상수·토큰 관리자 등 8개에는 JavaCC 생성 표시가 있고 보조 파일에 `Version 3.0`과 `Version 4.0`이 섞여 있다. 문법 파일이 Git에 있어도 POM에는 생성 실행이 없다. `FieldChecks.java` 자체도 Commons Logging·Validator, Spring `Errors`, `ValidWhenLexer`·`ValidWhenParser`를 가져온다. `import`만으로 의존성 버전과 실제 클래스패스를 정할 수 없다.

## 오프라인 대조

저장소 루트에서 Python 3.12로 실행한다. `--source`는 위 커밋의 원본 트리, `--repository`는 `org/egovframe/rte/`부터 Maven 경로를 유지한 센터 0.9 POM·기본 JAR·소스 JAR의 상위 폴더다. 로컬 산출물이 없으면 `--built-jar`를 생략한다.

```sh
python3 -m tools.validation_inputs --source build/phase7/source43 \
  --repository build/phase7/center \
  --built-jar build/phase7/source43/Presentation/spring-modules-validation/target/spring-modules-validation-0.9.jar \
  --entries
```

- 표준 출력은 JSON이다. `--entries`는 개별 경로·비압축 크기·원본 SHA-256까지 포함한다. 생략하면 요약, `FieldChecks`의 해시, 생성 표시, 리소스별 비교와 경로 대응만 남는다. 내려받기·압축 해제 파일 작성·빌드·캐시 변경은 하지 않는다.
- 센터 3개와 Git 루트·MVC POM은 [원장](build-inputs.json)의 해당 URL에 고정한 크기·SHA-256과 대조한다. Git 0.9 POM은 센터와 바이트 비교한다. Git 모듈 전체는 최상위 `target/`을 제외하고 상대 경로순으로 `SHA-256 소문자 16진수`, 공백 두 칸, 경로, LF를 이은 UTF-8 목록의 SHA-256이 `17ec730bc686b4d4c9c539270a8dea988d84ea87a5eb19256566fde32edf5015`여야 한다. MVC `RteFieldChecks.java`의 기준은 `2ceddf8b43fa7ecedba5d147bbe8ba5e761b4ef4c85916441cf91100d6f2242f`다. 전체 Git 저장소나 배포자 서명 검증은 아니다.
- 필수 입력 누락·고정 바이트 불일치·중복 JAR 파일 경로는 종료값 1이다. `local_build`는 재빌드 때마다 바뀔 수 있어 고정 대상이 아니다. 종료값 0은 입력 대조에 성공했다는 뜻이며 JAR 동등성이나 MVC 빌드 성공 판정이 아니다.

재빌드를 판정하려면 센터에 ① 사용한 소스 개정판과 변경분, ② 제공된 파서 사용 여부와 재생성 시 도구·옵션, ③ 클래스별 컴파일 대상·의존성 버전, ④ 리소스 선택과 클래스 조립 순서·명령을 확인한다. 그 전에는 센터 기본 JAR을 사용한 **소비 시험**과 Git에서의 **0.9 재빌드**를 분리한다.
