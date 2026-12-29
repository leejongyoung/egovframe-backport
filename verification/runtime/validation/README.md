# Validation 0.9 · 어떤 빌드 환경까지 복원했나

**2026-12-29 KST 대조 · 센터 원본 빌드 판정은 보류(HOLD).** 센터 기본 JAR은 보관본과 클래스 418개가 같고 4.3.2 Git과 리소스 10개가 같다. 공개 릴리스의 빌드 선언과 센터 소스의 대응은 확인했다. 그러나 센터가 기존 클래스를 가져왔는지, 같은 결과를 직접 컴파일했는지, 어느 명령으로 조립했는지는 이 자료만으로 가릴 수 없다.

## 읽기 전용으로 대조하기

저장소 루트에서 Python 3.12를 쓴다. [센터 3개 파일과 Git 모듈](../../../artifacts/validation-inputs.md), [릴리스 ZIP·PavLab JAR](../../../artifacts/validation-sources.md), [재컴파일 의존성 캐시](../recovery/README.md)가 필요하다. `--source`는 `v4.3.2-Final`을 푼 원본 루트다. `--deps`에는 `build.py`가 준비한 `deps`를 지정한다.

```sh
python3 -m verification.runtime.validation.recipe \
  --source build/phase9/12/pristine43 --repository build/phase7/center \
  --historical build/phase9/01 --deps build/phase9/03/deps
python3 -m unittest verification.runtime.validation.test_recipe
```

[검사기](recipe.py)는 고정 크기·SHA-256과 Git 모듈 목록 해시부터 확인한다. 파일 누락, 내장 좌표·POM 불일치, 소스 대응·클래스 경로·버전·바이트 불일치, Git 리소스 불일치, 재컴파일 의존성 버전·명시적 외부 import 누락은 종료값 1이다. 네트워크, Ant·Ivy 실행, JAR 작성은 없다. 성공 시 표준 출력 JSON에서 `center`는 배포 증거, `release`는 공개 트리·보관본, `reconstruction`은 별도 실험용 Maven 좌표·해시·import 수다. **성공해도 `original_center_command_verified`는 `false`다.**

## 원본에서 빠진 418개 클래스의 조립 경로 확인하기

[조립 경로 검사기](assembly.py)는 이미 빌드한 두 트리를 읽는다. `--original`은 [Git 원본](../line43.md), `--reconstructed`는 [재컴파일 클래스를 보충한 파생본](../recovery/README.md)의 소스 루트다. 둘 다 `target/classes`와 기본 JAR이 남아 있어야 한다. `--assembly`는 `build.py`의 조립 JAR·`receipt.json`이 있는 폴더다. Maven·JDK·네트워크 없이 저장소 루트에서 실행한다.

```sh
mise exec python@3.12.16 -- python -B -m verification.runtime.validation.assembly \
  --original build/phase13/10/run-j3a_jdve/original/source43 \
  --reconstructed build/phase9/04/rebuilt/source43 \
  --repository build/phase7/center --assembly build/phase9/03
```

센터 기본 JAR은 고정 SHA-256으로 확인한 **비교 기준**이다. 원본의 `src/main/resources` → `target/classes` → 기본 JAR에는 Git 리소스 10개만 있고 클래스는 없다. JSON의 `original.missing`은 `FieldChecks.class`를 포함한 센터 클래스 경로 418개다. 파생본은 조립 JAR·영수증을 대조한 뒤 같은 세 지점에서 418개 경로와 **조립본 바이트**가 그대로 유지되는지 확인한다. `reconstructed.missing`과 `extra`가 모두 비어도 센터와의 바이트 일치는 별개다. 위 보관본에서 센터와 경로·major는 418개, 바이트는 209개만 같다. `FieldChecks`도 다르다.

종료 0은 이 차이를 확인했다는 뜻이지 원본 빌드 성공이나 센터의 조립 명령 입증이 아니다. 원본에 클래스가 섞이거나, 파생본에서 내부 클래스 하나라도 빠지거나 바뀌면 종료 1이다. 경로 오류는 단계별로 누락·추가 경로를 함께 표시한다. POM·리소스·영수증 불일치도 실패한다. **원본 판정은 HOLD다.**

## Ant 1.7.0으로 주 클래스 재구성하기

위 읽기 전용 대조와 같은 입력에 [고정 Docker 이미지](ant/__main__.py)가 로컬에 있어야 한다. 저장소 루트에서 실행한다. 경로 기본값은 위 명령과 같다. 최초 `--fetch-tools`는 Maven Central에서 빠진 도구만 `build/phase11/01/tools`에 받는다. 이미 있으면 해시가 달라도 교체하지 않고 실패한다. 이후 이 옵션을 빼면 오프라인이다.

