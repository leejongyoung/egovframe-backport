# 4.3.2 파일 처리 시험의 홈 경로 대조

**내부 시험용 수정안 · 2026-12-29** — [패치](file-home.patch)는 실행환경 `v4.3.2-Final`의 [FilehandlingServiceTest.testCd](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L382-L396)만 바꾼다. 제품 코드와 `testIOUtils`는 변경하지 않는다.

[원본 시험](../tests43.md)은 `cd("")` 후 특정 계정의 고정 경로와 현재 위치가 다른지 확인한 뒤, 그 경로로 이동했다고 기대했다. 하지만 [EgovFileUtil.cd](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/main/java/org/egovframe/rte/fdl/filehandling/EgovFileUtil.java#L161-L176)는 빈 문자열이면 JVM의 `user.home`을 선택하고, 지정한 경로가 없으면 이전 위치를 유지한다. 원본에서 마지막 비교가 실패한 것은 고정 경로로 이동하지 못해 임시 홈에 남았기 때문이다.

수정안은 실제로 만든 임시 디렉터리와 홈이 다른지 확인한다. 먼저 절대 경로를 지정해 임시 디렉터리로 이동하고, 이어서 `cd("")`로 홈에 돌아오는지 **두 번 모두** `pwd()`의 URI와 비교한다. 시작 위치가 홈이더라도 이동을 생략하면 실패한다. Linux·macOS·Windows의 경로 구분자나 드라이브 문자를 직접 조합하지 않고 두 기대값을 Commons VFS로 해석한다. `finally`에서 시험 시작 위치(`user.dir`)로 복귀하고 시험이 만든 디렉터리만 삭제한다. 홈은 존재하는 디렉터리여야 한다.

## 재현

저장소 루트에서 Bash로 실행한다. [컨테이너 준비](../container/README.md)의 로컬 `line43` 이미지와 [원본 시험용 캐시](../tests43.md)가 필요하다. 새 Git 아카이브에만 적용하고, 한글과 공백이 있는 별도 홈을 시험 JVM에 전달한다.

```bash
set -euo pipefail
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
patch="$PWD/verification/runtime/controls/file-home.patch"
mkdir -p build/phase10/05
run=$(mktemp -d "$PWD/build/phase10/05/home-XXXXXXXX")
src="$run/source"; mkdir "$src"
git -C build/phase5/runtime/objects.git archive "$rev" | tar -xf - -C "$src"
(
  cd "$src"
  export GIT_CEILING_DIRECTORIES="$run"
  git apply --check "$patch"
  git apply "$patch"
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
    mkdir "$HOME" "/tmp/시험 홈" /tmp/source /tmp/repo
    cp -R /source/. /tmp/source/
    cp -R /cache/. /tmp/repo/
    cp -Rn /surefire/. /tmp/repo/org/apache/maven/surefire/
    cd /tmp/source
    mvn -V -B -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/repo \
      -pl :org.egovframe.rte.fdl.filehandling -am -Dtest=FilehandlingServiceTest#testCd \
      "-Duser.home=/tmp/시험 홈" -Dsurefire.failIfNoSpecifiedTests=false clean test
    grep -E "<testsuite |<testcase |name=\"user.home\"" Foundation/org.egovframe.rte.fdl.filehandling/target/surefire-reports/TEST-*.FilehandlingServiceTest.xml
  ' > "$run/test.log" 2>&1
grep -E 'BUILD SUCCESS|<testsuite |<testcase |name="user.home"' "$run/test.log"
```

## 결과와 한계

Linux arm64, Maven 3.9.16, Temurin 8u504에서 종료 코드 0. Surefire XML에서 `user.home=/tmp/시험 홈`, `testCd` **1건 통과**(`tests=1`, `errors=0`, `failures=0`, `skipped=0`)를 확인했다. macOS·Windows에서는 실행하지 않았다. 파일 모듈 전체나 후속 Excel 시험의 통과를 뜻하지 않는다. 원본 집계와 **HOLD** 판정은 유지한다.
