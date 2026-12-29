# 4.3.2 Excel 미실행 26건 재시험

**2026-12-29 · 원본 선별 실행에서 6개 클래스의 26개 메서드가 모두 통과했다.** [이전 전체 실행](tests43.md)에서는 [선행 모듈 `fdl.filehandling`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.excel/pom.xml#L55)의 시험 실패로 Maven이 Excel 프로젝트 자체를 생략했다. 이는 Surefire의 시험별 건너뜀이 아니다. 이전 validation 파생본의 미실행 목록과 이번 XML의 `클래스#메서드` 집합이 정확히 일치했다. 서로 다른 실행의 통과 수를 더하지 않는다.

| [원본 시험 클래스](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.excel/src/test/java/org/egovframe/rte/fdl/excel) | 통과 / 대상 | POI 시험 클래스 | 통과 / 대상 |
| --- | ---: | --- | ---: |
| `EgovExcelControllerTest` | 2 / 2 | `EgovPOIExcelControllerTest` | 2 / 2 |
| `EgovExcelServiceTest` | 9 / 9 | `EgovPOIExcelServiceTest` | 9 / 9 |
| `EgovExcelUploadTest` | 2 / 2 | `EgovPOIExcelUploadTest` | 2 / 2 |

Linux arm64, Maven 3.9.16, Temurin 8u504에서 `clean test` 종료 코드 0, 7개 프로젝트 성공, XML 6개, 실패·오류·건너뜀·누락 각 0건이었다. `-am`으로 의존 모듈도 빌드하되 시험은 [기본 선택 규칙](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L958-L972)에 해당하는 Excel 클래스만 지정했다. `AbstractPOIExcelViewSecurityTest` 3건, 파일 처리 시험 자체, MVC는 이 실행에 포함되지 않는다. 전체 회귀시험 통과나 제품 변경·배포 승인 근거가 아니다. **HOLD 유지.**

## 원본에서 선별 재실행

저장소 루트의 Bash, Python 3.12, [로컬 이미지](container/README.md)와 [원본 시험용 캐시](tests43.md)가 필요하다. [업로드 시험의 DB](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.excel/src/test/resources/META-INF/spring/context-datasource.xml#L16-L18)는 내장 HSQL이다. 외부 네트워크와 기존 DB를 연결하지 않는다. 로그에는 로컬 호스트명 조회 오류가 있었으나 JUnit 오류는 없었다.

**매번 새로 푼 사본을 사용한다.** POM·소스·시험 설정은 수정하지 않는다. 시험 자체가 [통합 문서 파일](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.excel/src/test/java/org/egovframe/rte/fdl/excel/EgovExcelServiceTest.java#L65-L97)을 다시 쓴다. 이번 사본에서는 원본 `testdata` 28개 중 14개의 내용이 달라졌다. `clean`만으로 입력이 복원되지 않는다.

```bash
set -euo pipefail
export PATH="$(mise where python@3.12.16)/bin:$PATH"
mkdir -p build/phase10/06
run=$(mktemp -d "$PWD/build/phase10/06/targeted-XXXXXXXX")
src="$run/source43"
mkdir "$src" "$run/repo" "$run/home" "$run/tmp"
git -C build/phase5/runtime/objects.git -c core.autocrlf=false archive \
  34c80d0f2c1dd6aaa491481e27a9961fa7222fb9 | tar -xf - -C "$src"
selector=$(python3 -m tools.excel_coverage --source "$src" --selector)
cp -R build/phase7/maven43/. "$run/repo/"
surefire=org/apache/maven/surefire
rsync -a --ignore-existing "build/phase7/maven-control43/$surefire/" "$run/repo/$surefire/"
test ! -e "$run/repo/org/egovframe/rte/spring-modules-validation"
cp verification/web-sample/settings.xml "$run/settings.xml"
image=$(<build/phase9/12/line43-arm64.iid)
status=0
docker run --rm --pull=never --network=none --read-only --tmpfs /tmp --memory 2g --cpus 2 \
  --user "$(id -u):$(id -g)" -v "$run:$run" -w "$src" \
  -e HOME="$run/home" -e TMPDIR="$run/tmp" -e MAVEN_CONFIG="$run/home/.m2" \
  -e JAVA_TOOL_OPTIONS="-Duser.home=$run/home -Djava.io.tmpdir=$run/tmp" \
  --entrypoint /usr/bin/mvn "$image" -B -ntp -o -fae -Dstyle.color=never \
  -s "$run/settings.xml" -gs "$run/settings.xml" -Dmaven.repo.local="$run/repo" \
  -pl :org.egovframe.rte.fdl.excel -am -Dtest="$selector" \
  -Dsurefire.failIfNoSpecifiedTests=false clean test >"$run/maven.log" 2>&1 || status=$?
printf '%s\n' "$status" >"$run/maven.status"
python3 -m tools.excel_coverage --source "$src" --log "$run/maven.log" \
  --exit-code "$status" --output "$run/excel.json"
```

`--selector`는 [원본 인벤토리](../../tools/runtime43_tests.py)의 클래스 목록을 사용하며 Excel `src`와 실행 전 `testdata`의 SHA-256, 기존 `target` 유무를 확인한다. `failIfNoSpecifiedTests=false`는 선행 모듈에 지정한 클래스가 없어도 계속하라는 뜻이다. Maven 성공만으로 시험 통과를 판정하지 않는다.

## 전체 파생본에서 별도 확인

[서비스 대조 실행](controls/regression.sh)이 출력한 **실험 폴더**를 `work`로 지정한다. 이 명령은 시험을 다시 돌리지 않는다. 선별 실행 XML을 복사하지 말고 전체 실행의 소스·로그·종료 코드·XML을 한 묶음으로 사용한다.

```bash
python3 -m tools.excel_coverage --kind services --source "$work/input/source43" \
  --log "$work/run/maven.log" --exit-code "$(<"$work/run/maven.status")" \
  --output "$work/excel.json"
```

validation만 보충한 이전 전체 실행도 같은 방식으로 읽는다. 아래 예는 Maven `SKIPPED`, XML 0개, `missing` 26건으로 **검사기 종료 코드 1**이 나온다. 이전 기록은 덮어쓰지 않는다.

```bash
old=build/phase9/05/derived
code=0
python3 -m tools.excel_coverage --kind derived --source "$old/source43" \
  --log "$old/maven.log" --exit-code "$(<"$old/maven.status")" \
  --output "$run/previous.json" || code=$?
test "$code" = 1
python3 - "$run/previous.json" "$run/excel.json" <<'PY'
import json, pathlib, sys
old, selected = (json.loads(pathlib.Path(p).read_text()) for p in sys.argv[1:])
if not selected['excel_complete'] or old['missing'] != sorted(selected['cases']):
    sys.exit('이전 미실행 목록과 선별 통과 목록이 다릅니다.')
print('일치한 메서드 수:', len(old['missing']))
PY
```

[검사기](../../tools/excel_coverage.py)는 한 번의 Reactor Summary·종료 코드, Excel 로그 합계와 XML의 클래스·메서드·결과를 대조한다. 선별 실행에서는 홈·임시 폴더·캐시와 `-Dtest` 값도 확인한다. 전체 실행에는 `-Dtest`를 허용하지 않는다. 절대 실행 경로를 대조하므로 이동 전에 판정한다. 원본 로그·XML·캐시·시험 데이터는 `build/` 밖으로 옮기거나 커밋하지 않는다.

- `0`: Excel 메서드 전부 통과(`excel_complete`). 전체 Maven의 `build`·`exit_code`와 다른 모듈의 판정은 [전체 시험 기록](tests43.md)에서 따로 확인한다.
- `1`: 미실행·건너뜀·실패·오류 등으로 Excel 미완료. `cases`는 실제 사례만, `missing`은 실행되지 않은 메서드만 담는다.
- `2`: 소스·선택·실행 경로·합계 불일치, 중복·추가 메서드 등으로 근거를 사용할 수 없다. 기존 출력은 이번 결과가 아니다.
