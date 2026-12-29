# 실행환경 5.1.0-Beta-2 소스 빌드와 원본 시험

**2026-12-29 KST, macOS arm64 · Temurin 17.0.21.1 · Maven 3.9.16**에서 [공식 릴리스 `v5.1.0-Beta-2`](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)의 [커밋 `617153f5854ed707b93a3783f2b95743035460b1`](https://github.com/eGovFramework/egovframe-runtime/commit/617153f5854ed707b93a3783f2b95743035460b1)을 `git archive`로 풀어 원본 POM 그대로 빌드했다. 전체 패키징과 선별 시험은 별개다.

| 단계 | 대상 | 관측 결과 |
| --- | --- | --- |
| `clean verify` | 루트 및 하위 모듈 전체, 시험 컴파일·실행 생략 | 34개 프로젝트 모두 성공 |
| `test` | MVC와 선행 프로젝트만 선택 | 6개 프로젝트 성공, MVC 3개 클래스 4건 통과, 실패·오류·건너뜀 0건 |
| `-fae clean verify` | [전체 프로젝트, 원본 시험 설정](#전체-프로젝트의-기본-시험) | 34개 프로젝트 성공, 24개에서 시험 3,099건 통과·5건 건너뜀, 실패·오류 0건 |

[루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1-L75)의 버전은 `5.1.0`, 컴파일 기준은 Java 17, Spring Framework는 `6.2.19-egov.2`다. **`5.1.0`은 Maven 버전이지 Final 태그가 아니다.** [웹 예제의 소스 빌드](../web-sample/README.md)에 사용한 태그 없는 `main` 커밋 `89b47b26edfc57d2033fe04412ddd9e45960fd31`은 [파일 트리는 같아도 커밋이 다르다](../../upstream/runtime.md). 이번에는 그 작업 디렉터리나 설치 파일을 재사용하지 않았다. 이 결과로 센터의 `5.1.0` JAR을 만든 커밋이나 바이너리 일치 여부를 판정할 수 없다.

## 새 디렉터리에서 재현하기

저장소 루트에서 Git, tar, `shasum`, Python 3.12 이상, [JDK 17](../jdks.md), Maven 3.9.16과 네트워크를 사용한다. 관측 시 소스는 `build/phase7/source51`, 빈 로컬 저장소는 `build/phase7/maven51`이었다. 아래는 재실행마다 새 경로를 만든다. 태그 대상과 [기록된 루트 POM SHA-256](../../artifacts/releases.csv)이 다르면 빌드 전에 중단한다.

```sh
(
  set -eu
  mkdir -p build/phase7/12
  run=$(mktemp -d "$PWD/build/phase7/12/run-XXXXXXXX")
  printf '작업 경로: %s\n' "$run"
  tag=refs/tags/v5.1.0-Beta-2
  rev=617153f5854ed707b93a3783f2b95743035460b1
  git init --bare -q "$run/objects.git"
  git -C "$run/objects.git" fetch --no-tags --depth=1 \
    https://github.com/eGovFramework/egovframe-runtime.git "$tag:$tag"
  test "$(git -C "$run/objects.git" rev-parse "$tag^{commit}")" = "$rev"
  git -C "$run/objects.git" archive -o "$run/runtime.tar" "$rev"
  mkdir "$run/source51" "$run/maven51"
  tar -xf "$run/runtime.tar" -C "$run/source51"
  printf '%s  %s\n' f687c2a674d0436f02fe762e0d9034251d6c7894a0bd7d96870a78b0c78bc907 \
    "$run/source51/pom.xml" | shasum -a 256 -c -

  JAVA_HOME=$(python3 -m tools.jdks --home 17)
  export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
  settings="$PWD/verification/web-sample/settings.xml"
  cd "$run/source51"
  build51() {
    mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$run/maven51" "$@"
  }
  build51 -fae -Dmaven.test.skip=true clean verify
  mvc=Presentation/org.egovframe.rte.ptl.mvc
  build51 -pl "$mvc" -am \
    -Dtest=FormValidationTest,RequestDataBindingTest,ApplicationContextSetupTest \
    -Dsurefire.failIfNoSpecifiedTests=false test
  grep '<testsuite ' "$mvc"/target/surefire-reports/TEST-*.xml
)
```

[사용자·전역 설정](../web-sample/settings.xml)은 [Central](https://repo.maven.apache.org/maven2/)과 [센터 Maven](https://maven.egovframe.go.kr/maven/)을 지정한다. 두 단계끼리만 캐시를 공유한다. 외부 의존성이나 플러그인을 받지 못했다면 소스 컴파일·시험 실패와 구분한다. [루트의 기본 목표](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1023-L1179)가 `install`이므로 목표를 생략하지 않는다. 두 단계 모두 `install`·`deploy`는 실행하지 않았다.

## 결과 판독

- **패키징:** 루트와 `Parent` 두 곳은 POM이다. JAR 모듈은 AI 3, Batch 1, Foundation 12, Integration 2, Persistence 7, Presentation 2, Boot 4로 31개다. `-fae`는 가능한 나머지 프로젝트도 빌드하는 옵션이지 실패를 무시하지 않는다. 모듈 제외나 소스 JAR·Javadoc 생략 옵션 없이 `verify`까지 실행했다. 34개 성공은 JAR 34개나 시험 34건을 뜻하지 않는다.
- **시험 선택:** [MVC 모듈](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/pom.xml)에 `-am`을 적용하면 루트와 Foundation의 logging·cmmn·string·filehandling이 함께 들어간다. 선행 모듈에 지정한 시험이 없어도 진행하도록 한 옵션은 MVC에도 적용된다. 따라서 `BUILD SUCCESS`만 보지 말고 MVC의 `TEST-*.xml` 세 개에서 아래 건수와 각각 `failures="0"`, `errors="0"`, `skipped="0"`을 확인한다. 파일이 빠졌거나 건수가 다르면 같은 결과가 아니다.

| 원본 시험 | 건수 | 확인한 동작 |
| --- | ---: | --- |
| [FormValidationTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/validation/FormValidationTest.java) | 2 | 속성값과 모의 서블릿 요청을 각각 바인딩한 뒤 ID·이름에는 오류가 없고 나이에는 오류가 있음 |
| [RequestDataBindingTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/bind/RequestDataBindingTest.java) | 1 | 요청 문자열을 정수와 `yyyy/MM/dd` 날짜로 변환하고 ID·이름을 보존함 |
| [ApplicationContextSetupTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Presentation/org.egovframe.rte.ptl.mvc/src/test/java/org/egovframe/rte/ptl/mvc/mvcTest/ApplicationContextSetupTest.java) | 1 | 독립형 MockMvc에서 `/form`은 200과 `hello`, `/wrong`은 404를 반환함 |

[공식 CI 정의](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/.github/workflows/ci.yml)는 패키징에서 `-Dmaven.test.skip=true verify`를 사용하고, 별도 시험에서 MongoDB 두 모듈과 리액티브 Cassandra·Redis를 제외한다. 위 선별 시험 4건은 아래 전체 프로젝트 집계에 더하지 않는다.

## 전체 프로젝트의 기본 시험

2026-12-29에 같은 태그·JDK·Maven으로 모듈이나 시험을 명령행에서 제외하지 않고 실행했다. **`BUILD SUCCESS` 34개 중 시험 XML이 있는 프로젝트는 24개**다. [Surefire 기본 선택](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1097-L1108)은 `*Test.java`이고 `Abstract*.java`와 `*Suite.java`는 제외한다. XML 374개에서 `testcase` 3,104건을 확인했다. 통과 3,099건, 실패·오류 각 0건, 건너뜀 5건이다.

| 구분 | 프로젝트 | 근거 |
| --- | ---: | --- |
| 전건 통과 | 23 | 2,913건 통과. MVC 212건 포함 |
| 일부 건너뜀 | 1 | `fdl.filehandling` 191건 중 186건 통과. Windows 전용 [EgovFilesTest 1건](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesTest.java#L238)·[EgovFilesSecurityTest 4건](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L80-L119)은 macOS에서 `skipped` |
| 시험 실행 생략 | 4 | 시험 컴파일 후 `Tests are skipped.` 원본 POM의 `skipTests=true`: [data.mongodb](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Persistence/org.egovframe.rte.psl.data.mongodb/pom.xml#L130), [reactive.mongodb](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Persistence/org.egovframe.rte.psl.reactive.mongodb/pom.xml#L141), [reactive.cassandra](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Persistence/org.egovframe.rte.psl.reactive.cassandra/pom.xml#L141), [reactive.redis](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Persistence/org.egovframe.rte.psl.reactive.redis/pom.xml#L138) |
| 실행할 시험 없음 | 3 | Boot starter access·crypto·security에서 `No tests to run.` |
| POM | 3 | 루트와 Parent 두 프로젝트 |

마지막 세 행은 XML이 없어 건수에 넣지 않았다. 특히 네 모듈의 생략은 서비스 연결 실패도, 외부 DB 연동 성공도 아니다. Windows 동작과 실제 서블릿 컨테이너 기동도 이 결과로 판단하지 않는다.

### 원본 POM에서 제외한 설정 시험 8건

별도 대조군에서는 **Redis 연결 팩터리 설정 4건, Cassandra 세션 설정 4건**이 통과했다. 전체 빌드 XML 3,104건에 포함하지 않는다. 원본 커밋을 [이전에 준비한 Linux arm64 빌드 이미지](container/README.md)의 임시 파일시스템에만 풀고 두 모듈의 시험 생략 설정만 바꿨다. 접속할 노드가 없는 환경에서도 실행할 수 있는 두 클래스만 선택했다. 저장소 CRUD, 인증 성공 또는 실제 서비스 연결을 확인한 결과가 아니다.

저장소 루트에서 아래 작업을 실행한다. `work/repo`는 기본 시험에서 사용한 전용 Maven 캐시다. 이미지와 입력을 준비한 뒤 네트워크를 차단하며, 두 XML 모두 4건·실패·오류·건너뜀 각 0건인지 확인한다.

```bash
set -eo pipefail
work="$PWD/build/phase8/05"
image=$(<build/phase7/15/line51-arm64.iid)
git -C build/phase5/runtime/objects.git archive 617153f5854ed707b93a3783f2b95743035460b1 |
docker run -i --rm --pull=never --platform linux/arm64 --network none --read-only \
  --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nodev,nosuid,size=2g,mode=1777 \
  -v "$work/repo:/cache:ro" -v "$PWD/verification/web-sample/settings.xml:/settings.xml:ro" \
  --entrypoint /bin/bash "$image" -euc '
  export HOME=/tmp/home MAVEN_OPTS=-Duser.home=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
  mkdir "$HOME" /tmp/source
  cd /tmp/source
  tar -xf -
  cp -R /cache /tmp/maven
  chmod -R u+rwX /tmp/maven
  for engine in cassandra redis; do
    pom="Persistence/org.egovframe.rte.psl.reactive.$engine/pom.xml"
    test "$(grep -Fc "<skipTests>true</skipTests>" "$pom")" = 1
    sed -i "s|<skipTests>true</skipTests>|<skipTests>false</skipTests>|" "$pom"
  done
  mvn -o -B -ntp -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/maven \
    -pl :egovframe-rte-psl-reactive-cassandra,:egovframe-rte-psl-reactive-redis -am \
    -Dtest=EgovCassandraConfigurationTest,EgovRedisConfigurationTest -Dsurefire.failIfNoSpecifiedTests=false test
  for engine in cassandra redis; do
    grep -F "tests=\"4\" errors=\"0\" skipped=\"0\" failures=\"0\"" Persistence/org.egovframe.rte.psl.reactive.$engine/target/surefire-reports/TEST-*ConfigurationTest.xml | cut -c1-300
  done
'
```

### 재현과 판독

위 새 디렉터리 절차에서 `build51()` 정의까지 진행한 뒤 나머지 부분을 다음으로 바꾼다. 관측 경로는 `build/phase8/05/source51`과 `build/phase8/05/verify.log`다. 판독에 성공하면 Maven 종료 코드를 돌려준다.

```sh
  status=0
  build51 -fae clean verify >"$run/verify.log" 2>&1 || status=$?
  cd - >/dev/null
  python3 -m tools.reactor51 --source "$run/source51" --log "$run/verify.log"
  exit "$status"
)
```

[판독기](../../tools/reactor51.py)는 루트 POM과 Reactor Summary, 모듈별 Surefire 로그와 `target/surefire-reports/TEST-*.xml`을 대조한다. JSON의 `reactor`는 Maven 상태, `classification`은 시험 근거다. `exceptions`에서 건너뜀·실패·오류의 `클래스#메서드`를 찾아 해당 XML을 확인한다. `environment_signal`은 연결 거부 등 환경 단서이지 원인 확정이 아니다.

- `compile`·`testCompile`이면 해당 모듈의 첫 컴파일 오류를, `environment-signal`이면 의존성 저장소·서비스 연결을 확인한다. `reactor-skipped`는 선행 실패부터 확인한다.
- `no-xml`·`empty-xml`·`all-skipped`는 통과가 아니다. 로그에 건수가 있는데 XML이 없거나 집계가 다르면 판독을 중단한다. 다른 실행의 XML을 섞지 말고 새 경로에서 재실행한다.
