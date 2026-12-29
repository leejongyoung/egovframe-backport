# 실행환경 4.3.2를 JDK 8에서 소스로 빌드하기

**공식 태그 그대로는 MVC 컴파일에 실패했다.** 같은 커밋을 새로 풀고 `spring-modules-validation` 한 모듈만 빌드 대상에서 빼자, MVC가 같은 좌표의 센터 배포본을 사용해 패키징에 성공했다. 두 번째 결과는 전체 소스 빌드의 성공이 아니다.

2026-12-29 macOS arm64, Zulu JDK `1.8.0_514`, Maven `3.9.16`에서 [v4.3.2-Final 커밋](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)을 비교했다. [이전 부분 빌드](../../artifacts/build-environment.md)와 달리 두 번 모두 실행환경 **루트**에서 시작했다.

| 조건 | Maven 결과 | 확인한 내용 |
| --- | --- | --- |
| A. 원본 `clean package` | 31개 중 30개 성공, 1개 실패 | validation 0.9는 성공했지만 `org.egovframe.rte.ptl.mvc`의 `RteFieldChecks.java`에서 `FieldChecks`를 찾지 못했다. |
| B. validation만 제외하고 `clean package` | 30개 모두 성공 | MVC 포함. 센터에서 validation 0.9 POM과 JAR을 받았다. |
| B에서 별도로 MVC 선택 시험 | 4개 프로젝트 성공, 시험 4건 통과 | 실패·오류·건너뜀 모두 0건. 앞의 두 패키징에서는 시험 컴파일과 실행을 생략했다. |

