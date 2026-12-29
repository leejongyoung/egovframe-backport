# 실행환경 #497 — Surefire 탐색 복구와 출력 격리

**2026-12-29 15:36 KST 조회 · 리뷰 대기 유지.** [공식 #497](https://github.com/eGovFramework/egovframe-runtime/pull/497)은 열려 있고 초안이 아닙니다. 충돌은 없지만(`MERGEABLE`) 리뷰가 필요하고 병합은 차단돼 있습니다(`REVIEW_REQUIRED`·`BLOCKED`). [공개 타임라인](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/497/timeline)의 마지막 항목은 [12:28 작성자 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8172997817)입니다. [제출 HEAD `2d30f4c4`](https://github.com/eGovFramework/egovframe-runtime/pull/497/commits/2d30f4c4f0c25d47692ab67bdeb7c59f59021111)의 고객별 누락·중복 검출과 Windows 실패 대조를 이미 설명했고 새 요청은 없습니다. **추가 댓글·수정 커밋·별도 PR을 제안하지 않습니다.**

포크에서 #497만 적용했을 때 복구한 36건은 **9/9 환경 통과**, 전체 테스트 작업은 **6/9 성공**입니다(Windows 3개 실패). 공식 PR에서 실행한 검사는 아닙니다.

## 공식 PR과 포크에서 달라진 점

- **기준은 그대로입니다.** 공식·포크 `main`은 모두 [`89b47b26`](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31)입니다. [공식 `main` 대비 `leejongyoung:upstream-submit`](https://github.com/eGovFramework/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...2d30f4c4f0c25d47692ab67bdeb7c59f59021111)은 앞선 커밋 7개·뒤처진 커밋 0개, 루트 POM과 Batch·Excel 테스트 각 5파일(+179/−405)만 다릅니다. 제품 코드·Java 17 컴파일 기준·CI는 그대로입니다.
- **리뷰 대기입니다.** [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/reviews) 0건, [검토 요청](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/requested_reviewers) 0명·0팀, [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/497/comments) 0건, GraphQL `reviewThreads` 전체 0건·미해결 0건입니다. [일반 댓글 6건](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/497/comments)은 모두 작성자 `leejongyoung`의 설명입니다. 승인·수정 요청·질문은 없습니다.
- **공식 검사는 확인되지 않았습니다.** [공식 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)는 `contribution` 푸시와 해당 브랜치 대상 PR에만 설정돼 있습니다. 이 PR의 대상은 `main`입니다. 아래 커밋 상태의 집계값 `pending`은 등록된 상태가 0건이므로 실행 중이라는 근거가 아닙니다. 검사 부재를 통과나 병합 차단 사유로 단정하지 않습니다.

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

포크의 [최신 실행 `c6ce9dfc`](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52441207296)은 `work`에서 PR 현황·제출 커밋·파일을 확인한 작업입니다. 성공했지만 테스트를 다시 실행하지는 않았습니다.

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
2. **탐색 범위 질문**에는 #508 없이 깨끗한 제출본에서 JDK 17·21·25별로 아래 명령을 사용합니다. `-Dtest` 없이 대상 모듈의 `target/surefire-reports/TEST-*.xml`만 세고 `-am`으로 추가된 의존 모듈은 제외합니다. [이전 탐색 검증](https://github.com/leejongyoung/egovframe-runtime/pull/18#issuecomment-8120916818)의 모듈별 195·29·65·10·95건(총 394건)은 비교 기준이지 현 제출본의 모든 OS에서 394건이 통과했다는 뜻은 아닙니다. `main` 대비 기존 클래스 누락, 추가 27클래스·36건의 실패·오류·건너뜀, Excel 원본 35파일의 경로·SHA-256 변경이 각각 0인지 확인합니다.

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

**답변안(문의 시 검토용·미게시):** “`2d30f4c4`는 파티션 테스트의 출력을 실행별로 격리하고 고객명·금액별 행 수를 비교합니다. 포크에서 #508 없이 복구한 36건은 9개 환경 모두 통과했지만 전체 테스트 작업은 6/9 성공입니다. Windows 세 환경의 실패는 같은 러너에서 공식 main에도 나타났고, 17은 일부 모듈이 실행되지 않았습니다. Windows 3/3 성공은 #508까지 적용한 별도 결과입니다.”