```sh
mkdir -p build/phase11/01
mise exec python@3.12.16 -- python -m verification.runtime.validation.ant --fetch-tools \
  >build/phase11/01/report.json
jq '.source_counts, .comparison, (.different_classes | length)' build/phase11/01/report.json
```

| 입력 | 바이트 | SHA-256 |
| --- | ---: | --- |
| [release-0_9 커밋 ZIP](https://codeload.github.com/astubbs/spring-modules/zip/035f50e8dc4b817c1305953032858caa4a43d0cc) | 5501024 | `259975de2856240a6dd76016811b46c21e05c382f600922a4f60d8814d9a1ee8` |
| [PavLab 대조 JAR](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | 475758 | `511e5ec7e05eb615592bbc9fb6ef64167c50b6e790fa8fd82de9fa40d0db4040` |
| [org.apache.ant:ant:1.7.0](https://repo.maven.apache.org/maven2/org/apache/ant/ant/1.7.0/ant-1.7.0.jar) | 1289806 | `92f72307e7440f1e352c916f2438d2bbab3ffd2cf730c71316117ad04abadea8` |
| [org.apache.ant:ant-launcher:1.7.0](https://repo.maven.apache.org/maven2/org/apache/ant/ant-launcher/1.7.0/ant-launcher-1.7.0.jar) | 11734 | `72b3d03e0d7d86a56513ec38dd4cd6abe3da6620189be222ab255352cb6eba4a` |

[재구성용 Ant 파일](ant/build.xml)은 ZIP의 두 주 소스 루트에서 Java만 사용한다. 생성된 파서도 그대로 쓴다. 공통 Ant의 추가 생성 소스 경로는 비워 두고, `recipe`가 읽은 단계별 버전·컴파일 기본값과 아래 12개 JAR만 적용한다. 인코딩은 UTF-8로 고정하고 주석 처리기와 암묵적 소스 검색을 끈다. 옛 빌드 스크립트·Ivy·시험·배포 작업은 실행하지 않는다. 네트워크가 없는 읽기 전용 컨테이너에 선별 입력만 읽기 전용으로 연결한다. 참조 JAR은 연결하지 않는다. 클래스는 임시 공간에서 회수해 대조하고 저장·재배포하지 않는다.

**관측 결과:** Linux aarch64, Temurin `1.8.0_504-b01`, Apache Ant 1.7.0에서 246 → 67 → 1개를 컴파일했다. 센터와 PavLab 기준 클래스 경로·major **418/418**(47: 350개, 49: 68개), 바이트 **209/418** 일치. `FieldChecks`는 다르다. 클래스 트리 SHA-256은 `d599968c103153f3604cdfa17295cd8a06a7315c2a8f40b180a64b43a5506a63`이다. 입력·컴파일·경로·major 불일치는 실패로, 바이트 차이는 `different_classes`에 기록한다. 도구·JDK 표기와 컴파일 경고는 표준 오류에 나온다. 옛 부트 클래스 경로가 아닌 JDK 8을 사용했다. Ant 버전이 보관본 표기와 같아도 당시 도구 파일·Apple JDK 5·센터 명령을 복원한 것은 아니다. **원본 판정은 HOLD다.**

## 배포물과 기록을 구분하기

| 관측 대상 | 확인된 내용 | 해석의 한계 |
| --- | --- | --- |
| 센터 [POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)·[기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | [Git 모듈](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation)·센터·내장 POM 바이트 일치. `pom.properties`도 `org.egovframe.rte:spring-modules-validation:0.9`. 매니페스트는 Maven JAR Plugin 3.4.1, JDK 사양 17 | `UTF-8` 외에 부모·의존성·빌드·프로필 선언이 없고 Git에는 Java가 없다. 포장 도구 표기로 클래스의 컴파일 JDK나 Maven 버전을 정할 수 없다. |
| 센터 [소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) | Plexus Archiver, `1.6.0_02-b06` (Sun). [공개 포크의 release-0_9](https://github.com/astubbs/spring-modules/tree/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation)와 Java 314개가 줄바꿈만 다르다. | 생성 Java에 ANTLR 2.7.5 표시 3개, JavaCC 표시 8개(보조 파일 3.0·4.0 혼재). Ivy의 ANTLR 2.7.6은 의존성이지 생성기 실행 기록이 아니다. |
| [PavLab 보관 JAR](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | Apache Ant 1.7.0, `1.5.0_13-119` (Apple), `SpringModules-Validation`, `0.9-20080306135050`. 센터 클래스와 경로·바이트 동일 | 보관본과 Git의 리소스 6개가 다르다. `valang.tld`의 `codebase`는 `None` → `empty`. JAR 전체 일치나 센터 입력 파일의 증명이 아니다. |

## 릴리스 선언에서 복원한 순서

1. [안내서](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/build/readme.txt)의 `build/` 기준 명령은 `ant clean-all release`다. [상위 Ant](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/build/build.xml)는 `dist, javadoc, doc, gen.release.zip`을 지정한다. [모듈 POM](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/pom.xml)은 여전히 **0.8**이다. 옛 배포 작업을 실행하지 않는다.
2. [공통 Ant](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/common-build/common-targets.xml)는 Ivy로 `global,buildtime,test`를 요청한다. 주 컴파일 경로는 `lib/global`, `lib/buildtime`의 JAR이다. 기본 `build.compiler=modern`, `debug=true`, `optimize=false`, `deprecation=false`이며 재정의가 가능하다. [공통 속성](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/common-build/project.properties)의 기본 버전과 공급자, 모듈 제목, 14자리 시각 형식은 보관본 매니페스트와 맞는다.
3. 주 코드만 보면 [컴파일 속성](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/project.properties)과 [추가 단계](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/build.xml#L84-L104)는 `src/java` 246개를 1.3 → `tiger/src/java` 중 67개를 1.5 → `ValidatorNamespaceHandler`만 1.3으로 컴파일한다. 내부 클래스까지 대조하면 각각 major 47 349개, 49 68개, 47 1개다. 실제 Ant에는 시험 소스 컴파일도 있다.

## 선언된 의존성과 재컴파일에 쓴 의존성

[모듈 Ivy](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/ivy.xml)의 직접 선언 21개를 [Eclipse 경로](https://github.com/astubbs/spring-modules/blob/035f50e8dc4b817c1305953032858caa4a43d0cc/projects/validation/.classpath)와 대조했다. 아래 분류는 Ivy 주석상의 용도다. JSON은 `dependency_conf`, `artifact_conf`, `eclipse_path`를 분리한다.

| 용도 | [별도 javac 실험](build.py)에 사용 | 선언되었으나 별도 실험에서 제외 |
| --- | --- | --- |
| 공통 | commons-logging 1.1, commons-lang 2.2, commons-collections 3.1, commons-validator 1.3.0, antlr 2.7.6, spring 2.0.3 | commons-beanutils 1.7.0, commons-digester 1.7, rhino(js) 1.6R2 |
| 빌드 | acegi-security 1.0.1, ognl 2.6.7, joda-time 1.2.1, persistence-api 1.0, hibernate-annotations 3.2.0.ga | 없음 |
| 시험 | servlet-api 2.3 | spring-mock 2.0.1, clover 1.3.9, easymock 1.1, junit 3.8.1, cglib 2.1, cglib-asm 1.0 |

- `servlet-api`와 `spring-mock`의 의존성 기본값은 `global->default`이지만 산출물에는 각각 `test`, `test->default`가 있고 Eclipse에는 둘 다 `lib/global`로 적혔다. 주 코드의 Servlet·JSP 참조 때문에 전자만 넣었다. `springframework:springframework`의 산출물 `spring`은 AOP Alliance 클래스도 제공한다. Ivy 조직명과 Maven groupId를 동일시하지 않는다.
- 고정한 [Maven Central](https://repo.maven.apache.org/maven2/) JAR 12개 안에 중복 제거한 명시적 외부 import 110개의 클래스 경로가 모두 있었다. `antlr.*`, `org.apache.commons.validator.*`, `org.springframework.context.*`는 이 개수에서 제외했다. 이는 직접 참조 확인이지 최소 의존성 증명이나 전이·실행 의존성 목록이 아니다. 당시 Ivy 도구 버전·해석 결과와 JAR 해시, 컴파일러·부트 클래스 경로, 지역 속성 덮어쓰기, 생성·조립 명령은 미확인이다.

별도 재컴파일은 새 출력 폴더에서만 수행한다. 최초 수집 후 `--fetch`를 빼면 오프라인이다. 제공된 파서 Java를 그대로 쓰고 Git 리소스를 조합한다. 센터 기본 JAR은 컴파일 입력이 아니라 대조 대상이다.

```sh
JAVA_HOME="$(python3 -m tools.jdks --home 8)" python3 -m verification.runtime.validation.build \
  --source build/phase9/12/pristine43 --repository build/phase7/center \
  --work build/phase10/01/rebuilt --fetch
```

[기존 JDK 8 실험](../recovery/README.md)은 클래스 경로·major 418개 일치, 바이트 209개 일치였다. 이 결과를 Git 원본 빌드 성공이나 센터 배포 승인으로 계산하지 않는다.
