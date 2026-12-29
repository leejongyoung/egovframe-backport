# Beta-2 · macOS의 `fdl.reactive` 시험

[원본 전체 시험](../../../contribution/phase10.md) `52468091367`의 `org.egovframe.rte.fdl.reactive`는 macOS 15 Intel에서 **15/16, 오류 1건**(실패·건너뜀 0건), Linux와 Windows에서는 각각 16/16이다. 세 결과 모두 XML 4개다. 이 집계만으로 macOS의 메서드·예외나 소켓 차단 여부를 알 수 없다. 별도로 보존된 [기본 시험](../line51.md)의 macOS **arm64**·Temurin 17.0.21.1 XML은 아래 16건을 모두 통과했다. Intel에서의 통과 근거는 아니다.

| Beta-2 시험 클래스 | 원본 사례 | 확인할 차이 |
| --- | ---: | --- |
| `EgovSequenceGeneratorTest` | 3 | [Mockito 확장과 정적 모킹](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.reactive/src/test/java/org/egovframe/rte/fdl/reactive/idgnr/EgovSequenceGeneratorTest.java#L17-L34)을 쓰는 클래스다. `generateSequence`는 모킹 결과와 호출 횟수, 다른 두 메서드는 실제 시퀀스 1,000개와 문자열 200개의 특성을 확인한다. |
| `EgovMdcContextConfigTest` | 2 | 재사용 스레드에서 다음 시퀀스의 완료·오류 시점 MDC 값 |
| `EgovReactiveUserIdWebFilterTest` | 5 | 모의 교환의 Principal·익명 사용자, Context와 MDC, 접근로그 연동, 순서 |
| `EgovReactiveWebAccessLogFilterTest` | 6 | [113행](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.reactive/src/test/java/org/egovframe/rte/fdl/reactive/logging/EgovReactiveWebAccessLogFilterTest.java#L110-L118)은 숫자 IP와 포트를 모의 요청의 원격 주소로 넣는다. 필터는 주소 문자열을 기록한다. 서버를 열거나 해당 주소로 접속하는 시험이 아니다. |

## 사례 확인

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)은 15/16이다. `EgovSequenceGeneratorTest.generateSequence` 22행에서 `IllegalStateException`과 같은 형식의 마지막 원인이 관측됐다. 모의 객체 초기화가 필요한 시험과 일치하지만 이 예외만으로 OS 차단 원인을 특정하지 않는다.

저장소 루트에서 [판독기](macos_reactive.py)를 실행한다. 첫 명령은 보존된 XML의 항목을 원본 소스 네 파일의 SHA-256·메서드와 대조한다. 두 번째는 `CONTROL`에 [검증한 호스팅 대조군](../native/README.md) macOS `line51`의 압축 해제 루트를 지정한다. 이 실행의 패치는 `beta-offline-io.patch` 하나이며 아래의 Mockito 대조와 별개다.

```bash
mise exec python@3.12.16 -- python -m verification.runtime.controls.macos_reactive \
  --source build/phase8/05/source51
mise exec python@3.12.16 -- python -m verification.runtime.controls.macos_reactive \
  --source build/phase7/source51 --control "$CONTROL"
```

- 로컬 XML에서는 미통과 시 예외 형식·시험 행·원인 형식과 일부 Attach·소켓 호출 프레임 유무만 출력한다. `false`는 해당 프레임을 찾지 못했다는 뜻이다. 호스팅 요약에는 프레임이 없고 통과 사례의 개별 이름도 없다. 미통과 식별자와 프로젝트 집계를 대조하며 빈 형식이나 행은 추정하지 않는다.
- JVM의 동적 계측 부착(Attach)은 로컬 소켓과 임시 파일을 쓸 수 있다. Mockito 초기화·부착 단계 오류와 애플리케이션의 네트워크 요청은 별개다. 소켓 프레임만으로도 [샌드박스](../native/macos.md)가 거부했다고 확정할 수 없다. 접근로그·MDC·시퀀스 단언이 다르다면 그 기능과 입력을 확인한다. 포트 허용이나 주소 변경으로 처리하지 않는다.
- 종료 1은 모듈 미통과 또는 호스팅 루트 Maven 실패, 2는 근거 불일치다. 로컬 XML 판독 성공은 Maven 종료 상태를 대신하지 않는다. 원문 XML·로그는 외부에 올리지 않는다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)에서는 Intel의 네 XML에서 16/16이 통과했다. 이 모듈과 Excel·Boot Logging의 시험 JVM 시작 시 Mockito를 로드했다. 네트워크 정책은 그대로였다. AI core가 실패했으므로 macOS 전체 통과는 아니다.

