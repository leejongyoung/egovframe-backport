# 4.3.2 원본 단위시험의 범위와 판정

[태그 `34c80d0f`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)의 루트에서 **기본으로 선택되는 시험은 24개 모듈의 180개 클래스, `@Test` 메서드 614개**다. 이는 실행 건수가 아니다. 예를 들어 `ARIAEngineTest`는 한 메서드를 여러 입력으로 실행한다. [기존 패키징](line43.md)의 30/31은 시험을 생략한 결과이고 센터 JAR을 사용한 MVC 4건도 원본 집계에 넣지 않는다.

## Linux arm64 실행 결과 · 2026-12-29 KST

Maven 3.9.16·JDK 8에서 서로 다른 작업 폴더에 원본과 [독립 재컴파일한 파생본](recovery/README.md)을 풀어 각각 `clean test -fae`를 실행했다. Docker의 외부 네트워크를 끄고(`--network none`) 빈 임시 홈과 전용 오프라인 캐시만 사용했다. 컨테이너 내부와 외부의 작업 경로를 같게 두어 XML의 `basedir`를 확인했다. 두 실행 모두 Maven 종료 코드 1이다.

| 입력 | 프로젝트 성공 / 실패 / 생략 | XML | 시험 사례 | 통과 | 실패 | 오류 | 건너뜀 | 미실행 메서드 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Git 원본 | 22 / 8 / 1 | 156 | 1,878 | 1,848 | 2 | 24 | 4 | 79 |
| validation 재컴파일 | 23 / 7 / 1 | 174 | 1,931 | 1,901 | 2 | 24 | 4 | 26 |

- **차이:** 원본에서 컴파일하지 못한 MVC의 18개 클래스·53개 메서드가 파생본에서 모두 통과했다. 같은 클래스의 매개변수별 실행은 사례별로 센다. 미실행 메서드는 사례 수에 합산하지 않는다.
- **두 실행 공통:** DB·서버 연결 관련 12건(Access 1, MongoDB 8+1, Cassandra 1, Redis 1)과 외부 도메인 조회 오류 1건을 확인했다. 실제 서비스가 없는 이 실행에서 연결 실패만으로 제품 회귀를 판단하지 않는다.
- **별도 확인:** 설정 XML 28행의 스키마 선언 해석 오류로 Security 12건이 실패했다. 다른 1건은 파일 시험의 기대 홈과 실제 임시 홈 경로가 달랐다. 파일 모듈 실패로 Excel 26개 메서드는 실행되지 않았다. Surefire의 건너뜀 4건은 Windows 조건부 시험이다. 이 결과는 제품 수정이나 서버 연동 시험으로 대체하지 않는다.

### Security 설정의 오프라인 대조 실험

