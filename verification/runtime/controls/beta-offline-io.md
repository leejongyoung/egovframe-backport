# 5.1.0-Beta-2 스트림 시험의 외부 통신 대조

[패치](beta-offline-io.patch)는 [원본 `FilehandlingServiceTest#testIOUtils`](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L501-L509)에서만 `commons.apache.org` 응답을 메모리 입력으로 바꾼다. 영문·LF·한글을 UTF-8로 인코딩하고 `IOUtils.toString(in, StandardCharsets.UTF_8)`의 결과 전체를 원문과 비교한다. `finally`의 `IOUtils.closeQuietly(in)`과 다른 시험에서 로컬 리소스를 읽는 `URL` 가져오기는 유지한다. HTTPS 연결은 검증하지 않는다.

## 적용과 확인

저장소 루트에서 Bash로 실행한다. 태그와 원본 파일을 확인한 뒤 새 사본에만 적용한다. Windows에서도 보관 파일과 패치는 LF를 유지한다.

```bash
set -euo pipefail
db=build/phase5/runtime/objects.git
rev=617153f5854ed707b93a3783f2b95743035460b1
test "$(git -C "$db" rev-parse 'refs/tags/v5.1.0-Beta-2^{commit}')" = "$rev"
mkdir -p build/phase11/09
run=$(mktemp -d "$PWD/build/phase11/09/io-XXXXXXXX")
src="$run/source"; mkdir "$src"
git -C "$db" archive "$rev" | tar -xf - -C "$src"
f=Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java
patch="$PWD/verification/runtime/controls/beta-offline-io.patch"
export GIT_CEILING_DIRECTORIES="$run"
test "$(git hash-object --no-filters "$src/$f")" = "$(git -C "$db" rev-parse "$rev:$f")"
git -C "$src" apply --check -p1 "$patch"
git -C "$src" apply -p1 "$patch"
git -C "$src" apply -R --check -p1 "$patch"
```

[격리 환경](../container/README.md)의 `line51` 이미지에서 외부 통신을 막고 수정 사본과 `maven51` 캐시 사본을 사용한다. 사본 루트에서 단일 시험을 지정한다.

```bash
mvn -V -B -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/repo \
  -pl :egovframe-rte-fdl-filehandling -am -Dtest=FilehandlingServiceTest#testIOUtils \
  -Dsurefire.failIfNoSpecifiedTests=false clean test
```

선행 모듈에는 지정 시험이 없을 수 있으므로 종료 코드 0만으로 판정하지 않는다. 파일 처리 모듈의 `target/surefire-reports/TEST-*.FilehandlingServiceTest.xml`에서 `testIOUtils` 1건, 실패·오류·건너뜀 각 0건을 요구한다.

원본 파일과의 일치, Beta-2 적용 및 역적용 검사, [4.3.2](offline-io.md) 원본에 대한 적용 거부를 확인했다. Linux arm64의 격리된 JDK 17에서 원본은 503행의 `UnknownHostException`으로 실패했고, 수정한 사본은 Maven 종료 0, 같은 메서드 1/1 통과였다. 과거 세 OS의 집계에 같은 예외가 있었다는 증거는 아니다. 원본 집계와 **HOLD**는 유지한다.
