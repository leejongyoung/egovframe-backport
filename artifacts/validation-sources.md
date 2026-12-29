# Spring Modules Validation 0.9 · 공개 소스와 릴리스 기록

**2026-12-29 KST 대조 결과:** 센터가 배포한 소스 JAR의 Java 314개는 [공개 포크에 남은 `release-0_9` 트리](https://github.com/astubbs/spring-modules/tree/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation)와 경로가 같고 **줄바꿈만 다르다**. `FieldChecks.java`도 그중 하나다. 한편 [4.3.2 Git 모듈](validation-inputs.md)에는 Java가 없다. 소스를 찾은 것과 그 모듈을 그대로 빌드해 클래스를 얻는 것은 별개다.

## 어느 시점의 자료인가

- [astubbs/spring-modules](https://github.com/astubbs/spring-modules)는 옛 `springmodules.dev.java.net` 프로젝트의 포크다. [태그가 가리킨 커밋](https://api.github.com/repos/astubbs/spring-modules/commits/release-0_9)은 `035f50e8dc4b817c1305953032858caa4a43d0cc`(2008-03-06 16:16:30 UTC, 서명 없음)이다. [변경 내역](https://github.com/astubbs/spring-modules/commit/035f50e8dc4b817c1305953032858caa4a43d0cc)에는 `release.version`의 `0.9-dev` → `0.9` 전환이 있다. 이어 [당시 홈페이지의 공지](https://github.com/astubbs/spring-modules/blob/4b271f29e790a260b7d1f05d8c0abfec7ec34980/www/index.html#L60-L63)가 2008-03-06 릴리스와 java.net 다운로드 위치를 알렸다. 공지는 태그 **뒤의** 기록이다. 당시 다운로드 원본이나 CVS 태그 자체를 인증한 것은 아니다.
- [PavLab의 디렉터리](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/)에는 기본 JAR과 POM, 각각의 MD5·SHA-1만 보인다. 소스 JAR은 이곳이 아니라 **센터**에서 받았다. 목록의 2008-04-04는 파일 수정일이다. [PavLab POM](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)은 `org.springmodules:spring-modules-validation:0.9`와 `deployed`를 표시하지만 빌드 절차나 의존성을 제공하지 않는다.

## 세 파일 다시 대조하기

저장소 루트에서 Python 3.12로 실행한다. [대조 도구](../tools/validation_sources.py)는 `build/phase9/01/` 아래 누락된 세 파일만 HTTPS GET으로 받고, 크기와 SHA-256을 대조한 뒤 저장한다. 기존 파일도 그대로 검사하며 불일치하면 덮어쓰지 않는다. 태그 이름 대신 위 커밋으로 ZIP을 요청한다. GitHub가 같은 트리의 ZIP을 다시 압축해도 전체 해시가 달라질 수 있으므로 이때는 자동으로 기준을 바꾸지 않는다.

```sh
python3 -m tools.validation_sources --fetch
python3 -m tools.validation_sources  # 보관본만 대조
```

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| [센터 `spring-modules-validation-0.9-sources.jar`](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) · [기준값](build-inputs.json) | 442,632 | `8d7be5db6905c216bccaf24043fcd8124e4652d8c9c548a5cc57d336c16b5c33` |
| [포크의 커밋 ZIP](https://codeload.github.com/astubbs/spring-modules/zip/035f50e8dc4b817c1305953032858caa4a43d0cc) · `tag.zip` | 5,501,024 | `259975de2856240a6dd76016811b46c21e05c382f600922a4f60d8814d9a1ee8` |
| [PavLab `spring-modules-validation-0.9.jar`](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | 475,758 | `511e5ec7e05eb615592bbc9fb6ef64167c50b6e790fa8fd82de9fa40d0db4040` |

### 경로와 바이트

태그의 `projects/validation/` 아래에서 다음 네 루트를 제거해 JAR 상대 경로로 맞췄다. 테스트와 샘플은 포함하지 않았다. 센터 소스에서는 디렉터리와 `META-INF/MANIFEST.MF`만 뺐다. 경로 중복·추가·누락은 없었다.

| 태그의 루트 | Java | 그 외 파일 | 같은 이름의 Java에 대응하는 PavLab 클래스(내부 클래스 포함) |
|---|---:|---:|---|
| `src/java/` | 246 | 5 | 349개 모두 major 47 |
| `tiger/src/java/` | 68 | 0 | major 49가 68개, major 47이 1개 |
| `src/etc/resources/` | 0 | 4 | — |
| `tiger/src/etc/resources/` | 0 | 1 | — |

- Java 314개 중 원시 바이트 일치는 0개, CRLF만 LF로 바꾸면 314개다. 공백이나 주석은 지우지 않았다. [두 문법과 생성된 파서 Java](validation-inputs.md)도 이미 트리에 있다.
- 나머지 10개 중 `META-INF/spring.handlers`와 `placeholder.txt`는 그대로 같고 8개는 줄바꿈만 다르다. **태그와 PavLab**은 리소스 10개 모두 원시 바이트까지 같다. 반면 [센터 기본 JAR](fieldchecks.md#jboss-설명과-실제-리소스-변경)의 `valang.tld`에는 `None` 대신 `empty`가 들어간다. 센터 소스만 그대로 복사하면 이 변경을 얻지 못한다.

| 원시 바이트 기준 | Java 목록 SHA-256 | `commons/FieldChecks.java` SHA-256 |
|---|---|---|
| 태그 | `80cd160393a3c6fbd3582ef820779ff989c244e86bf9ee2cdd378a0758e55da0` | `772ccdca08ff38229ea44bcd6359c31a7da416f8c72a31c653aa6a26edd21021` |
| 센터 소스 | `f295b07eafeb34513998525aac5554108e55a90d1008482a74e85815b49c332c` | `c1c3c07ab3d8e6fa35179c695485f10c31a9ecbb5769136092b582434511fbdd` |

Java 목록은 상대 경로순으로 파일 SHA-256 소문자 16진수, 공백 두 칸, 경로, LF를 이은 UTF-8 바이트다. CRLF를 LF로 맞춘 양쪽 Java 목록의 해시는 위 태그 값과 같다.

## 태그가 설명하는 빌드와 설명하지 못하는 부분

1. [릴리스 안내](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/build/readme.txt)는 `ant clean-all release`와 배포물 확인, CVS 태그 절차를 적었다. [릴리스 대상](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/build/build.xml#L315-L318)은 `dist, javadoc, doc, gen.release.zip`에 의존한다. 모듈의 [Ivy 선언](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/ivy.xml)은 Spring 2.0.3, Commons Validator 1.3.0, ANTLR 2.7.6 등을 지정한다. 같은 태그의 [모듈 POM](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/pom.xml#L5-L27)은 여전히 **0.8**이다. 이 POM을 0.9의 실제 해석된 의존성 목록으로 쓰지 않는다.
2. [컴파일 속성](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/project.properties)과 [Ant 추가 컴파일 단계](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/build.xml#L84-L104)는 일반 트리에 `1.3`, `tiger`에 `1.5`를 쓰되 `ValidatorNamespaceHandler`만 일반 설정으로 따로 컴파일한다. 위 표에서 유일한 `tiger` major 47이 바로 이 클래스다. 클래스 경로에서 첫 `$` 이후를 떼고 대응시킨 결과로, [센터와 바이트가 같은 418개](fieldchecks.md#센터-밖의-09와-대조)가 이 구분과 모두 맞는다. 이는 컴파일 대상 버전의 근거이지 특정 컴파일러를 식별한 결과가 아니다.
3. [공통 Ant 설정](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/common-build/common-targets.xml#L63-L92)은 기본 버전에 `yyyyMMddHHmmss`를 붙이고 [JAR 생성 시](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/common-build/common-targets.xml#L544-L555) 공급자·제목·버전을 기록한다. PavLab의 Ant 1.7.0 매니페스트 `SpringModules-Validation`, `0.9-20080306135050`과 형식이 맞는다. 시간대나 배포 시각까지 알 수는 없다.
4. 반면 [Ant의 `m2.sources-jar`](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/common-build/m2-targets.xml#L38-L43)는 기본 Java와 생성 디렉터리만 나열한다. `tiger`와 별도 리소스 루트를 직접 포함하지 않는다. 센터 소스 매니페스트에는 `Plexus Archiver`, `1.6.0_02-b06`이 기록돼 있다. 태그의 이 작업 하나가 센터 소스 JAR을 만들었다고 단정할 수 없다.

결국 공개 트리로 **소스 내용과 두 종류의 클래스 버전**은 설명할 수 있다. 센터가 어떤 다운로드 파일이나 개정판을 썼는지, 기존 클래스를 복사했는지 직접 컴파일했는지, 어떤 명령으로 리소스를 결합했는지는 빌드 기록 없이는 구분할 수 없다. 위 대조는 옛 Ant 빌드를 실행한 결과가 아니다.
