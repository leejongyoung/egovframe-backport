# 실행환경 #497 — Surefire 탐색 복구와 출력 격리

**2026-12-30 01:18–01:19 KST · 리뷰 대기 유지(HOLD).** [공식 #497](https://github.com/eGovFramework/egovframe-runtime/pull/497)은 열림·초안 아님·미병합입니다. 충돌은 없지만(`MERGEABLE`) 리뷰가 필요하고 병합은 차단돼 있습니다(`REVIEW_REQUIRED`·`BLOCKED`). 새 요청이 없어 추가 댓글·수정 커밋·별도 PR을 보류합니다. 새 리뷰가 오면 먼저 대상 SHA와 미해결 대화를 확인하고, 파티션 관련 요청은 #497에서 다룹니다.

**12월 29일 22:49–22:51 KST 대비 변경 없음.** 기준·제출·임시 병합 SHA와 리뷰·공식 검사 수가 그대로입니다. [일반 댓글 6건](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/497/comments?per_page=100)과 [타임라인 35건](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/497/timeline?per_page=100)의 응답도 저장본과 일치합니다. 마지막은 [12월 29일 12:28:11 작성자 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8172997817)로, [PR 최종 갱신 시각](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497)과 같습니다.

이번에는 공개 메타데이터만 조회했습니다. [포크 단독 검증본 6차 작업 목록](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52429728319/attempts/6/jobs?per_page=60&page=1)에서 55개 중 Windows 시험 3개만 실패해 시험 작업은 **6/9 성공**입니다. 복구한 36건의 **9/9 환경 통과**는 이전 XML 대조 결과입니다. 공식 빌드 결과는 미확인입니다.

[공식 `refs/pull/497/head`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/497/head)와 [작성자 포크의 제출 브랜치](https://api.github.com/repos/leejongyoung/egovframe-runtime/git/ref/heads/upstream-submit)는 `2d30f4c4`, [공식 `refs/pull/497/merge`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/497/merge)는 `93f20375`로 이전과 같습니다. [두 PR의 상태 대조](#두-pr의-조회-기록-대조)와 [포크 작업 대조](ci-508.md#포크-작업의-오프라인-대조)는 저장한 GitHub 응답만 읽습니다. 공개 제출본을 실행하거나 검사를 재요청하지 않았습니다.

## 공식 PR과 포크에서 달라진 점

- **기준은 그대로입니다.** 공식·포크 `main`과 [공통 조상](https://api.github.com/repos/eGovFramework/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...2d30f4c4f0c25d47692ab67bdeb7c59f59021111)은 모두 [`89b47b26`](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31)입니다. [공식 `main` 대비 `leejongyoung:upstream-submit`](https://github.com/eGovFramework/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...2d30f4c4f0c25d47692ab67bdeb7c59f59021111)은 앞선 커밋 7개·뒤처진 커밋 0개, 루트 POM과 Batch·Excel 테스트 각 5파일(총 11파일, +179/−405)만 다릅니다. 제품 코드·Java 17 컴파일 기준·CI는 그대로입니다. GitHub의 `canBeRebased=false`는 기준에서 뒤처졌다는 뜻이 아닙니다.
- **리뷰 대기입니다.** [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/reviews) 0건, [검토 요청](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/requested_reviewers) 0명·0팀, [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/comments) 0건, GraphQL `reviewThreads` 전체 0건·미해결 0건입니다. [일반 댓글 6건](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/497/comments)은 모두 작성자 `leejongyoung`의 설명입니다. 승인·수정 요청·질문은 없습니다.
- **공식 검사는 확인되지 않았습니다.** 검사 묶음(`check-suites`)도 [제출 HEAD](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/check-suites)와 [임시 병합](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/93f203757517578de375ee72eae4966074b2946e/check-suites) 모두 0건이며 제출 커밋의 GraphQL `statusCheckRollup`은 `null`입니다. [공식 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)는 `contribution` 푸시와 해당 브랜치 대상 PR에만 설정돼 있습니다. 이 PR의 대상은 `main`입니다. 아래 커밋 상태의 집계값 `pending`은 등록된 상태가 0건이므로 실행 중이라는 근거가 아닙니다. 검사 부재를 통과나 병합 차단 사유로 단정하지 않습니다.

| 조회 대상 | Actions 실행 | 검사 | 커밋 상태 |
| --- | ---: | ---: | ---: |
| 공식 저장소 · 제출 HEAD | [0](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=2d30f4c4f0c25d47692ab67bdeb7c59f59021111) | [0](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/check-runs) | [0](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/status) |
| 공식 저장소 · 임시 병합 커밋 | [0](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=93f203757517578de375ee72eae4966074b2946e) | [0](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/93f203757517578de375ee72eae4966074b2946e/check-runs) | [0](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/93f203757517578de375ee72eae4966074b2946e/status) |
| 포크 · 제출 HEAD | [0](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs?head_sha=2d30f4c4f0c25d47692ab67bdeb7c59f59021111) | [0](https://api.github.com/repos/leejongyoung/egovframe-runtime/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/check-runs) | [0](https://api.github.com/repos/leejongyoung/egovframe-runtime/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/status) |

GitHub가 계산한 [임시 병합 커밋 `93f20375`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/93f203757517578de375ee72eae4966074b2946e)의 부모는 `89b47b26`과 `2d30f4c4`입니다. [제출본](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111)과 Git 트리(`d06fc429`)가 같지만 실제 병합된 것은 아닙니다.

| 작성자 설명(KST) | 현재 제출본에서 확인할 내용 |
| --- | --- |
| [12/27 14:08 복수형·Excel](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8112537790) → [22:01 구체 클래스](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8120931475) | [Surefire](https://github.com/eGovFramework/egovframe-runtime/blob/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/pom.xml#L1099-L1109)는 `*Test`와 `*Tests`를 포함하고 `Abstract*` 이름 제외를 없애되 `*Suite` 제외를 유지합니다. Batch 24건·Property 3건과 `AbstractXMLUtilityLifecycleTest` 3건·`AbstractServiceTest` 6건을 복구합니다. Excel 출력은 `@TempDir`로 분리하고 [행 수 확인](https://github.com/eGovFramework/egovframe-runtime/blob/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/Foundation/org.egovframe.rte.fdl.excel/src/test/java/org/egovframe/rte/fdl/excel/EgovExcelBatchUploadTest.java#L72-L78)은 입력 스트림으로 합니다. |
| [12/28 16:02 파티션 18행 대신 0행](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8142281605) → [16:29 별도 #516](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8142905465) → [17:17 통합](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8144013977) | [`d2ff8957`](https://github.com/eGovFramework/egovframe-runtime/pull/497/commits/d2ff8957d755939bca76f81c1028c21bfb0e9627)부터 두 Job에 실행별 출력 경로를 전달하고 완료 뒤 해당 경로를 읽습니다. [#516은 미병합 종료](https://github.com/eGovFramework/egovframe-runtime/pull/516#issuecomment-8144019590)됐습니다. #497 본문에 `Closes #515`가 있지만 [#515](https://github.com/eGovFramework/egovframe-runtime/issues/515)는 열려 있습니다. |
| [12/29 12:28 고객별 누락·중복](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8172997817) | [이전 HEAD 이후 변경](https://github.com/eGovFramework/egovframe-runtime/compare/d2ff8957d755939bca76f81c1028c21bfb0e9627...2d30f4c4f0c25d47692ab67bdeb7c59f59021111)은 두 테스트와 `PartitionCredit`입니다. 세 파일의 Git blob은 [포크 #36 `44b49755`](https://github.com/leejongyoung/egovframe-runtime/commit/44b49755e2288b3df238c0001355b3406d4109ee)와 같습니다. [#36](https://github.com/leejongyoung/egovframe-runtime/pull/36)은 포크 [`work`에 병합](https://github.com/leejongyoung/egovframe-runtime/commit/c6ce9dfcb976cc794c086f4bc4525b9e2bfe8018)됐고 [검증 이슈 #35](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8173002420)는 열려 있습니다. 공식 병합과는 별개입니다. |

[File](https://github.com/eGovFramework/egovframe-runtime/blob/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/sample/example/test/EgovPartitionFileFunctionalTests.java#L59-L68)·[ToOneFile](https://github.com/eGovFramework/egovframe-runtime/blob/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/sample/example/test/EgovPartitionFileToOneFileFunctionalTests.java#L60-L69)은 빈 입력을 거부하고 Job이 `COMPLETED`이면 새 Reader로 출력을 읽습니다. [`PartitionCredit.countRows`](https://github.com/eGovFramework/egovframe-runtime/blob/2d30f4c4f0c25d47692ab67bdeb7c59f59021111/Batch/org.egovframe.rte.bat.core/src/test/java/org/egovframe/rte/bat/sample/example/test/PartitionCredit.java#L11-L28)는 금액 끝의 불필요한 0을 제거하고 `(고객명, 금액)`별 횟수를 세며 `finally`에서 Reader를 닫습니다. **순서는 달라도 되지만 중복 횟수는 같아야 합니다.** [작성자의 macOS Temurin 17 대조](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8171174769)에서 정상 출력은 단독·정순·역순 통과했습니다. [각각 6행·합계 210인 두 파티션](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8171095679) 중 하나로 다른 출력을 대체하면 기존 두 테스트는 잘못 통과했고 이번 두 테스트는 불일치를 검출했습니다.

## 단독 검증과 Windows 동시 적용 대조

포크의 [`work` 실행 `c6ce9dfc`](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52441207296)은 PR 현황·제출 커밋·파일을 확인한 작업입니다. 1차에 성공했지만 테스트를 다시 실행하지는 않았습니다. [단독 검증 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52429728319)의 1–6차는 모두 `7e3c6adf`이며 [2차만 취소](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52429728319/attempts/2), 나머지 5회는 실패입니다. 아래 시험 집계는 6차에 표시된 작업만 셉니다.

포크의 [전체 검증본 `7e3c6adf`](https://github.com/leejongyoung/egovframe-runtime/compare/2d30f4c4f0c25d47692ab67bdeb7c59f59021111...7e3c6adf85729ab3428e50e388eda46191b08545)과 [Excel 검증본 `fbda380a`](https://github.com/leejongyoung/egovframe-runtime/compare/2d30f4c4f0c25d47692ab67bdeb7c59f59021111...fbda380ae2aa851551710eda994daf363ccd7a63)는 각각 제출 HEAD에 워크플로와 Maven 설정만 추가했습니다. 아래에서 **단독**은 #508을 섞지 않았다는 뜻입니다.

- [단독 6차 최종 집계](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/attempts/6)는 **실패**입니다. [패키징](https://github.com/leejongyoung/egovframe-runtime/blob/7e3c6adf85729ab3428e50e388eda46191b08545/.github/workflows/verify-matrix-27.yml#L83-L108) 45/45(3 OS × JDK 17·21·25 × 5 배포판)는 테스트를 생략한 결과입니다. [1차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/attempts/1) 성공 42개에 취소 후 같은 SHA에서 성공한 macOS [Semeru 17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162204548796)·[Corretto 25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162205974144)·[Temurin 21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162216336684)을 한 번씩만 셌습니다. [CodeQL](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893489) 성공과 Temurin 테스트 6/9를 구분합니다.
- [외부 DB 관련 4모듈을 제외한 실행](https://github.com/leejongyoung/egovframe-runtime/blob/7e3c6adf85729ab3428e50e388eda46191b08545/.github/workflows/verify-matrix-27.yml#L7-L62)의 공개 Surefire XML을 대조했습니다. 아래 수치는 **환경별**이며 총건수에 제외·실패·오류가 포함됩니다. [Ubuntu 25 첫 실행](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893938)은 의존성 수신 중 HTTP 502로 중단돼 [재실행](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162202588341)만 집계했습니다.

| 대상 · Temurin | XML 클래스 수 | 총건수 | 통과 / 제외 / 실패 / 오류 |
| --- | ---: | ---: | ---: |
| [단독 Ubuntu·macOS 17·21·25](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8172779143) | 401 | 3,140 | 3,135 / 5 / 0 / 0 |
| 단독 Windows [21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893992)·[25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185894015) | 401 | 3,140 | 3,130 / 8 / 1 / 1 |
| 단독 [Windows 17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/job/162185893961) **부분 실행** | 307 | 2,441 | 2,438 / 0 / 2 / 1 |
| [#497 + #508 Windows 17·21·25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145/attempts/1) | 401 | 3,140 | 3,132 / 8 / 0 / 0 |

**Windows에서 새 실패가 생겼나?** [같은 러너·JDK·명령으로 실행한 공식 `main`](https://github.com/leejongyoung/egovframe-runtime/blob/7e3c6adf85729ab3428e50e388eda46191b08545/.github/workflows/verify-matrix-27.yml#L63-L82) 대비 17은 280 → 307클래스, 21·25는 각각 374 → 401클래스입니다. 기존 클래스 누락 없이 27클래스가 추가됐고, 복구한 36건은 단독 9개 환경 모두 통과했습니다. [실패 내역 대조](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8171962573)에서 양쪽에 `DefaultItemGuidanceKeyTest.writerDelimitedFileGuidance`와 `EgovSafeFlatFileItemWriterChunkRetryTest.testRetriedChunkAfterRollbackIsNotRejectedWhenActualFileSizeIsWithinLimit` 문제가 있었습니다. 17은 양쪽 모두 `EgovBatchExceptionWrappedExceptionTest.messageIsResolvedFromMessageKey` 실패와 `fdl.string`의 `testCompile` 오류(`Input length = 1`)까지 있어 후속 모듈 전체를 비교할 수 없습니다.

**Excel은 실행됐나?** Windows 17은 기본 실행에 Excel XML이 없어 [선행 의존성 설치 후 모듈만 실행](https://github.com/leejongyoung/egovframe-runtime/blob/fbda380ae2aa851551710eda994daf363ccd7a63/.github/workflows/verify-partition-28.yml#L45-L48)한 [별도 결과](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52432328961/job/162194712424)를 사용했습니다. 이 결과와 단독 나머지 8개 환경 모두 Excel XML 15개·65건 통과, 원본 35파일의 경로·SHA-256 목록은 전후 일치했습니다. 부분 실행 합계에 별도 65건을 더하지 않습니다.

**동시 적용 결과는 어디까지인가?** [별도 `490580de`](https://github.com/leejongyoung/egovframe-runtime/commit/490580deedc684a4d43c3cafcd7de8aa2aa75aaa)는 [#508 `c1b442d8`](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e)까지 적용한 [Windows 3개 환경](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8172984293)만 확인했습니다. [과거 9개 환경 통합 성공](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2)은 `d2ff8957` + `82b46204`로 두 PR 모두 이전 버전입니다. 어느 쪽도 현 #497 단독 Windows 통과를 뜻하지 않습니다.

## 다음 검토와 답변 기준

1. **답변 직전** [PR 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497)에서 열림 여부, 기준·제출·임시 병합 SHA를 다시 읽고 위 리뷰·대화·검사를 조회합니다. 종료됐다면 병합 여부와 #515 상태만 확인합니다. 열려 있다면 새 질문·수정 요청의 대상 커밋과 미해결 여부를 먼저 확인합니다. 이미 반영한 사항은 해당 대화에 커밋 링크로 답하고, 기준 또는 HEAD가 바뀌면 [변경 파일](https://github.com/eGovFramework/egovframe-runtime/pull/497/files)과 실패 목록을 다시 대조합니다. 이전 결과를 새 SHA에 승계하지 않습니다.
2. **탐색 범위 질문**에는 먼저 위 XML 대조 결과로 답합니다. 아래 두 명령 묶음은 별도 승인 후 격리된 환경에서 재현할 때만 쓰는 안입니다. #508 없이 깨끗한 제출본에서 JDK 17·21·25별로 `-Dtest` 없이 대상 모듈의 `target/surefire-reports/TEST-*.xml`만 세고 `-am`으로 추가된 의존 모듈은 제외합니다. [이전 탐색 검증](https://github.com/leejongyoung/egovframe-runtime/pull/18#issuecomment-8120916818)의 모듈별 195·29·65·10·95건(총 394건)은 비교 기준이지 현 제출본의 모든 OS에서 394건이 통과했다는 뜻은 아닙니다. `main` 대비 기존 클래스 누락, 추가 27클래스·36건의 실패·오류·건너뜀, Excel 원본 35파일의 경로·SHA-256 변경이 각각 0인지 확인합니다.

   ```sh
   batch=Batch/org.egovframe.rte.bat.core
   f=Foundation/org.egovframe.rte.fdl
   mvn -B -pl "$batch,$f.property,$f.excel,$f.xml,Integration/org.egovframe.rte.itl.integration" -am clean test
   ```

3. **파티션 회귀 제보**에는 [#515 재현 명령](https://github.com/eGovFramework/egovframe-runtime/issues/515)을 단독 두 번과 양방향 순서로 나눕니다. 현재 제출본에서 이 네 실행을 모두 통과했다는 작성자 기록은 macOS Temurin 17입니다. [이전 Windows 순서 검증](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52245337868)을 현 HEAD의 순서별 결과로 대신하지 않습니다.

   ```sh
   a=EgovPartitionFileFunctionalTests
   b=EgovPartitionFileToOneFileFunctionalTests
   partition() {
     mvn -B -pl Batch/org.egovframe.rte.bat.core -am \
       -Dsurefire.failIfNoSpecifiedTests=false "$@" clean test
   }
   partition "-Dtest=$a"
   partition "-Dtest=$b"
   partition "-Dtest=$a,$b" -Dsurefire.runOrder=alphabetical
   partition "-Dtest=$a,$b" -Dsurefire.runOrder=reversealphabetical
   ```

   다음 `clean` 전에 매번 로그의 실제 순서와 Batch XML에서 `testUpdateCredit` 실행을 확인합니다. 지정한 클래스마다 1건 통과여야 합니다. 의존 모듈 때문에 지정 테스트가 없어도 빌드가 성공할 수 있으므로 XML이 없으면 미확인입니다. 18행은 예제의 기대값이지 고정 단언이 아닙니다. 두 테스트 모두 출력 파일 전체에서 고객명·금액별 횟수를 비교하므로 **어느 파일에 기록됐는지나 최종 파일 수까지 보장하지는 않습니다**.
4. **Windows 실패 문의**에는 같은 러너·JDK의 `baseline-17/21/25`와 `windows-latest-17/21/25`를 버전별로 짝지어 실패 메서드·예외 종류·메시지·미실행 모듈부터 비교합니다. 총건수는 17에서 2,405 → 2,441(부분), 21·25에서 각각 3,104 → 3,140입니다. 새 실패나 기존 XML 누락은 #497에서 원인을 좁히고, 공통 호환성 문제는 [#508 검토](review-508.md)와 구분합니다. **#497 단독 Windows 전체 성공은 미확인**이며 17의 미실행 모듈은 선행 컴파일 문제를 해소한 뒤 별도로 확인해야 합니다.

[단독 실행 산출물 13개](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52429728319/artifacts)는 2027-01-05 11:05–11:42 KST에 순차 만료 예정입니다. 같은 이름의 `ubuntu-latest-25` 중 첫 실행 `18106033808`이 아닌 재실행 `18108686602`를 사용합니다. 만료 뒤 원본 확인이 필요하면 같은 SHA·환경에서 다시 수집하고 새 실행으로 표시합니다.

**호환성 검토에 넘길 범위:** 같은 Windows·JDK에서 기준과 제출본 양쪽에 나타난 실패만 메서드·예외와 함께 [#508](review-508.md)에 대조합니다. 복구한 시험의 탐색·출력 격리·고객별 누락과 중복은 #497에서 다룹니다. 기준에서 실행되지 않은 시험은 공통 실패로 분류하지 않습니다. `main`의 시험 변경을 Beta-2 스타터나 Boot 4 전환의 호환성 근거로 사용하지 않습니다.

## 문의별 답변안 · 미게시

[최종 승인](approval.md) 전에는 게시하지 않습니다. 새 질문이 있을 때 해당 대화에 필요한 답변만 검토합니다.

- **왜 행 수·합계만 보지 않나요?** “예제의 두 파일은 각각 6행·합계 210이라 하나를 다른 파일로 바꿔도 합계는 같습니다. [대조 결과](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8171095679)에서 이전 두 시험은 통과했지만 `2d30f4c4`는 고객명·금액별 중복 횟수가 달라진 것을 모두 검출했습니다. 출력 순서나 파일별 배치는 비교하지 않습니다. 여전히 실패한다면 JDK 버전과 먼저 실행한 클래스, 불일치한 항목을 알려 주시겠습니까?”
- **Windows 실패가 이번 변경 때문인가요?** “#508을 제외한 [단독 검증](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52429728319/attempts/6)에서 복구한 36건은 9개 환경 모두 통과했지만 전체 시험 작업은 6/9 성공입니다. Windows 실패는 [공식 main 대조군](https://github.com/leejongyoung/egovframe-runtime/issues/35#issuecomment-8171962573)에도 나타났고, 17은 일부 모듈이 실행되지 않았습니다. Windows 3/3 성공은 #508까지 적용한 별도 결과입니다. 대조군에 없는 실패라면 기준 SHA·JDK와 첫 실패 메서드를 알려 주시면 구분하는 데 도움이 됩니다.”

## 두 PR의 조회 기록 대조

공식 저장소의 PR과 임시 병합, **그 PR의 작성자 포크**만 비교합니다. 루트에서 아래 Bash로 새 폴더에 공개 메타데이터를 저장합니다. `gh`는 REST GET과 GraphQL 조회만 사용하며 저장소를 내려받지 않습니다. 원시 응답은 비공개로 보관합니다.

```bash
set -e
mkdir -p build/phase15/56
d=$(mktemp -d build/phase15/56/github.XXXXXXXX)
echo "$d"
up=eGovFramework/egovframe-runtime
fork=leejongyoung/egovframe-runtime
get() { gh api --hostname github.com -X GET "repos/$2/$3" >"$d/$1.json"; }
get base "$up" git/ref/heads/main
base=$(jq -er .object.sha "$d/base.json")
gh api --hostname github.com graphql -f query='
  query { repository(owner:"eGovFramework", name:"egovframe-runtime") {
    a:pullRequest(number:497){...pr} b:pullRequest(number:508){...pr}
  }}
  fragment pr on PullRequest {
    number state merged mergeable mergeStateStatus canBeRebased reviewDecision headRefOid baseRefOid
    reviewThreads(first:100){totalCount nodes{isResolved}} reviews(first:100){totalCount}
    commits(last:1){nodes{commit{oid statusCheckRollup{state}}}}
  }' >"$d/review.json"
for n in 497 508; do
  get "$n-pr" "$up" "pulls/$n"
  head=$(jq -er .head.sha "$d/$n-pr.json")
  get "$n-compare" "$up" "compare/$base...$head"
  get "$n-reviews" "$up" "pulls/$n/reviews?per_page=100"
  get "$n-code" "$up" "pulls/$n/comments?per_page=100"
  get "$n-requests" "$up" "pulls/$n/requested_reviewers"
  get "$n-comments" "$up" "issues/$n/comments?per_page=100"
  branch=upstream-submit
  if [ "$n" = 508 ]; then branch=upstream-submit-19; fi
  get "$n-source" "$fork" "git/ref/heads/$branch"
  for ref in head merge; do
    get "$n-$ref" "$up" "git/ref/pull/$n/$ref"
    sha=$(jq -er .object.sha "$d/$n-$ref.json")
    get "$n-$ref-runs" "$up" "actions/runs?head_sha=$sha"
    get "$n-$ref-checks" "$up" "commits/$sha/check-runs?filter=all"
    get "$n-$ref-suites" "$up" "commits/$sha/check-suites"
    get "$n-$ref-status" "$up" "commits/$sha/status"
  done
done
```

이후에는 `d`를 위 폴더로 지정해 **오프라인**으로 실행합니다. 종료 0은 두 PR의 기준·제출·임시 병합, 대화·검사 수가 이번 관측과 같다는 뜻입니다. 새 리뷰·댓글·검사, 삭제된 참조, 응답 누락 등은 재검토 대상입니다. 승인·병합 여부를 자동 결정하지 않습니다.

```bash
mise exec python@3.12.16 -- python -B - "$d" <<'PY'
import json, sys
from pathlib import Path

def read(name):
    return json.loads((Path(sys.argv[1]) / f"{name}.json").read_bytes())

base = "89b47b26edfc57d2033fe04412ddd9e45960fd31"
if read("base")["object"]["sha"] != base:
    sys.exit("main 변경")
for n, branch, head, merge, count, last in (
    (497, "upstream-submit", "2d30f4c4f0c25d47692ab67bdeb7c59f59021111",
     "93f203757517578de375ee72eae4966074b2946e", 6, 8172997817),
    (508, "upstream-submit-19", "c1b442d853d5cbb67055bed00a5016a3fe84798e",
     "d27a442d732e5ae239667e14182576e965f515d7", 5, 8170936721),
):
    def check(ok, label):
        if not ok:
            sys.exit(f"#{n} 재검토: {label}")

    p = read(f"{n}-pr")
    up = "eGovFramework/egovframe-runtime"
    check(p["number"] == n and p["state"] == "open" and not p["draft"] and not p["merged"] and
          p["mergeable"] is True and p["mergeable_state"] == "blocked", "상태")
    g = read("review")["data"]["repository"]["a" if n == 497 else "b"]
    check((g["number"], g["baseRefOid"], g["headRefOid"]) == (n, base, head) and
          g["state"] == "OPEN" and not g["merged"] and g["mergeable"] == "MERGEABLE" and
          g["mergeStateStatus"] == "BLOCKED" and g["reviewDecision"] == "REVIEW_REQUIRED" and
          g["reviews"]["totalCount"] == g["reviewThreads"]["totalCount"] == 0 and
          g["commits"]["nodes"] == [{"commit": {"oid": head, "statusCheckRollup": None}}],
          "GraphQL 리뷰·병합·검사")
    for key, repo, ref, sha in (("base", up, "main", base),
                               ("head", "leejongyoung/egovframe-runtime", branch, head)):
        r = p[key]
        check((r["repo"]["full_name"], r["ref"], r["sha"]) == (repo, ref, sha), key)
    check(read(f"{n}-source")["object"]["sha"] == head and p["merge_commit_sha"] == merge, "참조")
    comparison = read(f"{n}-compare")
    check(comparison["merge_base_commit"]["sha"] == base and comparison["behind_by"] == 0 and
          comparison["ahead_by"] == p["commits"] and comparison["commits"][-1]["sha"] == head and
          len(comparison["files"]) == p["changed_files"], "기준 비교")
    check(read(f"{n}-reviews") == read(f"{n}-code") == [] and p["review_comments"] == 0 and
          read(f"{n}-requests") == {"users": [], "teams": []} and
          p["requested_reviewers"] == p["requested_teams"] == [], "리뷰")
    comments = read(f"{n}-comments")
    check(len(comments) == p["comments"] == count and comments[-1]["id"] == last and
          all(c["user"]["login"] == "leejongyoung" and c["created_at"] == c["updated_at"]
              for c in comments), "대화")
    for ref, sha in (("head", head), ("merge", merge)):
        key = f"{n}-{ref}"
        check(read(key)["object"]["sha"] == sha, ref)
        status = read(f"{key}-status")
        check(status["repository"]["full_name"] == up and status["sha"] == sha and
              all(read(f"{key}-{kind}")["total_count"] == 0 for kind in ("checks", "suites", "runs")) and
              status["total_count"] == 0, f"{ref} 공식 검사")
    print(f"#{n} {head[:8]} / {merge[:8]} · 관측 일치")
PY
```

이 비교는 지정한 시점의 REST·GraphQL 응답에 한정됩니다. 답변 직전에는 리뷰·대화(해결 여부 포함), 공식 타임라인과 새 검사의 실제 결론도 다시 읽습니다. `pending`만으로 실행 중이라고 답하지 않습니다.

### 2026-12-30 미착수 그룹 재실행

공개 상태를 다시 조회했다. #497·#508 모두 열림이고 공식 댓글 0건(본인이 남긴 추가 커밋 알림 6건·5건은 공식 응답이 아니다). 저장소에서 [센터 문의](supplier.md)의 접수·회신 근거를 찾지 못한 상태는 그대로다.