## 동적 부착 없이 같은 시험 실행

[대조 패치](macos-reactive.patch)는 일회용 사본의 해당 모듈 Surefire 포크에만 원본 의존성 `mockito-core` 5.24.0을 시작 시 `-javaagent`로 로드한다. `@{argLine}`으로 JaCoCo를 유지한다. 제품·시험 코드, 시험 선택, 루트 POM, macOS 정책을 바꾸지 않는다. **동적 부착 의존성만 확인하는 대조**이며 호스팅 오류의 원인을 전제하지 않는다.

[격리 이미지와 전용 캐시](../container/README.md), [JUnit Platform 제공자](../native/README.md)를 준비한 뒤 Bash에서 실행한다. 아래 Linux 컨테이너에서는 추가로 동적 부착을 끈다. `--network=none`은 루프백을 남기므로 macOS 정책 재현은 아니다.

```bash
set -euo pipefail
mkdir -p build/phase11/13
run=$(mktemp -d "$PWD/build/phase11/13/agent-XXXXXXXX")
src=$run/source; mkdir "$src" "$run/reports"
db=build/phase5/runtime/objects.git
rev=617153f5854ed707b93a3783f2b95743035460b1
test "$(git -C "$db" rev-parse 'refs/tags/v5.1.0-Beta-2^{commit}')" = "$rev"
git -C "$db" archive "$rev" | tar -xf - -C "$src"
GIT_CEILING_DIRECTORIES="$run" git -C "$src" apply "$PWD/verification/runtime/controls/macos-reactive.patch"
image=$(cat build/phase9/12/line51-arm64.iid)
[[ $image =~ ^sha256:[0-9a-f]{64}$ && $(id -u) != 0 && $(id -g) != 0 ]]
status=0
docker run --rm --pull=never --platform linux/arm64 --network=none --read-only \
  --user "$(id -u):$(id -g)" --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=1g,mode=1777 \
  -v "$src:/source:ro" -v "$PWD/build/phase7/maven51:/cache:ro" \
  -v "$PWD/verification/web-sample/settings.xml:/settings.xml:ro" \
  -v "$run/reports:/reports" --entrypoint /usr/bin/env "$image" -i /bin/bash -c '
    set -euo pipefail
    export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul
    export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
    export MAVEN_SKIP_RC=true MAVEN_CONFIG="$HOME/.m2" JAVA_TOOL_OPTIONS="-Duser.home=$HOME -XX:+DisableAttachMechanism"
    mkdir "$HOME" /tmp/source /tmp/repo
    cp -R /cache/. /tmp/repo/
    cp -R /source/. /tmp/source/
    cd /tmp/source
    status=0
    mvn -B -V -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/repo \
      -pl :egovframe-rte-fdl-reactive -am clean test || status=$?
    cp Foundation/org.egovframe.rte.fdl.reactive/target/surefire-reports/TEST-*.xml /reports/
    exit "$status"
  ' > "$run/maven.log" 2>&1 || status=$?
target=$src/Foundation/org.egovframe.rte.fdl.reactive/target; mkdir "$target"
mv "$run/reports" "$target/surefire-reports"
mise exec python@3.12.16 -- python -m verification.runtime.controls.macos_reactive --source "$src"
test "$status" = 0
```

Linux arm64·Temurin 17.0.20.1·Maven 3.9.16에서 위 대조는 종료 0, `fdl.reactive` **16/16**(XML 4개, 실패·오류·건너뜀 0건)이었다. macOS에서 부착 단계 문제가 관측되면 같은 Intel 이미지와 동일한 격리 정책에서 새 사본 두 개에 동일한 모듈 시험을 실행하고, 한쪽에만 대조 패치를 적용해 같은 사례의 차이를 확인한다. 이번 Linux 결과로 Intel 원본의 오류를 지우지 않는다. **HOLD 유지.**
