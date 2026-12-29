# 4.3.2 스트림 시험의 외부 네트워크 의존 제거

**내부 시험용 수정안 · 2026-12-29** — [패치](offline-io.patch)는 실행환경 `v4.3.2-Final` 사본의 [FilehandlingServiceTest.testIOUtils](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L401-L409)와 이 시험에서만 쓰던 `URL` 가져오기 구문만 바꾼다. 제품 코드와 [홈 경로 시험](file-home.md)은 그대로 둔다.

[원본 시험](../tests43.md)은 외부 웹 사이트의 응답을 UTF-8로 읽고 빈 문자열이 아닌지만 검사했다. 이 방식은 스트림 처리에 문제가 없어도 이름 해석이나 HTTPS 연결이 막히면 단언에 도달하지 못한다. Maven의 `-o`만으로는 시험 코드의 접속을 막을 수 없다.

수정안은 영문, 줄바꿈(`\n`), 한글이 섞인 고정 문자열을 UTF-8 바이트로 변환해 `ByteArrayInputStream`으로 전달한다. 기존 `IOUtils.toString(in, StandardCharsets.UTF_8)` 호출과 `finally`의 `IOUtils.closeQuietly(in)`은 유지한다. 빈 결과뿐 아니라 줄바꿈 손실, 한글 손상, 일부만 읽은 결과도 실패하도록 **문자열 전체**를 비교한다. HTTP 응답이나 인증서 검증은 시험 대상이 아니다.

## 재현

저장소 루트에서 Bash로 실행한다. [로컬 `line43` 이미지](../container/README.md)와 [4.3.2 시험 캐시](../tests43.md)를 사용한다. 새 아카이브에는 스트림 패치만 적용하고 홈 경로 패치는 함께 적용 가능한지만 검사한다. 컨테이너는 외부 네트워크 없이 임시 홈과 캐시 사본을 사용한다.

```bash
set -euo pipefail
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
controls="$PWD/verification/runtime/controls"
mkdir -p build/phase10/07
run=$(mktemp -d "$PWD/build/phase10/07/io-XXXXXXXX")
src="$run/source"; mkdir "$src"
git -C build/phase5/runtime/objects.git archive "$rev" | tar -xf - -C "$src"
(
  cd "$src"
  export GIT_CEILING_DIRECTORIES="$run"
  git apply --check "$controls/offline-io.patch"
  git apply "$controls/offline-io.patch"
  git apply --check "$controls/file-home.patch"
)
image=$(<build/phase9/12/line43-arm64.iid)
docker run --rm --pull=never --platform linux/arm64 --network=none \
  --user "$(id -u):$(id -g)" --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=1g,mode=1777 \
  -v "$src:/source:ro" -v "$PWD/build/phase7/maven43:/cache:ro" \
  -v "$PWD/build/phase7/maven-control43/org/apache/maven/surefire:/surefire:ro" \
  -v "$PWD/verification/web-sample/settings.xml:/settings.xml:ro" \
  --entrypoint /usr/bin/env "$image" -i /bin/bash -euc '
    export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
    export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
    export MAVEN_SKIP_RC=true MAVEN_OPTS="-Duser.home=$HOME"
    mkdir "$HOME" /tmp/source /tmp/repo
    cp -R /source/. /tmp/source/
    cp -R /cache/. /tmp/repo/
    cp -Rn /surefire/. /tmp/repo/org/apache/maven/surefire/
    cd /tmp/source
    mvn -V -B -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/repo \
      -pl :org.egovframe.rte.fdl.filehandling -am -Dtest=FilehandlingServiceTest#testIOUtils \
      -Dsurefire.failIfNoSpecifiedTests=false clean test
    grep -E "<testsuite |<testcase " Foundation/org.egovframe.rte.fdl.filehandling/target/surefire-reports/TEST-*.FilehandlingServiceTest.xml
  ' > "$run/test.log" 2>&1
grep -E 'Apache Maven |Java version:|BUILD SUCCESS|<testsuite |<testcase ' "$run/test.log"
```

## 결과와 한계

Linux arm64, Maven 3.9.16, Temurin 8u504에서 종료 코드 0. Surefire XML로 `testIOUtils` **1건 통과**(`tests=1`, `errors=0`, `skipped=0`, `failures=0`)를 확인했다. 이 결과는 수정한 단일 시험에 한정한다. 다른 시험의 네트워크 격리나 파일 처리 모듈 전체의 통과를 뜻하지 않는다. 원본 시험 집계와 **HOLD** 판정은 유지한다.
