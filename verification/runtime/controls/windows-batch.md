# Beta-2 · Windows Batch 실패 1건과 오류 1건

**원본의 두 메서드와 원인 미확정 · HOLD.** [원본 실행 #52468091367, 시도 1](../../../contribution/phase10.md)의 `line51`에서 `org.egovframe.rte.bat.core`만 추렸다. 세 작업 모두 [태그 `617153f5`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1), x64·Temurin 17·Maven 3.9.16, 루트 `-o -fae clean test`, `stage=report`, 전체 Maven 종료 1이다.

| OS | Batch 리액터 | XML | 통과 / 사례 | 실패 / 오류 / 건너뜀 |
| --- | --- | ---: | ---: | ---: |
| Windows Server 2025 | FAILURE · test-issues | 48 | 169 / 171 | 1 / 1 / 0 |
| Ubuntu 24.04 | SUCCESS | 48 | 171 / 171 | 0 / 0 / 0 |
| macOS 15 Intel | SUCCESS | 48 | 171 / 171 | 0 / 0 / 0 |

원본의 `result.json`에는 사례명·예외·행이 없다. XML 수가 같아도 같은 메서드 집합임을 입증하지 못한다. Windows 전체의 건너뜀 8건은 Batch에 없고, 4.3.2의 [Batch 미실행](windows-data.md)과도 무관하다.

## 대조군의 두 사례

[대조군 #52474598740 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)에서도 169/171이었다. `EgovSafeFlatFileItemWriterChunkRetryTest`의 유일한 시험은 `JUnitException` → `IOException`이고 시험 클래스의 스택 행은 없다. [별도 정리 대조](windows-retry.patch)는 롤백·재시도·파일 내용 단언을 유지하고 종료 시 `finally`로 writer를 닫는다.

다른 한 건은 `DefaultItemGuidanceKeyTest.writerDelimitedFileGuidance` 105행의 `AssertionFailedError`다. [안내 예시](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/item/DefaultItemWriter.java#L148-L181)의 `file:./inputs/csvData.csv`를 URI가 아닌 `FileSystemResource(String)`으로 전달한다. [진단용 차이](windows-guidance.patch)는 `InvalidPathException`만 문자열로 바꾸지 않고 그대로 던진다. 제품 구현·예시와 단언을 변경하지 않는다.

[추가 진단 #52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 Batch 170/171, 실패 0·오류 1이었다. writer를 닫은 뒤 재시도 사례의 오류는 관측되지 않았다. 남은 `writerDelimitedFileGuidance`는 41행에서 `InvalidPathException`을 던졌고 `FileSystemResource`와 잘못된 콜론 표식이 모두 검출됐다. **안내문이 제시한 파일 URI와 파일 시스템 경로의 혼용**이 확인됐다. 운영 코드 변경 전에는 배치 안내 예시를 `./inputs/csvData.csv`처럼 일반 경로로 바꾸는 방안을 별도 검토하고 세 OS에서 원래 단언을 다시 실행해야 한다. 실패가 오류로 바뀐 것은 진단 방식의 차이이지 통과가 아니다.

## Phase 12 · 15 — 안내 예시만 바꾼 사본

**2026-12-29 KST · Linux arm64 격리 실행 · HOLD.** [대조기](batch-path/run.py)는 [기록한 해시](../native/runs.csv)로 위 Windows 추가 진단 ZIP을 확인하고, 그 안의 예외·행·표식과 아래 **새 Linux 결과**를 구분한다. `windows-guidance.patch`와 `windows-retry.patch` 모두 적용하지 않는다. 같은 Beta-2 소스에서 `DefaultItemWriter` 사본의 안내 문자열 한 곳만 바꾼다. [JUnit 실행기](batch-path/Guidance.java)는 원래 `DefaultItemGuidanceKeyTest` 전체를 다시 컴파일한 뒤 실행한다. 설정 누락 예외 확인 → 안내 키·값 추출 → 재설정 시 예외 없음이라는 105행까지의 단언을 유지했다.

| 안내문 값 | Linux 동일 메서드 통과 | Linux에서 정규화한 파일 대상이 `inputs/csvData.csv`인가 | Windows 드라이브 이외의 콜론 위치(0부터) |
| --- | ---: | --- | --- |
| `file:./inputs/csvData.csv` | 6/6 | 아니요 | 4 |
| `./inputs/csvData.csv` | 6/6 | 예 | 없음 |

**설정 통과만으로는 파일 대상이 맞는지 알 수 없다.** 별도로 실제 `FileSystemResource(String).getFile()`의 경로를 비교했다. Linux에서 `file:.`은 경로의 첫 요소로 남는다. 파일 생성·쓰기 시험은 아니다. 두 입력에서 `PureWindowsPath`가 식별한 드라이브 접두사를 제외하고 `:` 위치를 계산했다. 이는 [Windows 이름 규칙](https://learn.microsoft.com/windows/win32/fileio/naming-a-file#naming-conventions) 중 해당 조건만 보는 것으로, Windows JVM 재실행이나 전체 경로 검증이 아니다. **일반 경로 예시를 검토하되 Windows에서의 통과는 미확인**이다. 재시도 시험 결과와 합산하지 않는다.

당시는 `build/phase11/hosted-NO5kPZz7/52477356831`의 진단 ZIP, `build/phase8/05`의 `source51`·Surefire 클래스 경로·`repo`, `build/phase9/12/line51-arm64.iid`를 사용했다. 이전 Batch 클래스는 쓰지 않고 네트워크 없이 JDK 17로 실행한 뒤 `build/phase12/15` 아래 임시 사본을 정리했다.

## Phase 13 · 14 — 실제 쓰기와 Windows 재현 조건

**HOLD · Windows 신규 실행 없음.** 앞의 Phase 12 표는 당시의 경로 비교 기록이다. 현재 [대조기](batch-path/run.py)의 `--history-only`로 Windows x64의 원본·대조군·추가 진단 ZIP 3개를 [원장](../native/runs.csv)과 대조했다. 실행·시도·커밋, ZIP SHA-256, 프로젝트별 합계, 수정안과 사례가 있는 작업의 예외·행을 확인했다. `previous_windows`의 Batch 통과 수는 각각 169·169·170/171이다. 원본 `issues: null`은 사례명 미보존이며 오류가 없다는 뜻이 아니다. 이 모드의 `local`은 `null`이다.

**2026-12-30 BILLING 정정 후 재실행.** 원본 실행 52710166389(커밋 `b2c6606`)의 `line43` Windows는 과거 원본과 같은 통과 1,812/1,846·오류 2·종료 1이다. 대조군 진단 실행 52712635527(커밋 `60e0aec`)의 `line43` Windows도 과거 진단과 같은 통과 1,826/1,846·오류 1·종료 1이다. 근거 `build/phase16/16`·원장 행 추가. Batch 통과 수는 프로젝트 합계에 포함되어 있으므로 위 표의 169·169·170/171과 같은 방향이다. UNC 조건 시험은 별도 실행 대상이다.

저장소 루트에서 실행한다. `build/phase10/hosted-M3p5dBem/52468091367`과 `build/phase11/hosted-NO5kPZz7/{52474598740,52477356831}` 아래 각 `*-windows-line51-1.zip`이 필요하다. 실행 대조에는 앞서 적은 `build/phase8/05`의 자료도 **같은 상대 위치에 원본 바이트 그대로** 둔다. Linux 대조만 로컬 Docker Unix 소켓과 앞서 적은 기존 이미지가 필요하다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run --history-only
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run
```

Windows x64 격리 환경에서는 로컬 드라이브의 짧은 경로, JDK 17 x64 `JAVA_HOME`, Python 3.12.16을 준비하고 PowerShell에서 아래 명령을 쓴다. 다른 OS에서 Windows로 위장하거나 Docker로 대체하지 않는다.

```powershell
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run --native-windows
```

- `local`은 두 사본의 JUnit 결과와 별도 쓰기 검사를 구분한다. Windows 원문은 **105행 단언 실패 1건**과 나머지 5건 통과를 기대하며 파일을 열지 않는다. 일반 경로 사본은 6/6이어야 한다. Linux는 두 사본 모두 6/6이어도 원문이 `file:./inputs/csvData.csv`라는 다른 대상에 쓰여야 한다.
- `readback`은 새 격리 폴더에서 [실제 writer](batch-path/Guidance.java)에 직접 전달한 경로별로 `open → write → close` 뒤 독립적으로 정한 파일에서 `sample,17` 한 줄과 플랫폼 줄바꿈을 확인한 항목이다. `plain`은 `inputs/csvData.csv`, `backslash`는 Windows의 하위 폴더와 Linux의 역슬래시 포함 파일명, `space`는 한글·공백 경로다. 공백은 안내문 키 추출 정규식이 아닌 직접 설정을 시험한다.
- `path_matrix`는 일반 경로 사본에서만 수행한다. 드라이브 절대·상대 경로, UNC, 상위 경로는 파싱만 한다. 원문·`file:///C:/inputs/x.csv`·드라이브 뒤 추가 콜론은 설정 단계에서 Windows의 `InvalidPathException`과 위치를 확인한다. UNC 접근이나 외부 파일 쓰기는 없다.
- 임시 사본은 `build/phase13/14` 아래에 만들고 정리한다. Linux 쓰기는 각 컨테이너의 `/tmp`, Windows 쓰기는 사본별 임시 디렉터리에만 둔다. 종료 0은 **선택한 대조 조건 일치**(예상 실패 포함), 1은 시험·파일 대조 실패, 2는 플랫폼·입력·컴파일·실행 환경 오류다. Windows 전체 171건의 해결 근거가 아니다.

## Phase 14 · 18 — 경로별 읽기와 이식 가능한 대조

**Windows x64 신규 실행 미실시 · HOLD.** 이전 실행의 169·169·170/171은 그대로 둔다. [실행기](batch-path/run.py)는 Phase 13과 같은 ZIP 3개와 Beta-2 입력을 읽는다. 안내문 원문과 예시 한 곳만 바꾼 사본에서 각각 원래 6개 메서드를 대조한다. 과거 ZIP만 읽는 `--history-only`는 새 시험이 아니다.

| [JDK 17 대조](batch-path/Guidance.java) | Linux arm64 기대값 | Windows x64 기대값 |
| --- | --- | --- |
| 원문 `file:./inputs/csvData.csv` | 6/6, 의도와 다른 `file:.` 하위에 기록 | 5/6, 105행 단언 실패와 설정 시 `InvalidPathException` 위치 4, 쓰기 없음 |
| `./inputs/csvData.csv` 사본 | 6/6, 일반 경로·역슬래시·한글·공백·한글과 공백·URI 변환 6개 읽기 | 6/6, 같은 6종. 역슬래시는 파일명 일부가 아닌 폴더 구분자 |
| 절대 파일 URI 문자열과 `file:///C:/inputs/x.csv` | 상대 경로로 해석, 쓰지 않음 | 위치 4에서 거부, 쓰지 않음 |
| UNC | 역슬래시 포함 상대 경로로 파싱만 | 기본은 UNC 루트 확인만, 선택 시 같은 파일을 로컬 공유로 다시 읽음 |

`path_matrix`는 경로별 설정·파싱 결과다. 드라이브 절대·상대, 상위 경로, 추가 콜론도 비교한다. `readback`에는 실제 writer 종료 후 확인한 상대 대상과 원시 바이트의 16진수가 남는다. `sample,17` 한 줄과 Linux LF 또는 Windows CRLF가 정확히 일치해야 한다. `decoded-uri`는 한글·공백·`+`·문자 그대로의 `%20`이 있는 파일의 절대 URI를 `Path.of(uri)`로 한 번만 변환해 writer에 넘긴다. 제품이 URI를 자동 변환한다는 의미가 아니다.

## Phase 15 · 19 — 이름 변경 전후의 파일과 로컬 전용 UNC

**Windows 실측 대기 · HOLD.** [JDK 17 검사](batch-path/Guidance.java)는 writer를 닫은 뒤 일반 파일을 읽고, 같은 폴더에서 이름 끝에 `.renamed`를 붙여 이동한다. 이전 이름이 사라진 뒤 새 이름으로 다시 읽고, 삭제 후 두 이름이 모두 없는지 확인한다. `readback` 한 행은 이 순서 전체를 뜻한다. `target`과 `renamed`는 상대 경로이며 한글·공백·혼합 경로도 그대로 대조한다. `sha256`과 `renamed_sha256`은 두 번 읽은 바이트에서 각각 계산한다. [대조기](batch-path/run.py)는 두 값이 모두 예상 한 줄(줄바꿈 포함)의 SHA-256과 같고 `cleanup`이 `removed`일 때만 인정한다. 이전의 읽기 전용 기록은 이 조건을 충족하지 않는다.

```bash
# 저장소 루트에서, 새 결과 파일 사용. Linux arm64는 위의 로컬 Docker 조건을 따른다.
mkdir -p build/phase15/19
out=$(mktemp build/phase15/19/linux-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run > "$out"
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run --compare "$out"
```

Windows의 작업 경로와 JDK는 로컬 고정 드라이브에 둔다. 위 `--native-windows`만 지정하면 `unc_readback: not-run`이며 각 행의 `source`는 `local`이다. 별도 승인된 일회용 Windows x64 환경에서만, **이미 존재하는** `\\127.0.0.1\egov-batch`가 이 작업 전용 `build\phase15\19\readback` 로컬 폴더를 가리키며 해당 계정만 루프백으로 읽을 수 있을 때 아래 명령을 쓴다. 외부 공유·관리 공유·네트워크 격리 해제는 사용하지 않는다. 공유를 만들거나 접근 권한을 바꾸지 않는다.

`--loopback-unc`는 `한 글/data file.csv`를 로컬로 쓰고 닫은 뒤 이름 변경 **전과 후 모두** UNC 문자열을 `FileSystemResource`에 전달한다. 고정 공유 루트와 두 디렉터리·파일의 동일성(`Files.isSameFile`)을 확인하고 UNC로 직접 읽는다. `unc-loopback` 행의 `source`는 실제 읽은 경로의 `\\127.0.0.1\egov-batch\`여야 한다. 이름 변경과 삭제는 로컬에서만 하고 UNC에서도 이전 이름과 삭제 결과를 확인한다. **UNC 쓰기 검사가 아니다.** 공유가 없거나 대조에 실패하면 로컬 읽기로 대체하지 않는다.

```powershell
# PowerShell 7, 저장소 루트
$out = "build/phase15/19/windows-$([guid]::NewGuid()).json"
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run --native-windows --loopback-unc > $out
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-path.run --compare $out --require-unc
```

`--compare`는 어느 OS에서든 같은 ZIP·원장·원본 Batch 소스, Linux 결과라면 기존 이미지 ID 파일을 기준으로 저장한 JSON 한 개를 다시 대조한다. Java나 Docker를 실행하거나 기록의 실행 호스트를 인증하지 않는다. `--require-unc`는 파싱만 했거나 Linux에서 실행한 결과, 로컬 행을 UNC로 이름만 바꾼 결과를 거부한다. 종료 0은 선택한 대조 일치, 1은 시험·경로·내용·정리 불일치 또는 필수 UNC 읽기 미실행, 2는 잘못된 입력·환경이다. 전체 Batch 통과나 배포 승인과 구분한다.

## 같은 작업의 근거만 읽기

[진단기](windows_batch.py)는 시험이나 셸 명령을 실행하지 않는다. `Batch/org.egovframe.rte.bat.core`의 POM과 `src/` 270개 파일을 경로·SHA-256으로 고정하고 [Surefire 3.6.0의 기본 선택](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1097-L1108)에 해당하는 `*Test.java` 48개·`@Test` 171개의 클래스·메서드와 선언 행을 구한다. `*Tests.java` 표본이나 [#497](../../../contribution/review-497.md)의 선별 실행은 더하지 않는다.

```bash
# 저장소 루트. ① 실제 로그·XML이 함께 남은 별도 기준 실행
py="$(mise where python@3.12.16)/bin/python3"
run=build/phase8/05
"$py" -B -m verification.runtime.controls.windows_batch \
  --source "$run/source51" --log "$run/verify.log"

# ② 검증한 control-windows-line51-시도번호 ZIP 한 개의 압축 해제 경로
# artifact 바로 아래 revision.json과 work/{result,cases}.json이 있어야 한다.
"$py" -B -m verification.runtime.controls.windows_batch \
  --source build/phase7/source51 --artifact "$artifact"
```

- **① 로그·XML:** [기존 macOS arm64 실행](../line51.md)은 `clean verify`, Temurin 17.0.21.1, `ko_KR`·UTF-8·`Asia/Seoul`·LF다. Maven 로그와 XML 48개의 집계, 171개 메서드의 일대일 대응과 미통과를 확인한다. `core.item.file` 직속 7개 클래스 19건, `core.step` 3개 클래스 7건이 포함된다. 새 [Windows 격리 작업](../native/windows.md)에서 사본 정리 전이라면 **그 작업의** `--source "$BASE/src" --log "$BASE/work/test.log"`로 바꾼다. 다른 작업의 XML을 복사하지 않는다.
- **② 대조군 요약:** [호스팅 절차](../native/README.md)에서 같은 실행·시도·검증 커밋, ZIP 해시, WFP 바인드 거부와 종료를 먼저 확인한다. 진단기는 Windows X64·원본 커밋·루트 POM 해시, `beta-offline-io.patch` 하나의 LF 기준 해시, 보고 단계, Batch 집계와 `cases.json`의 미통과 식별자를 대조한다. `--source`는 여기서는 **소스만** 제공한다. 이 모드에서는 통과한 개별 메서드와 JVM 속성을 복원할 수 없다. 대조군에서도 1/1이 나와도 원본 두 건의 이름으로 소급하지 않는다.
- `issues`는 `case`, `status`(`failure`·`error`·`skipped`), `declaration`(시험 선언 행), `line`(같은 시험 클래스의 첫 스택 행), `type`, `cause`(허용된 마지막 원인 형식)다. `null`·빈 값은 미확인이다. 선언 행과 스택 행은 다를 수 있다. 종료 2는 입력 누락·불일치, 1은 전체 빌드 실패 또는 Batch 미통과, 0은 두 조건 모두 없음이다. 종료 0도 엄격 후보 통과가 아니다.

## 어떤 기록으로 원인을 구분할까

아래는 **실제 `case`가 일치할 때만** 적용할 대조 순서다. 두 결과가 한 원인이라고 가정하지 않는다. 원시 XML·로그·임시 경로는 작업 밖으로 내보내지 않는다.

1. **쓰기와 정리:** [EgovSafeFlatFileItemWriterChunkRetryTest](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/core/item/file/EgovSafeFlatFileItemWriterChunkRetryTest.java#L28-L75)는 LF를 명시해 `LINE-1` 한 줄의 한도를 7바이트로 두고 롤백 → 재기록 → `retry.dat.egovtmp` 한 줄을 확인한다. 49행에서 연 writer를 직접 닫지 않는다. 73행 내용 비교 실패와 메서드 종료 뒤 JUnit `@TempDir` 삭제 오류를 구분한다. 후자는 정리 스택과 `IOException` 계열 원인이 함께 있어야 열린 핸들을 점검할 근거가 된다. 다른 [완료·실패 경로](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/core/item/file/EgovSafeFlatFileItemWriter.java#L169-L192)는 `afterStep()`에서 먼저 닫고 이동·삭제한다. OS 기본 CRLF만으로 한도 초과나 파일 잠금을 확정할 수 없다.
2. **작업 상태:** `EgovIndexFileReaderWriterTest#testJobRun` 64행과 `EgovDeleteStepTest#testJobRun` 59행은 `COMPLETED` 확인이다. 이 행에서 실패하면 해당 작업의 첫 실패 Step과 예외를 먼저 찾는다. [인덱스 입력](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/core/item/file/EgovIndexFileReader.java#L230-L261)은 정렬된 5개에서 `-1`로 끝에서 두 번째 `csvData_NDX_20171101091012.csv`를 택한다. `FilenameUtils.concat` 뒤 클래스 경로 해석과 `target/test-outputs`의 `+1` 생성 단계를 분리한다. [삭제 작업](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/config/jobs/DelimitedToDelimitedJobDeleteStep.java#L122-L157)은 생성 → 변환 → `target/test-classes/META-INF/spring/delete/` 안의 입력 삭제 순이다. 원본 CSV를 지우지 않는다. 반대로 [EgovBatchExceptionTest 62행](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/exception/EgovBatchExceptionTest.java#L61-L62)은 `FAILED`를 요구한다. 실제 ①의 로그에 업무 예외가 있어도 이 시험의 XML은 통과였다. 로그 `ERROR` 개수를 Surefire 오류 수로 쓰지 않는다.
3. **셸·동시성:** `TaskletShellStepTest` 4건은 고정 `echo` 입력의 `FINISHED`를 본다. [Windows 분기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/core/step/ShellScriptSupport.java#L101-L124)의 프로세스 시작 예외와 양수 종료 코드를 구분한다. `ShellScriptSupportOsTest` 2건은 AIX·Linux 판별값만 바꿨다가 복원한다. `EgovResourceVariableConcurrencyTest`라면 10초 안의 `BLOCKED` 도달·종료와 맵 내용 검증을 나눈다. `EgovJdbcResourceLockTest`는 메모리 HSQLDB다. 실제 메서드가 다른 경우 해당 소스부터 다시 본다.

대조할 환경은 같은 시험 JVM의 JDK 패치·`en_US`·UTF-8·`Asia/Seoul`, 작업 디렉터리와 임시 드라이브, 파일·줄 구분자다. `os.name`을 바꾼 로컬 시험이나 네트워크 격리 해제, 재시도 성공으로 Windows 근거를 대신하지 않는다. 수정 여부는 해당 단계가 특정된 뒤 결정한다. 같은 격리·기본 선택에서 Batch 리액터 성공, 48개 XML의 동일한 171건과 실패·오류·건너뜀 0을 함께 확인하기 전에는 해결로 기록하지 않는다.

**2026-12-30 단계 2 호스팅 재실행.** 원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)와 대조군 진단 실행 52731499380(커밋 `19374a7`)이 완료됐다. 원본 `line51` Windows는 과거 원본과 같은 통과 2,816/2,827·종료 1이다. 대조군 진단도 과거와 같은 방향이다. 원장 9행 추가(`build/phase16/stage2-zip/`). UNC 조건 시험은 별도 실행 대상이다.
