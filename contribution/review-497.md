# 실행환경 #497 — Surefire 탐색 복구와 출력 격리

**2026-12-29 기준 · 검토 대기.** [#497](https://github.com/eGovFramework/egovframe-runtime/pull/497)은 열려 있고 초안이 아닙니다. 지금 답할 요청이 없어 추가 댓글·수정 없이 기다립니다. 이번 검토에서는 공개 기록만 조회했습니다.

- **리뷰:** GitHub 조회 결과 제출된 리뷰 0건, 리뷰 요청 대상 0명, 미해결 대화 0건(전체 0건)입니다. 일반 댓글 5건은 모두 작성자 `leejongyoung`의 설명입니다. [마지막 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8144013977)은 파티션 수정 통합 안내이며, 유지관리자의 승인·수정 요청·질문은 없습니다.
- **병합:** `MERGEABLE`(코드 충돌 없음)이지만 `REVIEW_REQUIRED`·`BLOCKED`입니다. [HEAD 검사](https://github.com/eGovFramework/egovframe-runtime/pull/497/checks)는 check run 0건, commit status 0건으로 통과 판정이 없습니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)는 `contribution` 대상만 실행하며 이 PR은 `main` 대상입니다.

## 변경 범위와 근거

[main `89b47b26` → upstream-submit `d2ff8957`](https://github.com/eGovFramework/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...d2ff8957d755939bca76f81c1028c21bfb0e9627): 앞선 커밋 6개, 뒤처진 커밋 0개, 변경 10파일입니다. 제품 코드·Java 17 컴파일 기준·CI는 그대로입니다.

- 루트 POM은 `*Test`에 `*Tests`를 추가하고 `Abstract*` 이름 제외를 제거합니다. `*Suite` 제외는 유지합니다. 복수형 27건(Batch 24·Property 3)과 구체 클래스 2개의 9건(XML 3·Integration 6)을 복구합니다.
- Excel 테스트 5파일은 임시 디렉터리에 쓰고 행 수는 스트림으로 읽습니다. Batch 테스트·설정 4파일은 실행별 출력 경로를 전달하고 Job 완료 뒤 새 Reader로 결과를 읽어 `finally`에서 닫습니다. [#515](https://github.com/eGovFramework/egovframe-runtime/issues/515)의 18행 대신 0행을 읽던 문제로, [#516은 미병합 종료](https://github.com/eGovFramework/egovframe-runtime/pull/516#issuecomment-8144019590)됐고 #497에 `Closes #515`가 있습니다.

| 검증 대상 | 공개 기록에서 확인할 수 있는 범위 |
| --- | --- |
| [#497 단독](https://github.com/eGovFramework/egovframe-runtime/pull/497) | 작성자 보고: macOS arm64 Temurin 17 기본 탐색으로 대상 5모듈 394건 통과. [17·21·25 단독 기록](https://github.com/eGovFramework/egovframe-runtime/pull/497#issuecomment-8120931475)은 파티션 수정 전 `c07a86e7`입니다. |
| [포크 파티션 검증](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52245337868/attempts/2) | [별도 검증 코드 `27cec70a`](https://github.com/leejongyoung/egovframe-runtime/blob/27cec70aaa70fec7c4bfe9772f7944aa8f1614b4/.github/workflows/verify-partition-28.yml)에서 Windows 17·21·25의 두 클래스 각각 단독·정순·역순 통과. #497 HEAD 자체의 CI는 아닙니다. |
| [#497 + #508 통합](https://github.com/leejongyoung/egovframe-runtime/issues/32) | 당시 `d2ff8957` + `82b46204`의 검증본 `f5c19c27`. [재실행 9/9 성공](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2): Ubuntu·macOS·Windows × Temurin 17·21·25, 패키징 34개·테스트 30개 프로젝트(외부 DB 4개 제외). 두 PR 어느 쪽의 단독 결과도 아닙니다. |

## 재검증 및 답변 기준

1. 답변 전 PR의 새 댓글·리뷰 대화·검사와 양쪽 SHA를 다시 확인합니다. 변경됐다면 비교와 검증을 갱신합니다. #508을 섞지 않은 깨끗한 #497 소스 루트에서 Temurin 17로 다음을 실행합니다.

   ```sh
   batch=Batch/org.egovframe.rte.bat.core
   f=Foundation/org.egovframe.rte.fdl
   mvn -B -pl "$batch,$f.property,$f.excel,$f.xml,Integration/org.egovframe.rte.itl.integration" -am clean test
   ```

2. `-Dtest` 없이 생성된 대상 모듈의 `target/surefire-reports/TEST-*.xml`에서 위 순서대로 195·29·65·10·95건과 복구 36건의 실제 실행을 확인합니다. 의존 모듈은 합산하지 않습니다. `$f.excel/testdata`의 35개 파일 경로와 SHA-256은 실행 전후 같아야 합니다.
3. [#515 재현 명령](https://github.com/eGovFramework/egovframe-runtime/issues/515)을 두 클래스 각각과 두 클래스 동시 `alphabetical`·`reversealphabetical`로 매번 `clean test`합니다. 각 실행 직후 로그·XML에서 실제 순서와 `testUpdateCredit` 실행, 완료 상태·18행·크레딧 합계 단언 통과를 확인합니다.
4. 유지관리자가 범위를 물을 때만 해당 대화에 답합니다. **답변안(미게시):** “기본 탐색으로 복구한 Batch 테스트가 선행 실행 없이도 18행을 읽도록 #515 수정을 #497에 포함했습니다. 단독 검증은 macOS Temurin 17의 5모듈 394건이며, 9개 환경 결과는 당시 #508을 함께 적용한 포크 검증입니다.”
