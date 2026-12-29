# 16 · Beta-2 Batch 재시도 시험의 writer 정리

2026-12-29 KST · 비공개 · HOLD. [원래 시험](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/core/item/file/EgovSafeFlatFileItemWriterChunkRetryTest.java#L40-L74)과 기존 [finally 대조군](../windows-retry.patch)을 비교했다. [제품 writer](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Batch/org.egovframe.rte.bat.core/src/main/java/org/egovframe/rte/bat/core/item/file/EgovSafeFlatFileItemWriter.java)는 두 쪽 모두 변경하지 않았다.

## 이전 Windows 관측과 이번 Linux 실측

- Windows x64 **기존 기록**: [1차 대조군](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1)은 Batch 169/171, 재시도 시험에서 `JUnitException` → `IOException`이 남았다. [추가 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1)은 170/171로 해당 오류가 사라졌다. 다른 한 건은 [안내문 경로 문제](../windows-batch.md)다. Windows 핸들을 직접 측정하거나 이번에 Windows를 재실행하지 않았다.
- Linux arm64 · JDK 17 **이번 실행**: 관측 코드를 넣지 않은 JUnit 시험은 원본과 대조군 모두 1/1 통과했다. 따라서 `@TempDir` 정리 성공만으로 핸들 해제를 판단할 수 없다.

| 별도 관측 사본의 종료 경로 | 롤백 직후 임시 파일 | 종료 시 내용 | 원본 종료 후 핸들 | finally 종료 후 핸들 |
| --- | ---: | --- | --- | --- |
| 같은 청크 재시도·커밋 | 0 B | `LINE-1` + LF, 7 B | 열림 | 닫힘 |
| 7 B 한도에 8 B 쓰기 → `WriteFailedException` 전파 | 0 B | 0 B | 열림 | 닫힘 |

[관측기](Lifecycle.java)는 별도 사본의 롤백 직후 한 곳에 호출을 넣고 시험 메서드를 직접 실행한다. writer 참조를 유지하고 `retry.dat.egovtmp`를 가리키는 `/proc/self/fd` 항목이 롤백 직후 실제로 있는지, 메서드가 반환하거나 예외를 던진 뒤 남는지 확인한다. 원본은 관측 **후** 직접 닫는다. 두 쪽 모두 최종 파일이 없고 해제 후 임시 파일과 디렉터리를 삭제할 수 있어야 한다. `open` 성공 뒤의 시험 정리에 한정하며 제품 `afterStep`의 완료·실패 처리나 Windows 오류 원인의 확정은 아니다.

## 재실행

저장소 루트에서 일반 사용자로 로컬 Docker와 `patch`를 사용한다.

```sh
mise exec python@3.12.16 -- python -B -m verification.runtime.controls.batch-close.run
```

[실행기](run.py)는 `build/phase8/05/source51`의 Batch 입력 지문을 [기존 검사](../windows_batch.py)로 대조하고 해당 시험 XML의 `repo` 의존성과 JUnit Platform Launcher 1.12.2를 쓴다. `build/phase9/12/line51-arm64.iid`의 로컬 이미지에서 네트워크 없이 필요한 소스만 컴파일한다. `build/phase12/16` 아래 임시 사본과 컨테이너 임시 공간만 쓴다. 종료 0은 표의 대조 결과 일치, 1은 JVM 실행·단언 실패, 2는 입력·준비·컴파일 오류다.