[시험 설정 8행](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/test/resources/META-INF/spring/config-context.xml#L8)은 `egov-security-4.3.0.xsd`를 가리킨다. [로컬 스키마 등록](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/main/resources/META-INF/spring.schemas)은 무버전과 4.3.2만 지원한다. **새 대조군**의 시험 XML에서 이 경로만 `egov-security-4.3.2.xsd`로 바꾸고 같은 망 차단 조건에서 `-pl :org.egovframe.rte.fdl.security -am -Dtest=EgovSecurityConfigTest -Dsurefire.failIfNoSpecifiedTests=false clean test`로 선별 실행하자 12/12 통과했다. 원본 집계는 유지한다. 네트워크가 열린 환경에서의 4.3.0 스키마 응답이나 실제 애플리케이션 설정에 대한 판단은 아니다.

## 서비스가 있는 전체 대조군 · `services`

앞의 두 실행과 구분한다. 별도 작업 폴더에서 `recovery43 --prepare-only`로 **재컴파일한 validation**을 보충하고 [Security 스키마](controls/security-xsd.md) → [파일 홈](controls/file-home.md) → [외부 URL 없는 스트림](controls/offline-io.md) 순으로 세 시험 수정안만 `git apply`한다. 제품 소스와 POM, 시험 선택 규칙은 바꾸지 않는다. 31개 프로젝트에 기본 선택 180개 클래스·614개 메서드가 그대로 남는다. DB 등은 기존 서버 대신 이 실행을 위한 일회용 서비스만 사용한다.

[실행 스크립트](controls/regression.sh)는 준비된 조립 JAR과 영수증 폴더를 받아 새 작업 폴더에서 사전 검사, 격리 실행, 결과 대조를 차례로 수행한다. 저장소 루트에서 실행한다. `build/phase9/03`은 [조립 영수증](recovery/README.md)이 있는 **읽기 전용 입력** 예시다. 스크립트가 출력하는 실험 폴더를 보존한다.

```bash
export PATH="$(mise where python@3.12.16)/bin:$PATH"
bash verification/runtime/controls/regression.sh build/phase9/03
```

전체 Maven 실행을 마친 뒤 **같은 위치**에서 결과만 다시 판정하려면 `work`에 출력된 실험 폴더를 지정한다. 서버를 다시 띄우거나 원본을 변경하지 않는다.

```bash
python3 -m tools.runtime43_tests --kind services --source "$work/input/source43" \
  --log "$work/run/maven.log" --exit-code "$(<"$work/run/maven.status")" \
  --output "$work/replay.json"
```

- 실행 전에는 같은 `--kind services --source …`에 로그와 종료 코드 없이 `--output "$work/inventory.json"`을 지정한다. 기존 `target`이 있으면 거부한다. 루트 POM과 모듈 POM 30개, `src/` 파일의 경로·바이트가 세 수정안을 적용한 태그와 일치해야 한다. 보충한 클래스는 사본 옆 `prepared.json`의 태그·`javac` 구분과 클래스 수·경로·SHA-256으로 확인한다. 실행 뒤에는 validation이 성공한 경우 `target/classes`의 클래스도 대조한다. 준비 기록 자체는 서명이나 출처 증명이 아니다.
- 실행 뒤의 입력 대조에서 Data Access가 덮어쓰는 `outResultFile.txt`는 Maven이 먼저 `target/test-classes`에 복사한 입력으로 확인한다. Batch가 추가하는 `csvData_NDX_20171101091132.csv`는 정해진 위치와 바이트가 맞을 때만 집계에서 뺀다. 원본 시험 리소스는 283개다. Excel이 쓰는 모듈의 `testdata/`는 `src/` 밖이며 이 검사의 대상이 아니다.
- `--exclude-services`를 허용하지 않는다. 시작한 프로젝트마다 `clean` 기록이 필요하다. 전체 XML에서 유일한 매개변수 시험은 원본의 사례명 1,344개도 대조한다. 따라서 전부 관측될 때의 기본 사례 수는 **1,957**(614 − 1 + 1,344)이다. 이는 통과 건수나 실제 실행 결과가 아니다.
- `excel_recovered`는 이전 두 실행에서 **미실행이던 Excel 6개 클래스·26개 메서드**가 이번 전체 실행에서 모두 통과했는지를 나타낸다. `projects["org.egovframe.rte.fdl.excel"]`에서 XML 수와 실패·오류·건너뜀·미실행을 확인한다. 선별 시험을 더하지 않는다. 이 값이 참이더라도 다른 프로젝트가 실패하거나 한 건이라도 건너뛰면 `complete`는 거짓이다. 서비스가 있는 대조군은 원본의 실패를 지우거나 제출·배포 보류를 해제하지 않는다.

## 두 서비스 사본에서 전체 사례 대조표 재검증

**보관분 재판정 · HOLD.** Phase 13과 14의 각 실행에서 XML 180개와 사례 1,957개를 확인했다. 통과 1,953건, Windows 조건부 생략 4건이며 실패·오류·미실행 메서드는 0건이다. 클래스 1,411개와 사례별 결과가 같고 서버 격리·제거 기록도 각각 확인됐다. 두 Maven 실행은 종료 0이지만 아래 두 명령은 모두 **종료 1**이다. 재현과 전건 통과는 다르다.

**2026-12-30 재실행(`build/phase16/15/run-ohPSgUXf`).** 이번 라운드에서 `services-op13w64r` 대조군과 조립본을 다시 대조했다. `assembly_equal`·`isolated_repeat`·`paired_match`·`full_inventory`·`windows_only_skips`가 모두 참이고, `case_groups`에서 통과 → 통과 1,953건, 31개 프로젝트 전부 SUCCESS였다. 대조 종료 코드는 아래 두 명령과 같은 **1**이다. 판정(HOLD)은 그대로다.

```bash
mkdir -p build/phase15/28
out=$(mktemp -d build/phase15/28/check-XXXXXXXX)
pair=(mise exec python@3.12.16 -- python -B -m verification.runtime.services.automation \
  build/phase13/13/services-90v6_vsd --against build/phase14/15/services-op13w64r)
"${pair[@]}" --case-ids > "$out/comparison.json"
"${pair[@]}" --verify "$out/comparison.json"
```

[자동 대조](services/README.md)는 두 실행의 로그와 XML을 원래 위치에서 다시 읽고, 통과를 포함한 사례별 결과와 건너뜀 사유, 미실행 메서드, 리액터 상태, 종료 코드를 원래 순서의 두 사본에 연결한다. `--verify`가 대조표와 다른 결과를 얻거나 근거가 불완전하면 종료 2다. 이 명령은 서버를 새로 실행하거나 다른 OS의 결과를 합산하지 않는다.

## Phase 14 15 · 직전 서비스 대조군과 비교

**보관분 재판정 · HOLD.** Phase 12와 Phase 13의 Linux aarch64·JDK `1.8.0_504` 기록에서 각각 XML 180개, 메서드 614개, 기본 사례 ID **1,957개**를 확인했다. `case_groups`에서 통과 → 통과 1,953건, 건너뜀 → 건너뜀 4건이었다. 실패·오류·미실행 메서드와 소실·추가 사례는 모두 0건이었다. 제품·시험 클래스 1,411개의 경로와 해시도 같았다. 두 Maven 종료 코드는 0이지만 **대조 종료 코드는 1**이다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.services.automation \
  build/phase12/13/services-hjvbx333 --against build/phase13/13/services-90v6_vsd --case-ids
```

네 건 모두 [`EgovFilesSecurityTest`의 Windows 조건부 사례](windows/line43.md)다. 드라이브·UNC·루트 상대 경로, 드라이브 상대 경로, ADS·끝 공백, 예약 장치명을 각각 다룬다. 메서드 시작 시 `os.name`을 소문자로 바꿔 `win`을 포함하는지 확인한다. Linux에서는 이 조건이 거짓이라 JUnit 4 `Assume`에서 건너뛰었다. 각 ID의 XML 메시지와 OS를 대조한 `skip_reasons`가 모두 `windows-required`였다. Windows 선별 통과분을 더하지 않는다.

위 명령은 서버를 새로 실행하지 않는다. **Phase 13을 기준으로 새 사본을 실행**할 때는 [서비스 자동 대조](services/README.md#새-실행과-기준-실행을-한-번에-대조)를 사용한다. 두 실행의 서버 격리·제거 기록(`isolated_repeat`), 각 실행의 전체 ID 확인(`full_inventory`), 클래스·사례·건너뜀 사유 일치(`paired_match`), 전건 통과(`both_complete`)를 구분한다. 위 보관분 중 Phase 12에는 제거 순서가 없어 격리 반복 판정의 근거로는 불충분하다.

## 1,957건을 한 실행 안에서 다시 판정하기 · Phase 13 13

**보관분 재판정 · HOLD.** Linux aarch64·JDK `1.8.0_504`의 서비스 대조군 두 사본을 아래와 같이 다시 읽었다. 각 실행에서 XML 180개에 메서드 614개, 사례 ID **1,957개**가 모두 있었다. 각각 **1,953 통과, 실패·오류·미실행 0, Windows 조건부 4 건너뜀**이었다. 제품·시험 클래스 1,411개와 사례별 결과가 일치했다. 두 Maven 종료 코드는 0이지만 `both_complete=false`여서 대조 도구는 **1**로 끝났다. 새 Maven 실행 결과가 아니다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.services.automation \
  build/phase10/services-ZxZABzWI --against build/phase12/13/services-hjvbx333
```

- `runs[].full_inventory`는 각 실행의 XML에서 얻은 고유 ID 수와 지문을 **따로** 확인한다. 아래 네 실행 대조의 `case_groups`에서 `declared=true`인 `ids`를 모아 정렬한 뒤 LF로 연결한 UTF-8의 SHA-256은 `3285d33bd3b318f789675287f337deecf92ff84d08029b720dd4e9562806169a`다. 매개변수 이름과 중첩 클래스도 포함한다. 다른 실행에서 누락분을 가져오거나 재시험 결과를 더하지 않는다.
- `windows_only_skips`는 Linux에서 건너뛴 ID가 [Windows 전용 네 건](windows/line43.md)과 정확히 같고 네 건 모두 JUnit 4의 `Assume` 조건 불충족 메시지가 있을 때만 참이다. 이는 통과 판정이 아니다. 별도 Windows 결과도 이 수치에 합산하지 않는다.
- Phase 10에는 서버 정리 기록이 없다. Phase 12에는 전후 서버 ID·격리 상태와 접두사 잔여 검사 기록이 있지만 제거 순서는 없다. Phase 13부터는 서버별 ID와 역순 제거까지 기록한다.

## 네 실행의 회귀와 보고 범위 · Phase 12 14

**2026-12-29 KST · 보류(HOLD).** [대조 도구](../../tools/method_inventory.py)로 Linux arm64·Temurin 8 `1.8.0_504`의 원본·보충본과 [서비스 대조군 두 번](services/README.md)의 보관 자료를 다시 읽었다. 네 실행 모두 기본 메서드 ID 614개가 같았다. **서비스 두 실행은 1,957개 사례의 ID와 결과가 모두 일치**했다. 각각 31개 프로젝트 성공·Maven 종료 0이지만 같은 네 사례를 건너뛰었다. [별도 Windows 실행](windows/line43.md)의 통과분을 더하지 않는다.

| 입력 | XML / 180 | 보고 메서드 / 614 | 보고 사례 / 1,957 | 통과 | 실패 | 오류 | 건너뜀 | 미보고 사례 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Git 원본 | 156 | 535 | 1,878 | 1,848 | 2 | 24 | 4 | 79 |
| validation 보충 | 174 | 588 | 1,931 | 1,901 | 2 | 24 | 4 | 26 |
| 서비스 1 | 180 | 614 | 1,957 | 1,953 | 0 | 0 | 4 | 0 |
| 서비스 2 | 180 | 614 | 1,957 | 1,953 | 0 | 0 | 4 | 0 |

보고에는 건너뜀도 포함한다. 원본의 미보고 XML 24개는 MVC 18개와 Excel 6개, 보충본의 6개는 모두 Excel이다. 아래 순서로 비교한 여섯 쌍에서 **기존 통과가 실패·오류·건너뜀으로 바뀌거나 기존 사례가 사라진 건은 0**이었다. 보충본에서 각 서비스 사본으로 갈 때 늘어난 통과 52건 중 26건은 처음 보고된 Excel이고, 나머지 26건은 기존 실패·오류가 통과한 것이다. 시험 입력과 서버 조건도 바뀌었으므로 제품 수정 효과로 단정하지 않는다.

| 원본 | 보충 | 서비스 1 | 서비스 2 | 같은 사례 ID 수 | 범위 |
| --- | --- | --- | --- | ---: | --- |
| 통과 | 통과 | 통과 | 통과 | 1,848 | 네 실행 공통 |
| 미보고 | 통과 | 통과 | 통과 | 53 | MVC |
| 미보고 | 미보고 | 통과 | 통과 | 26 | Excel |
| 실패 | 실패 | 통과 | 통과 | 2 | 파일 홈·Redis |
| 오류 | 오류 | 통과 | 통과 | 24 | Security 12, 외부 URL 1, Access·MongoDB·Cassandra 11 |
| 건너뜀 | 건너뜀 | 건너뜀 | 건너뜀 | 4 | `EgovFilesSecurityTest`의 Windows 조건부 사례 |

저장소 루트에서 **각 `results.json`이 있는 폴더**를 지정한다. Maven이나 서버를 다시 실행하지 않는다. 원본·보충본은 폴더 바로 아래의 `source43/`, `maven.log`, `maven.status`를, 서비스 대조군은 `input/source43/`와 `run/`의 로그·종료 코드를 사용한다. 보충본과 대조군은 `source43/` 옆의 `prepared.json`도 필요하다.

```bash
mise exec python@3.12.16 -- python -m tools.method_inventory \
  --original build/phase9/05/original --derived build/phase9/05/derived \
  --services build/phase10/services-GTnJkDkc --services-repeat build/phase10/services-ZxZABzWI \
  --output build/phase12/14/inventory.json
```

- **입력 확인:** XML의 `basedir`를 실행 위치와 대조한다. XML끼리 OS·아키텍처·Java 버전이 다르거나 보충한 validation 클래스 지문이 다르면 거부한다. 두 서비스 실행의 소스 폴더·로그 SHA-256·종료 시각 중 하나라도 같으면 재실행 근거로 쓰지 않는다. 시작한 프로젝트의 `clean` 기록과 로그·XML 합계를 확인하고 빌드·종료 코드·완료 여부·합계·프로젝트별 결과를 저장본과 대조한다.
- **누락과 중복:** `runs`의 `missing_xml`, `missing_methods`, `missing_cases`는 각각 보고서가 없는 클래스, 사례가 없는 메서드, 미보고 사례의 ID다. `case_groups`는 `모듈:선언클래스#사례명`을 네 결과의 조합별로 묶는다. 중첩 클래스와 매개변수 이름을 보존한다. 네 실행 모두 없는 기본 사례도 `absent`로 표시한다. 매개변수 사례명 1,344개를 확인할 XML이 하나도 없으면 분모를 추정하지 않고 거부한다. 초기화 오류 등 선언 밖의 기록은 `runner_cases`와 `declared=false`로 구분한다. 한 실행 안에서 메서드나 사례 ID가 중복되면 ID를, 사례 중복이면 두 결과도 출력하고 중단한다.
- **변화:** `comparisons`는 기본 사례만 센다. `added`·`lost`는 보고 시작·소실, `both_absent`는 양쪽 미보고다. 양쪽에 보고된 사례에서 `regressed`는 통과 → 미통과, `recovered`는 미통과 → 통과, `other_changes`는 미통과 간 결과 변경, `unchanged`는 같은 결과다.
- 위 자료에서는 JSON을 쓰고 **종료 1**이다. `0`은 네 실행 모두 완전 통과, `1`은 대조를 마쳤으나 한 실행 이상 미통과, `2`는 입력 오류다. 오류가 나면 기존 출력은 새 근거가 아니다.

## 기본 선택에서 빠지는 범위

[루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L958-L972)의 Surefire 3.5.2는 `**/*Test.java`만 포함하고 `**/Abstract*.java`, `**/*Suite.java`를 제외한다. `src/test/java`의 Java 395개, `src/test/resources`의 파일 283개를 확인했다. 루트·부모 POM 3개, Boot starter 3개, validation 1개에는 기본 대상이 없다.

| 구분 | 클래스 | 메서드 | 해석 |
| --- | ---: | ---: | --- |
| 기본 선택 | 180 | 614 | MVC의 18개 클래스·53개 메서드도 포함한다. 컴파일이 막히면 건너뜀 대신 미실행으로 남긴다. |
| 복수형 `*Tests.java` | 21 | 25 | Batch 19개와 `ServiceExceptionHandlerTests`, `PropertySourceAnnotationTests`. 포함 패턴 밖이다. |
| `Abstract*Test.java` | 2 | 9 | `AbstractPOIExcelViewSecurityTest` 3개, `AbstractServiceTest` 6개. 추상 클래스 여부와 무관하게 파일명으로 제외된다. `*Suite.java`는 없다. |
| 이름만 `*Test.java` | 3 | 0 | `EgovARIAErrorTest`, `EgovEnvCryptoAdminTest`, `EgovEnvCryptoUserTest`는 `main` 진입점만 있고 JUnit 시험이 아니다. |

`EgovSequenceIdGnrServiceTest`의 주석 처리된 세 메서드는 세지 않았다. `EgovFilesSecurityTest`에서 Windows를 요구하는 네 건, 압축·파일 저장 시험에서 Windows를 제외하거나 심볼릭 링크 지원을 요구하는 조건은 파일명 제외와 다르다. 실제 건너뜀은 해당 실행의 XML에서 확인한다.

## 서버와 파일 격리

**기존 서버가 보이는 환경에서 그대로 실행하지 않는다.** `-o`는 Maven의 의존성 요청만 막는다. [공식 시험 안내](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/README.md#L313-L327)와 시험 소스에 다음 연결이 있다.

| 모듈 | 확인할 입력과 영향 |
| --- | --- |
| `fdl.access` | `test-jdbc.properties`의 MySQL 루프백 3306, `EgovAccessConfigTest`의 Spring 설정과 권한 조회. 모듈 안의 모든 시험이 DB를 사용한다는 뜻은 아니다. |
| `psl.data.mongodb`, `psl.reactive.mongodb` | MongoDB 27017. `dropCollection`, `deleteAll`을 호출하므로 보존할 데이터가 없는 전용 인스턴스만 사용한다. |
| `psl.reactive.cassandra`, `psl.reactive.redis` | 각각 9042와 6379. 설정 로딩만이 아니라 샘플을 저장하고 `StepVerifier`로 결과를 확인한다. `psl.reactive.r2dbc`의 H2 시험과 구분한다. |
| `fdl.filehandling`, `fdl.xml` | `FilehandlingServiceTest.testIOUtils`는 `https://commons.apache.org/`를 열고 `CacheXMLTest`에는 로컬 64208 소켓과 예외 처리가 있다. 통과만으로 원격 서비스 정상 동작을 입증하지 못한다. |

아래는 **외부 및 로컬 서버로 나가는 연결을 차단**한 macOS 실행 예다. 서버가 필요하거나 외부 URL을 여는 시험은 실패할 수 있고, 차단 때문에 생긴 오류는 제품 결함으로 단정하지 않는다. 네트워크 차단을 제공할 수 없다면 네트워크를 끈 일회용 VM에서 실행한다. 시험이 만드는 파일·로그·DB와 캐시는 로컬 작업 폴더에만 두고 다른 실행의 `target`을 가져오지 않는다.

```bash
set -euo pipefail
export PATH="$(mise where python@3.12.16)/bin:$PATH"
export JAVA_HOME="$(python3 -m tools.jdks --home 8)"
export PATH="$JAVA_HOME/bin:$PATH"
mkdir -p build/phase9/05
run=$(mktemp -d "$PWD/build/phase9/05/original-XXXXXXXX")
src="$run/source43"; repo="$run/repo"
mkdir "$src" "$repo" "$run/home" "$run/tmp"
git -C build/phase5/runtime/objects.git archive 34c80d0f2c1dd6aaa491481e27a9961fa7222fb9 | tar -xf - -C "$src"
python3 -m tools.runtime43_tests --source "$src" --output "$run/inventory.json"
cp -R build/phase7/maven43/. "$repo/"
rsync -a --ignore-existing build/phase7/maven-control43/org/apache/maven/surefire/ "$repo/org/apache/maven/surefire/"
test ! -e "$repo/org/egovframe/rte/spring-modules-validation"
settings="$PWD/verification/web-sample/settings.xml"
status=0
(
  cd "$src"
  export HOME="$run/home" TMPDIR="$run/tmp"
  sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' \
    mvn -B -ntp -o -fae -Dstyle.color=never -s "$settings" -gs "$settings" \
    -Dmaven.repo.local="$repo" -Duser.home="$HOME" -Djava.io.tmpdir="$TMPDIR" clean test
) >"$run/maven.log" 2>&1 || status=$?
printf '%s\n' "$status" >"$run/maven.status"
python3 -m tools.runtime43_tests --source "$src" --kind original \
  --log "$run/maven.log" --exit-code "$status" --output "$run/results.json"
```

`maven43`에는 Surefire의 JUnit 4 제공자가 없어 대조군 캐시에서 `org/apache/maven/surefire/`만 보충한다. Maven 3.9.16 영문 배치 로그 전체와 실행 당시 절대 경로의 XML이 필요하다. 실행 폴더를 이동하기 전에 판정한다. `-q`, `-Dtest`, `-DskipTests`, `-Dmaven.test.skip=true`를 붙이지 않는다. `-fae`는 다른 독립 모듈까지 계속하되 Maven 실패를 숨기지 않는다.

## [검사기](../../tools/runtime43_tests.py) 결과 읽기

- 로그 없이 실행하면 목록만 생성한다. 기존 세 모드는 루트 POM, validation 외 모듈 POM 29개와 시험 Java 395개의 경로·SHA-256을 확인한다. 리소스는 위 수정안에 포함되는 Security 설정 XML의 원본 여부를 확인하고 나머지는 파일 수만 센다. 이 태그의 JUnit 4 선언 형식에 맞춘 목록이며 다른 릴리스의 일반 Java 분석기가 아니다.
- `original`은 validation 원본 파일을 대조하고 추가 클래스가 있으면 거부한다. `derived`는 **별도 트리**의 `src/main/resources`에 `FieldChecks.class`를 보충한 31개 프로젝트 실행이다. 클래스의 출처는 [조립·복원 도구](../../tools/recovery43.py)의 입력 기록으로 따로 확인한다. `control`은 `-pl '!Presentation/spring-modules-validation'`으로 해당 모듈을 제외한 30개 프로젝트다. 이때만 센터 JAR이 있는 별도 캐시를 쓴다. 서로 다른 실행의 합계를 더하지 않는다.
- 별도로 서버 관련 5개 모듈을 빼려면 원본에서 `-pl '!Foundation/org.egovframe.rte.fdl.access,!Persistence/org.egovframe.rte.psl.data.mongodb,!Persistence/org.egovframe.rte.psl.reactive.cassandra,!Persistence/org.egovframe.rte.psl.reactive.mongodb,!Persistence/org.egovframe.rte.psl.reactive.redis'`를 지정하고 검사기에는 `--exclude-services`를 붙인다. 모듈 전체가 빠지는 부분 실행이며 외부 URL 등의 격리는 여전히 필요하다.
- `build`와 `reactor`는 Maven의 상태다. `classification`은 `fieldchecks-compile`(기존 MVC 오류와 일치), `compile`·`testCompile`, `test-issues`(XML 실패·오류), `environment-signal`(의존성·접속 단서), `build-failure`와 미실행을 구분한다. `exceptions`의 `environment_signal`은 예외에 나타난 단서일 뿐 원인 확정이 아니다. `missing`은 XML에 없는 **메서드** 목록이다. 기존 세 모드는 매개변수 일부만 누락된 경우까지 보증하지 않는다.
- 종료 `0`은 목록 생성 또는 지정한 실행에서 시험 대상이 모두 통과한 경우다. `1`은 결과를 생성했지만 빌드 실패·시험 실패/오류·건너뜀·누락·서버 모듈 제외가 있는 경우다. `2`는 계획·순서·종료 코드, XML과 로그 합계, JDK·실행 경로 등 입력 불일치다. 이때 기존 출력은 새 결과가 아니다. 빈 XML이나 시험이 없는 프로젝트 성공을 시험 통과로 세지 않는다.
