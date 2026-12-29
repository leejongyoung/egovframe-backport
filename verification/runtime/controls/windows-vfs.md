# 4.3.2 · Windows VFS 경로와 인증 옵션

**2026-12-29 KST · 시험 사본만 변경 · HOLD.** [Windows 추가 진단 #52477356831 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 Maven 종료 1이다. [원장](../native/runs.csv)의 ZIP 해시와 리비전·집계를 대조했다. `FilehandlingServiceTest#testUserAuthentication`은 `FileSystemException`, 분류 `resolve`였다. [원본 474행](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/FilehandlingServiceTest.java#L465-L476)이 홈·스트림 시험 변경 뒤 **477행**이다. `createFile()` 전의 오류이며 인증 실패라는 근거는 없다. **Windows에서 URI 사본을 실행한 결과는 없다.**

## Linux arm64에서 확인한 차이

[Commons VFS 2.10.0 이름 해석과 JUnit 실행](windows-vfs.java)을 구분했다. `WindowsFileNameParser`로 공백이 있는 동일한 하위 경로를 C:와 D:에서 해석하면 `getPath()` 값은 같고 드라이브 절대 경로로 인식되지 않는다. `getURI()`는 두 루트를 구분하며 다시 해석해도 루트·경로·URI가 보존됐다. 실제 Windows 파일 시스템이나 당시 예외의 직접 원인을 재현한 것은 아니다.

[시험 변경](windows-vfs.patch)은 `resolveFile`의 첫 인수만 URI로 바꾸고 원래의 `opts`와 `createFile()`을 유지한다. 두 사본에 같은 단언을 넣고 각기 빈 작업 폴더에서 실제 `@Before`와 해당 한 메서드를 실행했다.

| 첫 인수 | VFS 루트·URI 일치와 실제 파일 생성 | 해석된 파일 시스템의 인증 객체 | JUnit 결과 |
| --- | --- | --- | --- |
| `file.getName().getPath()` | 확인 | `null` | 추가 단언 실패 |
| `file.getName().getURI()` | 확인 | 설정한 객체와 동일 | 통과 |

**Linux의 실패는 원래 시험에 없던 옵션 검사**에서 났다. Windows 진단의 경로 해석 오류와 다르다. 서버 접속이나 계정 검증을 시험하지 않는다. 다음 Windows 비교에서도 [기존 격리 조건](../native/windows.md)과 같은 시험 ID·옵션·생성 단언을 유지하고 경로 해석, 파일 생성, 인증 객체 보존을 구분한다. [Windows 조건부 4건](../windows/line43.md)의 통과와 합산하지 않는다.

## 오프라인 대조

저장소 루트에서 [실행기](windows_vfs.py)에 보관한 진단 ZIP을 넘긴다. `build/phase5/runtime/objects.git`, `build/phase9/05/original`의 파일 시험 XML과 `maven43`, [로컬 이미지](../container/README.md) `build/phase9/12/line43-arm64.iid`가 필요하다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.windows_vfs \
  --diagnostic "$DIAGNOSTIC_DIR/diagnostic-windows-line43-1.zip"
```

고정 커밋의 소스를 새 폴더에 풀고 해당 파일에만 기존 두 시험 변경과 대조용 변경을 적용한다. 각 사본은 별도의 `--pull=never --network=none` 컨테이너에서 읽기 전용 입력과 임시 공간을 사용한다. Maven 전체 실행이 아니다. `build/phase12/11/vfs-*/results.json`은 기존 `windows_diagnostic`과 새 `local`을 분리한다. 실행기 종료 **0**은 두 사본 모두 통과, **1**은 미통과 포함(이번 결과), **2**는 입력·준비 오류다. 개별 컨테이너 종료 3은 파일은 생성됐으나 인증 객체가 없었다는 뜻이다. 원시 로그와 사본은 로컬에만 둔다.
