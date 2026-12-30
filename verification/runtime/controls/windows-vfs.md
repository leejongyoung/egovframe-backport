# 4.3.2 · Windows VFS 경로와 인증 옵션

**2026-12-29 KST · 시험 사본만 변경 · HOLD.** [Windows 추가 진단 #52477356831 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 Maven 종료 1이다. [원장](../native/runs.csv)의 ZIP 해시와 리비전·집계를 대조했다. `FilehandlingServiceTest#testUserAuthentication`은 `FileSystemException`, 분류 `resolve`였다. [원본 474행](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L465-L476)이 홈·스트림 시험 변경 뒤 **477행**이다. `createFile()` 전의 오류이며 인증 실패라는 근거는 없다. **Windows에서 URI 사본을 실행한 결과는 없다.**

## Phase 12 · Linux arm64에서 확인한 차이

Commons VFS 2.10.0 이름 해석과 JUnit 실행을 구분했다. `WindowsFileNameParser`로 공백이 있는 동일한 하위 경로를 C:와 D:에서 해석하면 `getPath()` 값은 같고 드라이브 절대 경로로 인식되지 않는다. `getURI()`는 두 루트를 구분하며 다시 해석해도 루트·경로·URI가 보존됐다. 실제 Windows 파일 시스템이나 당시 예외의 직접 원인을 재현한 것은 아니다.

당시 두 사본은 `resolveFile`의 첫 인수만 달랐다. 같은 단언을 넣고 각기 빈 작업 폴더에서 실제 `@Before`와 해당 한 메서드를 실행했다.

| 첫 인수 | VFS 루트·URI 일치와 실제 파일 생성 | 해석된 파일 시스템의 인증 객체 | JUnit 결과 |
| --- | --- | --- | --- |
| `file.getName().getPath()` | 확인 | `null` | 추가 단언 실패 |
| `file.getName().getURI()` | 확인 | 설정한 객체와 동일 | 통과 |

**Linux의 실패는 원래 시험에 없던 옵션 검사**에서 났다. Windows 진단의 경로 해석 오류와 다르다. 서버 접속이나 계정 검증을 시험하지 않는다. 다음 Windows 비교에서도 [기존 격리 조건](../native/windows.md)과 같은 시험 ID·옵션·생성 단언을 유지하고 경로 해석, 파일 생성, 인증 객체 보존을 구분한다. [Windows 조건부 4건](../windows/line43.md)의 통과와 합산하지 않는다.

## Phase 13 · 절대 경로와 파일 URI 분리

[시험 사본](windows-vfs.patch)에 [같은 검사](windows-vfs.java)를 넣고 `manager.resolveFile(input, opts)`의 `input`만 바꾼다. 원본 제품은 바꾸지 않는다.

| 구분 | 입력 | Windows 적합성 판단 기준 |
| --- | --- | --- |
| `path` | `file.getName().getPath()` | 드라이브가 빠진다. 이전 진단과 같은 인수이며 OS 절대 경로로 세지 않는다. |
| `absolute` | `new File("testfolder/file1.txt").getAbsolutePath()` | 드라이브가 있는 네이티브 경로. 파일을 찾아도 옵션 보존을 따로 확인한다. |
| `uri` | `file.getName().getURI()` | `file:`과 드라이브를 포함한다. 파일과 옵션을 모두 보존해야 통과다. |

Commons VFS 2.10.0의 [경로 처리 분기](https://github.com/apache/commons-vfs/blob/rel/commons-vfs-2.10.0/commons-vfs2/src/main/java/org/apache/commons/vfs2/impl/DefaultFileSystemManager.java#L773-L817)는 등록된 스킴이면 옵션을 공급자에게 넘긴다. 반면 [절대 경로의 로컬 조회](https://github.com/apache/commons-vfs/blob/rel/commons-vfs-2.10.0/commons-vfs2/src/main/java/org/apache/commons/vfs2/provider/local/DefaultLocalFileProvider.java#L80-L99)는 옵션을 `null`로 넘긴다. 따라서 **파일 URI가 검증 후보**다. Linux에서는 `path`와 `absolute`가 같은 문자열일 수 있다. C:·D:의 공백 포함 절대 경로와 URI를 [Windows 파서](https://github.com/apache/commons-vfs/blob/rel/commons-vfs-2.10.0/commons-vfs2/src/main/java/org/apache/commons/vfs2/provider/local/WindowsFileNameParser.java)로 대조해도 Windows 파일 생성 결과를 대신하지 않는다.

`stage`는 마지막으로 진입한 동작이다. `resolve` → `name`(루트·URI 일치, 생성 전 부재) → `create` → `identity` → `authenticator` 순서를 확인한다. 생성 뒤 `isFile()` 두 개만으로 통과시키지 않는다. [로컬 공급자가 돌려주는 실제 파일](https://github.com/apache/commons-vfs/blob/rel/commons-vfs-2.10.0/commons-vfs2/src/main/java/org/apache/commons/vfs2/provider/local/LocalFileSystem.java#L72-L89)과 목표 파일이 `Files.isSameFile`로 일치해야 `same_file_verified=true`다. 이후 인증 객체가 없거나(`created-without-authenticator`) 다른 객체면(`different-authenticator`) 미통과다.

## 오프라인 실행

저장소 루트에서 [실행기](windows_vfs.py)에 보관한 진단 ZIP을 넘긴다. `--receipt-only`는 원장과 ZIP 안의 개별 사례만 대조한다. 종료 **0**은 보관본 일치이며 과거 Maven 종료 **1**과 별개다. 개별 사례가 없는 집계 영수증만으로는 실패 위치를 복원하지 않는다.

```bash
zip="$DIAGNOSTIC_DIR/diagnostic-windows-line43-1.zip"
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_vfs --diagnostic "$zip" --receipt-only
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_vfs --diagnostic "$zip"
```

두 번째 명령은 `build/phase5/runtime/objects.git`, `build/phase9/05/original`의 파일 시험 XML과 `maven43`, [로컬 이미지](../container/README.md) `build/phase9/12/line43-arm64.iid`를 사용한다. 각 입력을 별도 Linux arm64 컨테이너(`--pull=never --network=none`)의 공백 경로에서 실행한다. 고정 원본에 기존 홈·스트림 변경을 적용한 뒤 위 한 메서드만 실행한다.

## Phase 14 · Windows 원본 진단과 신규 시험 구별

**신규 Windows 실행 0건 · URI 효과 미확인 · HOLD.** 위 ZIP은 `windows_diagnostic`에만 기록한다. `--receipt-only`와 Linux 실행 모두 `new_windows_runs=0`이다. Phase 13의 `build/phase13/12`는 Linux 사본의 기록이며 Windows 결과로 변환하지 않는다.

별도 승인을 받은 [Windows Server 2025 격리 환경](../native/windows.md)의 `line43` 작업에서만 아래 명령을 쓴다. 개인 PC에서 실행하지 않는다. [공통 준비 절차](../../../.github/workflows/native.yml)가 같은 작업의 `BASE`에 만든 `revision.json`, `runtime.tar`, `objects.git`, 검증된 Maven 3.9.16, 시험 공급자를 포함한 `work/repo`와 Temurin 8 x64가 필요하다. `$zip`은 **이전** 진단 ZIP의 로컬 경로다. 아래 명령은 호스팅 작업이나 다운로드를 시작하지 않는다.

```powershell
$mvnCmd = Join-Path $env:BASE 'maven\bin\mvn.cmd'
$repo = Join-Path $env:BASE 'work\repo'
python -B -m verification.runtime.controls.windows_vfs --diagnostic $zip --windows $mvnCmd $repo
```

1. 현재 작업의 실행 번호·시도·커밋과 리비전, 원본 아카이브 SHA-256과 Git 파일을 대조한다. 세 입력마다 `BASE` 아래 새 `work dir`에 풀고 별도 홈·임시 폴더와 오프라인 캐시 사본을 쓴다. 동적 WFP 차단 확인 후에만 `-o -pl Foundation/org.egovframe.rte.fdl.filehandling -am`으로 위 한 메서드를 실행한다.
2. 고정 C:·D: 예시 외에 JVM이 사용한 실제 드라이브 절대 경로와 URI를 다시 해석한다. 공백 경로, 드라이브 없는 `getPath()`, 루트·경로·URI 일치를 확인한 뒤에만 `windows` 표식을 남긴다. 이 표식은 파일 생성 성공이 아니다. 생성 전에는 링크까지 포함해 파일이 없어야 하며 생성 후에는 일반 파일과 `Files.isSameFile`을 확인한다.
3. Maven 버전·종료·빌드 결과와 단 하나의 Surefire XML에서 실행 JVM·모듈 경로·캐시·VFS 2.10.0 클래스 경로·시험 ID·표식을 대조한다. 실패는 대상 메서드의 예외 근거가 필요하고 인증 객체 누락·교체는 해당 JUnit 단언 실패여야 한다. `same_file_verified=true`라면 Maven 종료 후에도 그 모듈의 파일을 확인한다.

이전 `build/phase14/17/vfs-*/results.json`과 마찬가지로 과거 `windows_diagnostic`과 신규 `local` 또는 `windows_replay`를 구분한다. Windows 세 입력의 근거가 모두 갖춰지면 `new_windows_runs=3`이며 한 작업에서 실행한 선별 시험 세 건을 뜻한다. `windows_replay`에는 현재 리비전, 시험 파일·VFS JAR·각 XML과 로그의 SHA-256, JDK 버전, 단계와 결과를 남긴다. 원시 로그·XML·시험 사본은 전용 환경 밖으로 내보내지 않는다.

세 입력 모두 통과하면 **0**, 하나라도 미통과면 **1**, 준비 오류·표식 누락·종료 코드 불일치는 **2**다. 이전 `build/phase12/11`의 개별 컨테이너 종료 3은 당시의 인증 객체 누락 표시다. 새 판정에 합산하지 않는다.

## Phase 15 · 한글·공백·예약 문자 파일의 실제 왕복

위 [오프라인 명령](#오프라인-실행)을 그대로 쓴다. 새 결과는 `build/phase15/18/vfs-*/results.json`에 보관한다. **Windows 신규 실행 미확인 · HOLD.** Linux JUnit의 실제 시작 ID와 Windows Surefire XML에서 각각 `org.egovframe.rte.fdl.filehandling.FilehandlingServiceTest#testUserAuthentication` 한 건을 요구한다. 세 입력은 같은 메서드의 별도 실행이지 서로 다른 메서드가 아니다.

각 사본에서 기존 `resolve`에 들어가기 전에 원래 시험의 `testfolder`와 분리한 `roundtrip/한글 자료/원본 #50%.txt`를 새로 만든다. UTF-8로 `한글 원본` 한 줄을 쓰고 다음 네 표기로 **같은 파일**을 차례로 연다. 절대 경로의 `%`는 [VFS의 이스케이프 규칙](https://github.com/apache/commons-vfs/blob/rel/commons-vfs-2.10.0/commons-vfs2/src/main/java/org/apache/commons/vfs2/provider/UriParser.java)에 맞춰 한 번만 인코딩한다.

| 순서 | 열기 입력 |
| --- | --- |
| `native-file` | 상대 `java.io.File`을 `toFileObject`에 전달 |
| `absolute-name` | OS 구분자를 유지한 절대 경로, `%`는 `%25` |
| `vfs-uri` | 첫 표기에서 받은 VFS `getURI()` |
| `escaped-uri` | `File.toURI().toString()`의 한글과 `%20`·`%23`·`%25` |

각 단계에서 로컬 공급자의 실제 파일과 목표 파일을 `Files.isSameFile`·실제 경로로 대조한다. VFS로 이전 내용 전체와 파일 끝을 읽고 표기 이름을 한 줄 덧붙인 뒤 NIO로 다시 읽는다. 한글까지 이스케이프한 ASCII URI는 JDK에서 경로로 되돌려 같은 파일인지 확인한다. VFS에 ASCII URI를 전달한 시험은 아니다.

`runs.<입력>.files.roundtrip`은 네 표기가 모두 성공하고 실행 폴더·드라이브까지 포함한 URI와 최종 바이트가 맞아야 남는다. `files.created`와 `same_file_verified=true`는 **별도** `testfolder/file1.txt`가 원래 생성 단계에서 정확히 그 위치에 빈 파일로 생긴 경우다. 두 파일 모두 상대 경로·이스케이프 경로·크기·SHA-256을 기록한다. 따라서 왕복을 마쳐도 이후 `resolve`가 실패할 수 있고, 두 파일이 일치해도 인증 객체가 빠지면 여전히 종료 1이다. Windows에서는 Maven 종료 뒤 남은 파일도 대조한다. Windows 전용 명령은 다른 OS에서 종료 2이며 로컬 결과를 Windows 판정에 더하지 않는다.

### 2026-12-30 미착수 그룹 재실행

원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)의 `line43` Windows는 과거 원본과 같은 통과 1,812/1,846·오류 2·종료 1이다. 대조군 진단 실행 52731499380(커밋 `19374a7`)의 `line43` Windows도 과거 진단과 같은 통과 1,826/1,846·오류 1·종료 1이다. 원장 9행 추가(`build/phase16/stage2-zip/`). 판정 HOLD 그대로다.
