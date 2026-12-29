# 공식 웹 예제 전체 WAR 빌드

[공식 심플 게시판](https://github.com/eGovFramework/egovframe-web-sample)의 전체 프로젝트를 각 커밋의 **원본 `pom.xml`**로 `clean package`한다. [렌더러만 시험하는 프로젝트](../sample/README.md)와 달리 예제가 선택한 실행환경과 Spring 버전을 유지한다. WAR 생성, 원본 시험, 컨테이너에서의 화면 동작은 따로 확인한다.

## 개발본 5.1.0

[웹 예제 원본 `6e2493d4`](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5)는 최신 릴리스 태그 `v5.0.0`과 별개다. [버전 비교](versions.md)에서 부모 POM, 시험 클래스 경로와 WAR에 포함되는 파일의 차이를 확인한다. 이 개발본은 **보조 POM, Servlet 버전 재정의, 시험 JVM 분리 옵션 없이** 빌드한다.

**센터 배포 파일로 검증할 때는 [주간 웹 검증](weekly.md)을 따른다.** 2026-12-29 HTTPS로 조회한 센터의 웹 부모·실행환경 루트·MVC POM 세 개는 [고정 실행환경 원본](../../upstream/runtime.md)의 각 POM과 바이트가 같았다. [센터 파일 관측값](center.csv)의 `path`는 [공식 Maven 저장소](https://maven.egovframe.go.kr/maven/) 아래의 경로다. `tools.web_compatibility --repository`는 별도 캐시의 POM 3개·실행환경 JAR 9개를 대조하고, 이 JAR들이 실제 시험 경로에 있는지와 WAR의 바이트를 확인한다. WAR의 `-egov.N` JAR은 [기존 원장](../../artifacts/checksums.csv)과 비교한다. 파일이 바뀌면 기존 값을 자동 갱신하지 않는다.

### 소스 빌드와 구분하기

앞선 웹 조회에서 부모·MVC POM이 `400 Request Blocked`를 반환했을 때는 실행환경 원본으로 부모와 필요한 모듈을 먼저 만들어 전용 로컬 저장소에만 설치했다. 아래 절차에는 `--repository`를 붙이지 않는다. 두 방법은 **서로 다른 새 캐시**에서 실행해야 하며, POM이 일치해도 로컬 JAR과 센터 JAR이 같은 것은 아니다.

### 실행환경과 예제 빌드

[공식 실행환경 소스 받기](../../upstream/runtime.md#별도-디렉터리에-원문-받기)에서 출력한 디렉터리를 `RUNTIME`으로 지정한다. 저장소 루트, Python 3.12 이상, JDK 17, Maven 3.9.16과 네트워크가 필요하다. ZIP은 크기(1,365,013바이트), SHA-256 `d6cee5ba14e676a7a498c0a9cc3c81faf8ff9d0b8fc37c1f928bea6f414476cf`와 커밋을 대조한다. 이미 받았다면 `--fetch`는 생략한다.

```sh
set -eu
: "${RUNTIME:?실행환경 원본 디렉터리를 지정하세요}"
rev=89b47b26edfc57d2033fe04412ddd9e45960fd31
run=$(python3 -m tools.web_sample --dev --fetch)
app="$run/dev-5.1.0"
printf '작업 경로: %s\n' "$run"
mkdir "$run/runtime"
git -C "$RUNTIME/objects.git" archive -o "$run/runtime.tar" "$rev"
tar -xf "$run/runtime.tar" -C "$run/runtime"
JAVA_HOME=$(python3 -m tools.jdks --home 17)
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
settings="$PWD/verification/web-sample/settings.xml"
build_in() (
  cd "$1"
  shift
  mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$run/maven" "$@"
)
projects=:egovframe-web-config-parent,:egovframe-rte-ptl-mvc,:egovframe-rte-ptl-reactive,:egovframe-rte-psl-dataaccess,:egovframe-rte-fdl-property,:egovframe-rte-fdl-idgnr
build_in "$run/runtime" -pl "$projects" -am -DskipTests -Dmaven.javadoc.skip=true -Dmaven.source.skip=true install
build_in "$app" -DfailIfNoTests=true -f pom.xml clean package
war="$app/target/egovframe-web-sample-5.1.0.war"
unzip -tq "$war"
python3 -m tools.web_compatibility "$app"
```

[저장소 설정](settings.xml)은 Central과 센터 Maven을 지정한다. `-DskipTests` 등 생략 옵션은 실행환경 의존성 준비에만 쓴다. `install`은 로컬 캐시를 채우는 것이며 `deploy`가 아니다. 실행환경 전체 시험은 이 작업의 검증 대상이 아니다.

**관측 결과:** 웹 예제 원본 `pom.xml`은 ZIP 원문과 일치했다. JDK 17에서 기본 Surefire 대상 14개 클래스 39건이 실패·오류·생략 없이 통과했고, WAR 압축 검사도 통과했다. WAR에는 실행환경 모듈 9개와 `spring-webmvc-6.2.19-egov.2.jar`, `hsqldb-2.7.4.jar` 및 HSQL 초기화 SQL 두 개가 들어 있었다. 원본의 `TestEgovSampleControllerTestSelenium.java`는 기본 `*Test.java` 범위 밖이다. 브라우저 시험은 이 수에 포함하지 않는다.

[호환성 검사](../../tools/web_compatibility.py)는 빌드 직후 확장한 소스 전체를 ZIP과 비교하고, 원본 시험 결과와 각 JVM의 클래스 경로를 WAR와 대조한다. XML만 확인하려면 `python3 -m tools.web_sample --dev --check-tests "$run"`을 사용한다. 시험에는 Servlet API 6.0.0과 GlassFish EL 4.0.2가 있었지만, `WEB-INF/lib`의 61개 JAR에는 Servlet API, EL API·구현체, Spring Test가 없었다. 따라서 [5.0.0에서 필요했던 별도 시험 설정](#원본-시험을-실행할-때-필요한-조건)을 이 개발본에 다시 제안하지 않는다.

### Tomcat 기동과 게시판 확인

빌드한 **개발본** WAR만 사용한다. 아래는 JDK 17과 Tomcat 10.1.63(Servlet 6.0)의 별도 호환성 시험이다. 예제의 README가 안내하는 Tomcat 10.0(Servlet 5.0)의 실행 결과로 해석하지 않는다. 위 셸에서 `war`와 `JAVA_HOME`을 유지하고, [Apache 배포판](https://archive.apache.org/dist/tomcat/tomcat-10/v10.1.63/bin/)의 SHA-512를 확인한 뒤 시작한다.

```sh
home="$PWD/build/phase5/tomcat/apache-tomcat-10.1.63"
mkdir -p "$(dirname "$home")"
(
  set -eu
  cd "$(dirname "$home")"
  file=apache-tomcat-10.1.63.tar.gz
  curl -fsSL "https://archive.apache.org/dist/tomcat/tomcat-10/v10.1.63/bin/$file" -o "$file"
  printf '%s  %s\n' 389f995f6b4abd81a5862b11ab3f239dcd22a158cd62ef97020aed6b1d6780a286f451a75db955d75495185217151373234970ddaf0de91ab3ed29cb0ded3ec3 "$file" | shasum -a 512 -c -
  tar -xzf "$file"
)
python3 -m tools.web_container --home "$home" --war "$war"
```

[기동 도구](../../tools/web_container.py)는 임시 `CATALINA_BASE`에 예제만 복사하고 `http://127.0.0.1:18085/sample/`에서 서비스한다. 시작 로그에서 배포 완료를 확인한다. 브라우저 시험은 별도 터미널에서 같은 저장소 루트를 기준으로, 설치된 Google Chrome과 `uv`를 사용한다. Playwright 최초 설치에는 인터넷이 필요하다.

```sh
uv run --no-project --with playwright verification/web-sample/board.py --screenshots build/phase5/screens
```

[화면별 확인 절차](screens/README.md)와 결과를 비교한다. 시험은 임시 HSQLDB에 새 글을 등록하고 ID와 작성자를 확인한 뒤 그 글만 수정·삭제한다. `Ctrl+C`로 종료하면 컨테이너 작업 폴더와 메모리 DB가 사라진다. 실패 후에는 컨테이너를 다시 시작한다. 실행 중인 다른 서비스나 실제 운영 DB를 연결하지 않는다.

[![Tomcat에서 실행한 심플 게시판의 목록](screens/list.png)](screens/README.md)

## 릴리스 태그 4.3.0과 5.0.0

### 고정 입력과 빌드 조건

| 태그 · 원본 POM | JDK 및 컴파일 목표 | 실행환경 · Spring Test · Servlet API | 예상 WAR (`target/`) |
| --- | --- | --- | --- |
| [v4.3.0](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/pom.xml) | 8 · `source/target` 1.8 | 4.3.0 · 5.3.37 · `javax` 4.0.1 (`provided`) | `web-example-1.0.0.war` |
| [v5.0.0](https://github.com/eGovFramework/egovframe-web-sample/blob/158daebd2bfdab951e90ad526c3d2a6b6b42513b/pom.xml) | 17 · `release` 17 | 5.0.0 · 6.2.11 · `jakarta` 5.0.0 | `egovframe-web-5.0.0.war` |

두 예제 모두 MVC·데이터 접근·ID 생성·프로퍼티 모듈을 사용하며 5.0.0은 리액티브 모듈도 선언한다. 5.0.0의 버전은 [Web 설정 부모 POM](https://maven.egovframe.go.kr/maven/org/egovframe/web/egovframe-web-config-parent/5.0.0/egovframe-web-config-parent-5.0.0.pom) 기준이다(조회한 SHA-256 `dfe323dd8e7b857b078ed40d9ac62c907f7cce7184b2b199162ba5a6d1d44938`). 이 부모는 `langchain4j-bom:1.8.0`도 가져온다. 관리 목록이 전부 WAR에 들어간다는 뜻은 아니다.

- 컴파일러 / Surefire / WAR 플러그인은 각각 4.3.0에서 `3.13.0 / 3.3.0 / 3.4.0`, 5.0.0에서 `3.14.0 / 3.5.2 / 3.4.0`이다. 5.0.0은 Javadoc 플러그인 3.11.2의 `jar`도 실행하므로 `javadoc`이 포함된 JDK를 쓴다. 두 POM 모두 기본 목표가 `install`이므로 목표 없는 `mvn`은 실행하지 않는다. PMD·서버 기동·설치·배포 목표를 호출하지 않는다.
- 두 태그의 GitHub Actions는 시험을 생략한다. 여기서는 그 옵션을 쓰지 않는다. **5.0.0은 POM 자체가 `<skipTests>true</skipTests>`로 고정**되어 원본 WAR만으로 시험 통과를 주장할 수 없다. 4.3.0은 원본 `clean package`에 시험이 포함된다.

### 원본 시험을 실행할 때 필요한 조건

- 4.3.0을 기본 설정으로 실행했을 때 매퍼의 Spring 컨텍스트가 HSQLDB의 `SAMPLE` 테이블을 다시 생성하면서 `object name already exists: SAMPLE`이 발생했다. 두 태그 모두 [같은 이름의 메모리 DB](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/spring/context-datasource.xml#L8-L10)를 사용한다. `-DreuseForks=false`로 클래스마다 JVM을 분리한다. SQL·애플리케이션 코드·시험 선택은 바꾸지 않는다.
- 5.0.0은 시험 생략만 해제하면 MockMvc 컨텍스트의 Validator 초기화에서 `HV000183`이 발생했다. `jakarta.el-api:5.0.0`은 있지만 독립 시험 JVM에는 EL 구현체가 없었다. 별도 `pom-tests.xml`에서만 `skipTests`를 `false`로 바꾸고 [Eclipse Expressly 5.0.0](https://repo.maven.apache.org/maven2/org/glassfish/expressly/expressly/5.0.0/expressly-5.0.0.pom)을 `test` 범위로 추가한다. 이 POM으로는 `test`까지만 실행한다. 기본 설정으로 시험이 통과했다는 의미가 아니다.
- EL을 추가한 뒤에도 5.0.0의 `ServletTestExecutionListener`가 `jakarta.servlet.ServletConnection`을 찾지 못했다. 원본 부모가 지정한 API는 5.0.0이다. **보조 시험 명령에만** `-Djakarta.servlet-api.version=6.0.0`을 지정한다. 해당 조합을 원본 WAR의 의존성이나 Servlet 5에서의 성공으로 기록하지 않는다.
- 직접 선언과 실제 WAR의 차이도 확인한다. 4.3.0은 Servlet 4.0.1을 `provided`로 선언했지만 로컬에서 생성한 WAR에는 별도 `WEB-INF/lib/servlet-api-2.5.jar`가 있었다. 5.0.0 WAR에는 `jakarta.servlet-api-5.0.0.jar`가 있었다. 이 결과만으로 컨테이너에서 어떤 클래스가 먼저 로드될지 판단하지 않는다.

| 태그 객체 → 커밋별 ZIP | 바이트 | ZIP SHA-256 |
| --- | ---: | --- |
| [v4.3.0](https://api.github.com/repos/eGovFramework/egovframe-web-sample/git/tags/42275afd8adda5ca53a24b2b9563177eeb28bbe2) → [d5ec49f](https://codeload.github.com/eGovFramework/egovframe-web-sample/zip/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9) | 132922 | `08dfe76446b0b9455eeb583e67c5434b2a5bdd442dec7fedc4a405a3237df1bf` |
| [v5.0.0](https://api.github.com/repos/eGovFramework/egovframe-web-sample/git/tags/f9786ee709d904bfea444419f0b128cc0e64d845) → [158daeb](https://codeload.github.com/eGovFramework/egovframe-web-sample/zip/158daebd2bfdab951e90ad526c3d2a6b6b42513b) | 1317941 | `7a5072339d2d20ab1df9d0dadd9a0d37176a64c8a203031a44618e5d7a87fefc` |

### 두 태그 빌드

저장소 루트에서 Python 3.12 이상과 Maven 3.9.16을 사용한다. 인증 정보나 개인 Maven 옵션이 없는 독립 환경에서 실행한다. [수집 도구](../../tools/web_sample.py)는 Maven을 실행하지 않는다. `--fetch`를 명시할 때만 GitHub에서 누락된 ZIP을 받는다. `build/phase4/web-sample/`의 `<커밋>.zip`을 매번 크기·SHA-256·커밋과 대조하고 새 `run-…/`에 풀어 절대 경로를 출력한다. GitHub가 압축 방식을 바꾸더라도 불일치 시 중단한다. 원본을 다시 검토하기 전에는 해시를 바꾸지 않는다.

```sh
set -eu
run=$(python3 -m tools.web_sample --fetch)
printf '%s\n' "$run"
jdk8=$(python3 -m tools.jdks --home 8)
jdk17=$(python3 -m tools.jdks --home 17)
web_mvn() (
  export JAVA_HOME="$1" PATH="$1/bin:$PATH"
  cd "$run/$2"
  shift 2
  mvn -B -ntp -s "$run/settings.xml" -gs "$run/settings.xml" \
    -Dmaven.repo.local="$run/maven" -DfailIfNoTests=true -DreuseForks=false "$@"
)
web_mvn "$jdk8" v4.3.0 -f pom.xml clean package
test -s "$run/v4.3.0/target/web-example-1.0.0.war"
web_mvn "$jdk17" v5.0.0 -f pom.xml clean package
test -s "$run/v5.0.0/target/egovframe-web-5.0.0.war"
web_mvn "$jdk17" v5.0.0 -f pom-tests.xml -Djakarta.servlet-api.version=6.0.0 test
python3 -m tools.web_sample --check-tests "$run"
```

각 실행에는 빈 전역·사용자 설정과 전용 로컬 저장소를 쓴다. Maven은 [Central](https://repo.maven.apache.org/maven2/)·[repo1](https://repo1.maven.org/maven2/)·[표준프레임워크 저장소](https://maven.egovframe.go.kr/maven/)를 조회한다. POM의 추가 `file:` 저장소는 예제 내부의 `src/main/webapp/WEB-INF/lib`다. ZIP이 있으면 `--fetch` 없이 새로 풀 수 있다. 같은 실행에서 필요한 의존성과 플러그인까지 캐시했을 때만 `web_mvn`의 목표 앞에 `-o`를 붙여 재실행한다. 다운로드 오류, 컴파일 오류, 시험 실패, WAR·Javadoc 생성 오류를 구분한다. 소스 고정은 Maven 의존성 전체의 바이트 재현을 보장하지 않는다.

### 두 태그의 시험 결과 읽기

| 검증한 조합 | 원본 POM의 `clean package` | 시험 XML 대조 |
| --- | --- | --- |
| v4.3.0 · JDK 8 · Maven 3.9.16 | WAR 생성, 클래스별 JVM 분리 | 원본 POM 3건 통과 |
| v5.0.0 · JDK 17 · Maven 3.9.16 | WAR 생성, 원본 설정으로 시험 생략 | 보조 POM의 EL 구현체와 Servlet API 6.0.0으로 3건 통과 |

두 WAR 모두 압축 무결성을 확인했다. 보조 시험에서만 사용한 Expressly와 Servlet API 6.0.0은 어느 WAR에도 포함되지 않았다. 이 결과는 위의 고정한 예제와 실행 조건에만 해당한다.

각 태그에 주 소스 10개와 시험 소스 6개가 있다. Surefire의 `**/*Test.java`에 해당하는 시험은 매퍼·서비스의 글 등록과 MockMvc 컨트롤러의 등록 요청(302) 각 1건이다. `mysql` 프로필 이름과 달리 원본 데이터 소스는 내장 HSQLDB(4.3.0은 `2.7.3:jdk8`, 5.0.0은 `2.7.4`)와 `db/sampledb.sql`을 쓴다. `TestEgovSampleControllerTestSelenium.java`는 이름이 `Test.java`로 끝나지 않아 원래 선택 범위 밖이다. 브라우저·외부 DB·서버는 실행하지 않는다.

`--check-tests`는 두 `target/surefire-reports/`의 클래스별 `TEST-*.xml`과 실제 시험 JVM을 확인한다. XML 누락, 실패·오류·건너뜀 또는 다른 JDK는 통과가 아니다. 5.0.0 결과는 **보조 POM 시험**으로 기록한다. WAR 생성은 컨테이너 배포, JSP 화면 동작, 운영 호환성 또는 보안 조치의 효과를 증명하지 않는다. 원본의 Apache License 2.0과 고지를 유지하며 ZIP·소스·캐시·WAR·로그·시험 XML은 커밋하거나 게시하지 않는다.
