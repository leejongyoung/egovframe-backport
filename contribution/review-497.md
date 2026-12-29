# 실행환경 #497 — Surefire 탐색 복구와 출력 격리

**2026-12-29 11:24–11:26 KST 조회 · 유지관리자에게 답할 요청 없음.** [공식 #497](https://github.com/eGovFramework/egovframe-runtime/pull/497)은 열림·초안 아님입니다. 코드 충돌은 없지만(`MERGEABLE`) 리뷰가 필요하고 병합은 차단돼 있습니다(`REVIEW_REQUIRED`·`BLOCKED`). 공개 기록만 대조했으며 댓글이나 리뷰를 남기지 않았습니다.

- [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/reviews) 0건, [검토 요청](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/requested_reviewers) 0명·0팀, [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/comments) 0건입니다. GitHub GraphQL `reviewThreads`도 전체 0건·미해결 0건입니다. [일반 댓글 5건](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/497/comments)은 모두 작성자 `leejongyoung`의 설명입니다. 유지관리자의 승인·수정 요청·질문은 없습니다.
- `d2ff8957`의 [업스트림 검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d2ff8957d755939bca76f81c1028c21bfb0e9627/check-runs)와 [포크 검사](https://api.github.com/repos/leejongyoung/egovframe-runtime/commits/d2ff8957d755939bca76f81c1028c21bfb0e9627/check-runs)는 각각 0건입니다. [업스트림](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d2ff8957d755939bca76f81c1028c21bfb0e9627/status)·[포크](https://api.github.com/repos/leejongyoung/egovframe-runtime/commits/d2ff8957d755939bca76f81c1028c21bfb0e9627/status)의 커밋 상태도 각각 0건이라 집계값 `pending`은 실행 중이라는 뜻이 아닙니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)는 `contribution` 대상만 실행합니다. 검사 부재를 통과나 병합 차단 사유로 단정하지 않습니다.

## 작성자가 제기한 항목과 반영 여부

[기준 `eGovFramework:main` 89b47b26 → 제출 `leejongyoung:upstream-submit` d2ff8957](https://github.com/eGovFramework/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...d2ff8957d755939bca76f81c1028c21bfb0e9627): 앞선 커밋 6개, 뒤처진 커밋 0개입니다. [변경 10파일](https://github.com/eGovFramework/egovframe-runtime/pull/497/files)(+147/−265)은 루트 POM과 `src/test` 9파일뿐입니다. 제품 코드·Java 17 컴파일 기준·CI는 그대로입니다.

| 쟁점과 작성자 댓글(KST) | 제출본에서 확인한 내용 |
| --- | --- |
| [12/27 14:08 복수형 탐색·Excel 원본 보호](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8112537790) | **반영.** [Surefire](https://github.com/eGovFramework/egovframe-runtime/blob/d2ff8957d755939bca76f81c1028c21bfb0e9627/pom.xml#L1099-L1109)에 `*Test`와 함께 `*Tests`를 포함합니다(보고된 복구 27건: Batch 24·Property 3). Excel 4파일은 `@TempDir`에 쓰고, [나머지 1파일](https://github.com/eGovFramework/egovframe-runtime/blob/d2ff8957d755939bca76f81c1028c21bfb0e9627/Foundation/org.egovframe.rte.fdl.excel/src/test/java/org/egovframe/rte/fdl/excel/EgovExcelBatchUploadTest.java#L72-L78)은 행 수 확인 시 입력 스트림으로 읽습니다. |
| [12/27 22:01 `Abstract`로 시작하는 구체 클래스](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8120931475) | **반영.** `Abstract*` 이름 제외만 제거하고 `*Suite` 제외는 유지합니다. `AbstractXMLUtilityLifecycleTest` 3건·`AbstractServiceTest` 6건을 더해 총 36건 복구입니다. |
| [12/28 16:02 파티션 18행 대신 0행](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8142281605) → [16:29 별도 #516 안내](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8142905465) → [17:17 #497로 통합](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8144013977) | **수정 반영, 이슈는 열림.** [#516](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/516/files)과 [#497](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/files)의 Batch 4파일은 경로와 파일별 SHA가 같습니다. [두 Job 설정과 두 테스트](https://github.com/eGovFramework/egovframe-runtime/pull/497/commits/d2ff8957d755939bca76f81c1028c21bfb0e9627)는 실행별 출력 경로를 전달하고 Job 완료 뒤 새 Reader로 읽어 `finally`에서 닫습니다. [#516은 미병합 종료](https://github.com/eGovFramework/egovframe-runtime/pull/516#issuecomment-8144019590)됐고 #497 본문에 `Closes #515`가 있습니다. [#515](https://github.com/eGovFramework/egovframe-runtime/issues/515) 종료나 공식 반영을 뜻하지 않습니다. |

## 어느 코드로 검증했나

| 검증 대상 | 공개 기록에서 확인할 수 있는 범위 |
| --- | --- |
| [#497 단독 `d2ff8957`](https://github.com/eGovFramework/egovframe-runtime/pull/497) | 작성자 보고: macOS arm64 Temurin 17 기본 탐색으로 대상 5모듈 394건 통과. [17·21·25 단독 기록](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8120931475)은 파티션 수정 전 `c07a86e7`입니다. |
| [포크 파티션 검증 `27cec70a`](https://github.com/leejongyoung/egovframe-runtime/blob/27cec70aaa70fec7c4bfe9772f7944aa8f1614b4/.github/workflows/verify-partition-28.yml) | [1차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52245337868/attempts/1) macOS 21 취소, [2차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52245337868/attempts/2) Batch 9/9 성공. Windows 17·21·25에서 두 클래스 각각 단독·정순·역순 통과. #497 HEAD 자체의 CI는 아닙니다. |
| [포크 #32 통합 `f5c19c27`](https://github.com/leejongyoung/egovframe-runtime/issues/32) | 당시 #497 `d2ff8957` + #508 `82b46204`. [1차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/1) macOS 3건 취소, [2차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2) Ubuntu·macOS·Windows × Temurin 17·21·25 전부 성공(패키징 34개·테스트 30개 프로젝트, 외부 DB 4개 제외). 어느 PR의 단독 결과도 아니며 [#508](https://github.com/eGovFramework/egovframe-runtime/pull/508) HEAD는 이후 `c1b442d8`로 바뀌었습니다. |

### 포크에서만 진행 중인 보완

**고객별 누락·중복 검출은 #497에 미반영입니다.** 현재 [File](https://github.com/eGovFramework/egovframe-runtime/blob/d2ff8957d755939bca76f81c1028c21bfb0e9627/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/sample/example/test/EgovPartitionFileFunctionalTests.java#L79-L94)·[ToOneFile](https://github.com/eGovFramework/egovframe-runtime/blob/d2ff8957d755939bca76f81c1028c21bfb0e9627/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/sample/example/test/EgovPartitionFileToOneFileFunctionalTests.java#L79-L97)은 행 수와 정수 크레딧 합계를 비교합니다. [포크 #35](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8171095679)에 따르면 서로 다른 두 입력이 각각 6행·합계 210입니다. `(고객명, 금액)`별 출현 횟수를 비교하는 [포크 PR #36](https://github.com/leejongyoung/egovframe-runtime/pull/36)은 `work` 대상의 열린 제안이지 유지관리자의 요청이 아닙니다.

- [검증본 `7e3c6adf`](https://github.com/leejongyoung/egovframe-runtime/compare/d2ff8957d755939bca76f81c1028c21bfb0e9627...7e3c6adf85729ab3428e50e388eda46191b08545)과 [Excel 검증본 `fbda380a`](https://github.com/leejongyoung/egovframe-runtime/compare/d2ff8957d755939bca76f81c1028c21bfb0e9627...fbda380ae2aa851551710eda994daf363ccd7a63)는 모두 #497에 [#36의 테스트 3파일](https://api.github.com/repos/leejongyoung/egovframe-runtime/pulls/36/files)과 검증용 설정을 더했습니다.
- 11:26 KST 현재 [포크 1차 실행](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/attempts/1)은 전체 결론이 나오지 않았습니다. 시험 작업 중 [Ubuntu 25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893938)와 Windows [17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893961)·[21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893992)·[25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185894015)가 실패했습니다. [Windows 17 Excel 별도 실행](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52432328961) 성공으로 이 실패를 대체하거나 실패 원인을 #497로 단정할 수 없습니다.

## 재검증 및 답변 기준

1. **공식 요청 우선.** 새 수정 요청·미해결 대화와 양쪽 SHA, 검사를 먼저 확인합니다. 요청이 없다면 중복 설명을 올리지 않습니다. 포크 #35의 최종 결과와 실패한 작업의 기준 코드 대조는 별도로 확인합니다. SHA가 바뀌면 이전 통과 기록을 승계하지 않습니다.
2. **단독 검증 요청 시** #508이나 포크 #36을 섞지 않은 깨끗한 #497 소스 루트에서 Temurin 17로 다음을 실행합니다.

   ```sh
   batch=Batch/org.egovframe.rte.bat.core
   f=Foundation/org.egovframe.rte.fdl
   mvn -B -pl "$batch,$f.property,$f.excel,$f.xml,Integration/org.egovframe.rte.itl.integration" -am clean test
   ```

   `-Dtest` 없이 생성된 대상 모듈의 `target/surefire-reports/TEST-*.xml`에서 위 순서대로 195·29·65·10·95건과 복구 36건의 실제 실행을 확인합니다. 의존 모듈은 합산하지 않습니다. `$f.excel/testdata`의 35개 파일 경로와 SHA-256은 실행 전후 같아야 합니다.
3. **파티션 재현 요청 시** [#515 재현 명령](https://github.com/eGovFramework/egovframe-runtime/issues/515)을 두 클래스 각각과 두 클래스 동시 `alphabetical`·`reversealphabetical`로 매번 `clean test`합니다. 각 실행 직후 로그·XML에서 실제 순서와 `testUpdateCredit` 실행을 확인합니다. 두 테스트의 단언은 Job 완료·입출력 건수 일치·정수 크레딧 합계 일치입니다. 18행은 이 입력의 기대값이지 고정 단언이 아닙니다.
4. 유지관리자가 범위를 물을 때만 해당 대화에 답합니다. **답변안(미게시):** “기본 탐색으로 복구한 Batch 테스트가 선행 실행 없이도 18행을 읽도록 #515 수정을 #497에 포함했습니다. 단독 검증은 macOS Temurin 17의 5모듈 394건이며, 9개 환경 결과는 당시 #508을 함께 적용한 포크 검증입니다.”