2026-12-29 12:58 KST에 A만 다시 실행했다. 같은 커밋을 수정 없이 새로 풀고 기존 A의 Maven 캐시를 복사해 `-o -fae -Dmaven.test.skip=true clean package`로 빌드했다. [로그 대조](#두-로그의-기계-판정) 결과 루트와 validation은 성공했고 MVC만 같은 `FieldChecks` 오류로 실패했다(30/31). B는 앞선 대조군 기록이며 이번에 다시 빌드하지 않았다.

## 두 빌드의 입력 분리

이 저장소 루트에서 Bash, Git, Python 3.12, JDK 8, Maven 3.9.16을 사용한다. [저장소 설정](../web-sample/settings.xml)을 사용자·전역 설정 양쪽에 절대 경로로 지정한다. 처음에는 GitHub, [Maven Central](https://repo.maven.apache.org/maven2/), [센터 저장소](https://maven.egovframe.go.kr/maven/)에 HTTPS 접속이 필요하다.

```bash
set -euo pipefail
jdk8=$(python3 -m tools.jdks --home 8)
export JAVA_HOME="$jdk8" PATH="$jdk8/bin:$PATH"
mvn -v
settings="$PWD/verification/web-sample/settings.xml"
mkdir -p build/phase7/11
run=$(mktemp -d "$PWD/build/phase7/11/run-XXXXXXXX")
printf '작업 경로: %s\n' "$run"
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
git init --bare -q "$run/objects.git"
git -C "$run/objects.git" fetch --depth=1 \
  https://github.com/eGovFramework/egovframe-runtime.git refs/tags/v4.3.2-Final
test "$(git -C "$run/objects.git" rev-parse 'FETCH_HEAD^{commit}')" = "$rev"
for tree in source43 control43; do
  mkdir "$run/$tree"
  git -C "$run/objects.git" archive "$rev" | tar -xf - -C "$run/$tree"
done
mkdir "$run/maven43" "$run/maven-control43"
build43() (
  cd "$run/$1" || exit 1
  repo="$run/$2"
  shift 2
  mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$repo" "$@"
)
```

`mvn -v`에서 실제 JVM이 8인지 확인한다. 두 트리 사이에 `target/`이나 캐시를 복사하지 않는다. 원본 POM을 바꾸거나 외부 소스·클래스를 넣지 않으며 `install`과 `deploy`는 실행하지 않는다. 경로·로그·캐시·생성물은 로컬에만 둔다.

## A. 루트 전체와 실패 지점

같은 셸에서 이어서 실행한다. `-fae`는 실패한 모듈과 무관한 나머지 프로젝트까지 진행하되 전체 실패를 반환한다. 종료 코드를 따로 기록해 B도 독립적으로 실행할 수 있게 한다.

```bash
status=0
build43 source43 maven43 -fae -Dmaven.test.skip=true clean package \
  >"$run/source43.log" 2>&1 || status=$?
printf '원본 종료 코드: %s\n' "$status"
sed -n '/Reactor Summary/,$p' "$run/source43.log"
localjar="$run/source43/Presentation/spring-modules-validation/target/spring-modules-validation-0.9.jar"
jar tf "$localjar" | awk '/\.class$/ {n++} END {print "클래스 수:", n+0}'
```

- [루트](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L11-L56) 1개와 직속 모듈 30개가 한 번에 빌드된다. 루트와 `Parent/` 아래 두 프로젝트는 POM이므로 성공 수가 JAR 수는 아니다. 이 루트에는 이 저장소의 `-Pline43` 프로필을 붙이지 않는다.
- [MVC 의존성](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41)의 [관리 버전](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L169)은 `0.9`다. 루트 목록에서 MVC 뒤에 있는 [validation 모듈](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/pom.xml)도 `org.egovframe.rte:spring-modules-validation:0.9`이므로 Maven이 의존 순서에 따라 먼저 빌드한다. 이때 센터의 같은 좌표가 대신 쓰이지 않는다.
- [태그의 `src/main`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main)에는 리소스만 있고 생성 JAR의 `.class`는 0개였다. [RteFieldChecks.java](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java#L21-L43) 21행의 `import`와 43행의 `extends FieldChecks`에서 컴파일이 실패했다. 네트워크 오류나 다른 프로젝트 실패는 같은 결과로 세지 않는다.

## B. 같은 좌표의 센터 배포본으로 대조

`-pl`에 **제외 경로 하나만** 지정한다. `!`는 셸이 해석하지 않도록 작은따옴표로 감싼다. 모듈 디렉터리를 삭제하지 않는다. 루트가 여전히 해당 POM을 읽어 프로젝트 목록을 구성하기 때문이다. MVC의 의존성 선언은 그대로 둔다.

```bash
build43 control43 maven-control43 -pl '!Presentation/spring-modules-validation' \
  -fae -Dmaven.test.skip=true clean package | tee "$run/control43.log"
validation="$run/maven-control43/org/egovframe/rte/spring-modules-validation/0.9"
jarfile="$validation/spring-modules-validation-0.9.jar"
grep -Fx 'spring-modules-validation-0.9.jar>egovframe=' "$validation/_remote.repositories"
grep -Fx 'spring-modules-validation-0.9.pom>egovframe=' "$validation/_remote.repositories"
printf '%s  %s\n' 0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e \
  "$jarfile" | shasum -a 256 -c -
jar tf "$jarfile" | grep -Fx 'org/springmodules/validation/commons/FieldChecks.class'
```

관측한 Maven 저장소 ID는 [POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)과 [JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) 모두 `egovframe`이었다. JAR에 위 클래스가 있었다. 해시나 출처가 다르면 같은 대조군으로 판정하지 않는다.

## 두 로그의 기계 판정

저장소 루트에서 아래 명령으로 [검사기](../../tools/reactor43.py)를 실행한다. A만 검사할 때는 `--control`을 생략한다.

```bash
test "$status" -eq 1
python3 -m tools.reactor43 --pom "$run/source43/pom.xml" \
  --source "$run/source43.log" --control "$run/control43.log"
```

- [태그 원장](../../artifacts/releases.csv)의 SHA-256으로 루트 POM을 확인한 뒤 선언 목록을 Maven 3.9.16 영문 배치 로그의 계획·실행·요약과 대조한다. `clean`, 성공한 JAR 모듈의 시험 컴파일·실행 생략과 패키징, MVC 실패 뒤 다른 프로젝트의 실행을 확인한다. 로그만으로 실제 명령행이나 캐시 출처를 증명할 수는 없다.
- JSON의 `source`는 루트 `SUCCESS`, validation `SUCCESS`, MVC만 `FAILURE`, 전체 `BUILD FAILURE`다. MVC 컴파일러의 21행 패키지 누락과 43행 `class FieldChecks` 오류가 모두 필요하다. `control`은 validation 없이 루트와 MVC를 포함한 30개 모두 `SUCCESS`여야 한다. 두 로그를 따로 대조했을 때 성공 수는 각각 30/31과 30/30이었다.
- 검사기 종료 코드 0은 **기록한 결과와 일치**한다는 뜻이지 원본 빌드 성공이 아니다. 프로젝트 누락·중복, 다른 실패, 원본 빌드 성공 등 결과가 바뀌면 새 로그를 확인한다. B의 출처와 JAR 해시는 위 절차로 별도 확인한다.

## B의 MVC 선택 시험

B의 트리와 캐시에서만 이어서 실행한다. `-am`으로 MVC에 필요한 루트·로깅·공통 모듈도 빌드하되 validation 제외를 유지한다. `-rf`로 A를 재개하거나 MVC 하위 POM만 실행하는 방식과 다르다.

```bash
build43 control43 maven-control43 \
  -pl 'Presentation/org.egovframe.rte.ptl.mvc,!Presentation/spring-modules-validation' \
  -am -Dtest=FormValidationTest,RequestDataBindingTest,ApplicationContextSetupTest \
  -Dsurefire.failIfNoSpecifiedTests=false test | tee "$run/mvc43.log"
reports="$run/control43/Presentation/org.egovframe.rte.ptl.mvc/target/surefire-reports"
grep -lF "$jarfile" "$reports"/TEST-*.xml
```

상위 모듈에 선택한 시험이 없어도 진행하도록 했으므로 `BUILD SUCCESS`만으로 통과시키지 않는다. MVC의 Surefire XML 세 개 모두에서 B의 validation JAR 경로를 확인했고, 아래 네 건이 실행됐다.

| 시험 | 건수 | 확인 범위 |
| --- | ---: | --- |
| [FormValidationTest](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/validation/FormValidationTest.java) | 2 | 시험 자체의 `EmployeeValidator`로 필드 오류 확인 |
| [RequestDataBindingTest](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/bind/RequestDataBindingTest.java) | 1 | 요청 값과 날짜 바인딩 |
| [ApplicationContextSetupTest](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/mvcTest/ApplicationContextSetupTest.java) | 1 | MockMvc의 `/form` 응답 본문·상태와 `/wrong`의 404 |

이 결과는 `FieldChecks`를 참조하는 MVC가 센터 JAR로 컴파일되고 선택한 시험을 통과한 범위다. `FieldChecks` 구현 자체의 동작, 전체 회귀 시험, 센터 JAR의 원본 소스·조립 절차나 배포본과의 바이트 일치는 입증하지 않는다. 공식 태그나 배포본을 변경하지 않았다.
