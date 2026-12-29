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

Windows용은 **미실행**이다. 별도 승인을 받은 [Windows 2025 격리 환경](../native/windows.md) 전용이며 개인 PC에서는 실행하지 않는다. 전용 `BASE` 아래 짧은 경로의 저장소와 위 `objects.git`, Temurin 8 x64, Maven 3.9.16과 준비된 오프라인 캐시가 필요하다. 다음 명령 자체는 호스팅 작업을 만들지 않으며 기존 동적 WFP 차단을 통과해야만 각 새 사본에서 `-o -pl Foundation/org.egovframe.rte.fdl.filehandling -am`과 같은 한 메서드를 실행한다.

```powershell
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_vfs --diagnostic $zip --windows $mvnCmd $repo
```

`build/phase13/12/vfs-*/results.json`에 과거 `windows_diagnostic`과 신규 `local` 또는 `windows_replay`를 분리한다. 세 입력 모두 통과하면 **0**, 하나라도 미통과면 **1**, 준비 오류·표식 누락·종료 코드 불일치는 **2**다. 이전 `build/phase12/11`의 개별 컨테이너 종료 3은 당시의 인증 객체 누락 표시다. 새 판정에 합산하지 않는다. 원시 로그와 사본은 로컬에만 둔다.
