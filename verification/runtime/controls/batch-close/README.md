# 20 · Beta-2 Batch 파일 복구와 핸들 해제

2026-12-29 KST · 비공개 · HOLD. [원래 시험](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/core/item/file/EgovSafeFlatFileItemWriterChunkRetryTest.java#L40-L74)과 기존 [finally 대조군](../windows-retry.patch)을 비교했다. [제품 writer](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/core/item/file/EgovSafeFlatFileItemWriter.java)는 두 쪽 모두 변경하지 않았다.

## Windows 기록과 이전 Linux 대조 (Phase 12 · 16)

- Windows x64 **기존 기록**: [1차 대조군](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)은 Batch 169/171, 재시도 시험에서 `JUnitException` → `IOException`이 남았다. [추가 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 170/171로 해당 오류가 사라졌다. 다른 한 건은 [안내문 경로 문제](../windows-batch.md)다. Windows 핸들을 직접 측정하거나 이번에 Windows를 재실행하지 않았다.
- Linux arm64 · JDK 17 **이전 실행**: 관측 코드를 넣지 않은 JUnit 시험은 원본과 대조군 모두 1/1 통과했다. 따라서 `@TempDir` 정리 성공만으로 핸들 해제를 판단할 수 없다.

| 별도 관측 사본의 종료 경로 | 롤백 직후 임시 파일 | 종료 시 내용 | 원본 종료 후 핸들 | finally 종료 후 핸들 |
| --- | ---: | --- | --- | --- |
| 같은 청크 재시도·커밋 | 0 B | `LINE-1` + LF, 7 B | 열림 | 닫힘 |
| 7 B 한도에 8 B 쓰기 → `WriteFailedException` 전파 | 0 B | 0 B | 열림 | 닫힘 |

[관측기](Lifecycle.java)는 별도 사본의 롤백 직후 한 곳에 호출을 넣고 시험 메서드를 직접 실행한다. writer 참조를 유지하고 `retry.dat.egovtmp`를 가리키는 `/proc/self/fd` 항목이 롤백 직후 실제로 있는지, 메서드가 반환하거나 예외를 던진 뒤 남는지 확인한다. 원본은 관측 **후** 직접 닫는다. 두 쪽 모두 최종 파일이 없고 해제 후 임시 파일과 디렉터리를 삭제할 수 있어야 한다. `open` 성공 뒤의 시험 정리에 한정하며 제품 `afterStep`의 완료·실패 처리나 Windows 오류 원인의 확정은 아니다.

## 제품 writer 독립 대조 (Phase 13 · 15)

**청크 롤백은 파일 종료가 아니다.** [독립 JUnit 시험](StepLifecycleTest.java)은 재시도 시험이나 패치에 의존하지 않는다. `TransactionTemplate`과 `ResourcelessTransactionManager`로 실제 파일에 쓰고 제품 `afterStep`을 직접 호출한다. Step 전체를 기동하거나 Windows 동작을 모사하지 않는다. 다음은 Linux에서 확인하는 **기대값**이다.

| 경로 | `afterStep` 직전 임시 파일 (핸들 열림) | 호출 결과 (핸들 닫힘) |
| --- | --- | --- |
| 최초 커밋 → `COMPLETED` | `LINE-1` + LF, 7 B | 기존 `OLD` + LF를 7 B로 교체, 임시 파일 없음 |
| 롤백 → `FAILED` | 0 B | 기존 파일 유지, 임시 파일 없음 |
| 롤백 → 같은 청크 재시도 → `COMPLETED` | 0 B → 7 B | 중복 없이 한 줄만 교체, 임시 파일 없음 |
| 7 B 커밋 후 다음 트랜잭션에서 7 B 버퍼링·8 B 초과 → `WriteFailedException` → `FAILED` | 14 B 한도에서 두 번째 트랜잭션만 롤백, 7 B | 기존 파일 유지, 임시 파일 없음 |
| 커밋 후 목적지를 비어 있지 않은 디렉터리로 교체 → `COMPLETED` | 7 B | `ItemStreamException` 전파, 디렉터리 내용과 **임시 파일 7 B 잔류** |

파일명 변경·삭제를 해제로 오인하지 않도록 열 때의 파일 식별자(장치·inode)를 `/proc/self/fd` 각 항목과 대조한다. 별도 양성 대조에서 열린 파일을 이름 변경 후 삭제해도 닫기 전까지 검출돼야 한다. 시험 후 정리보다 먼저 판정한다.

Windows x64는 두 ZIP을 [원장](../../native/runs.csv)·패치 지문·미통과 목록과 재대조했다. 양쪽 모두 48 XML, 171건, 건너뜀 0이며 **Batch 전체는 실패**다. 추가 진단의 `retry_issue: null`은 재시도 시험이 미통과 목록에 없다는 뜻이다. 안내문 패치도 함께 달라져 Windows에서 단일 변경의 효과나 핸들 상태를 확정하지 않는다.

2026-12-30 재대조(`build/phase16/19/windows-history.json`, `--windows-history` 명령 그대로)에서 대조군 169/171·재시도 오류 유지, 추가 진단 170/171·오류 1·`retry_issue` 없음이 ZIP 해시와 함께 재확인됐다. 판정(HOLD) 변화 없음.

## Spring Batch가 관리하는 Step (Phase 14 · 19)

`StepBuilder`로 한 건씩 처리하는 Step을 실행한다. `ResourcelessJobRepository`를 사용하며 제품 writer를 별도 리스너로 등록하거나 시험이 직접 열고 닫지 않는다. 첫 항목을 읽을 때 임시 파일은 0 B, 두 번째 항목을 읽을 때 첫 커밋 `LINE-1` + LF는 7 B다. 두 시점 모두 같은 파일 핸들이 열려 있고 기존 산출물은 그대로여야 한다.

| 두 번째 항목 (UTF-8, LF 포함) | 기대 상태 · 쓰기 건수 · 롤백 횟수 | Step 반환 직후 기대값 |
| --- | --- | --- |
| `가나` (7 B) | `COMPLETED` · 2 · 0 | 같은 파일 식별자로 두 줄 14 B가 최종 경로에 남음 |
| `가나!` (8 B) | `FAILED` · 1 · 1, `WriteFailedException` | 첫 커밋도 게시하지 않음. 기존 `OLD` + LF 4 B 유지 |

두 경로 모두 JUnit 후처리 **전에** 임시 경로가 사라지고 해당 파일의 열린 핸들이 없어야 한다. 예상한 `FAILED`는 독립 시험 실패가 아니다.

## 두 건씩 쓰는 Step의 실패와 복구 (Phase 15 · 20)

`LINE-1`, `LINE-2`, `LINE-3`, `가나`를 순서대로 쓴다. 각 행은 UTF-8과 LF로 7 B다. 첫 청크 커밋 뒤와 다음 청크 롤백 직후(`afterChunkError`)에 임시 파일은 **첫 두 줄 14 B만** 담고 같은 핸들이 열려 있어야 한다. 최종 경로는 여전히 기존 `OLD` + LF다.

| 조건 | 기대값 |
| --- | --- |
| 한도 27 B, 두 번째 청크까지 합계 28 B | 제품 writer가 두 번째 청크 전체를 쓰기 전에 `WriteFailedException`. 2건 쓰기·1회 커밋·1회 롤백. 같은 경로에서 두 번 실패해도 매번 기존 파일 식별자와 4 B 원문 유지 |
| 실패 뒤 한도 28 B로 전체 재실행 | 기존 파일을 초기화하지 않고 새 writer로 첫 행부터 다시 처리. 롤백 없이 네 줄 28 B를 한 번씩 게시. `saveState=false`이므로 체크포인트 이어쓰기가 아님 |
| 한도 28 B, 제품 writer가 두 번째 청크를 버퍼에 쓴 **뒤** 시험용 위임 코드에서 한 번 `IOException` 발생 | Spring Batch `faultTolerant`가 같은 Step에서 한 번 롤백하고 두 번째 청크만 다시 씀. 시도 순서 1·2 → 3·4 → 3·4, 최종 쓰기 4건. 전체 재실행과 동일한 바이트·순서 |

모든 Step 반환 직후 임시 경로와 열린 핸들이 없어야 한다. Linux에서 독립 시험 10건, 원본 `EgovSafeFlatFileItemWriterTest` 5건, 원본·`finally` 재시도 시험 각 1건과 관측 사본 두 경로씩을 대조한다. `/proc/self/fd` 관측은 Linux 전용이다. 과거 Windows ZIP에는 이 두 건씩 쓰는 시험이 없으며 Windows 파일 잠금·UNC, Intel macOS, 프로세스 강제 종료 후 복구나 영속 DB 재시작은 판정하지 않는다. **HOLD 유지**.

## 재실행

저장소 루트에서 실행한다. 첫 명령은 보관 기록만 읽으며, 두 번째 명령은 Windows ZIP 없이 일반 사용자로 로컬 Docker와 `patch`를 사용한다.

```sh
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-close.run \
  --windows-history build/phase11/hosted-NO5kPZz7
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-close.run
```

[실행기](run.py)는 `build/phase8/05/source51`의 Batch 입력 지문을 [기존 검사](../windows_batch.py)로 대조하고 해당 시험 XML의 `repo` 의존성과 JUnit Platform Launcher 1.12.2를 쓴다. `build/phase9/12/line51-arm64.iid`의 로컬 이미지에서 네트워크 없이 필요한 소스만 컴파일한다. `build/phase15/20` 아래 임시 사본과 컨테이너 임시 공간만 쓴다. 종료 0은 선택한 대조 결과 일치, 1은 JVM 실행·단언 실패, 2는 입력·준비·컴파일 오류다.

### 2026-12-30 미착수 그룹 재실행

원본 실행 52731384594(커밋 `d97a3d0`, 빈 커밋 push)의 `line51` Windows는 과거 원본과 같은 통과 2,816/2,827·종료 1이다. 대조군 진단 실행 52731499380(커밋 `19374a7`)의 `line51` Windows도 과거 진단과 같은 방향이다. 원장 9행 추가(`build/phase16/stage2-zip/`). 핸들 해제는 기존 단언을 유지한 채 재실행 대상이다.
