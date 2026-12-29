# 실행환경 PR #508 검토 — JDK 25와 Windows 호환성

**2026-12-29 11:25 KST 조회 — [공식 #508](https://github.com/eGovFramework/egovframe-runtime/pull/508)의 [HEAD](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/508/head)는 직전 검토와 같은 `c1b442d8`입니다.** 추가 커밋은 없고, 공식 검사는 없으며 포크 단독 실행은 세 시도 모두 `failure`입니다.

- 공식 `main` [89b47b26](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31) ← `leejongyoung:upstream-submit-19` [c1b442d8](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e). 열림·초안 아님·충돌 없음(`MERGEABLE`)이지만 리뷰가 필요해 병합 차단 중입니다(`REVIEW_REQUIRED`, `BLOCKED`).
- [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/reviews), [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/comments), [지정 검토자](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/requested_reviewers)는 각각 0건입니다. [대화 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/508/comments) 5건 모두 작성자 글이며 [마지막 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721)은 10:50 KST입니다.
- [제출 CI](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml)는 Java 17 타깃을 유지하면서 세 운영체제 × JDK 17·21·25에서 5개 배포판을 패키징하고 Temurin으로 시험합니다. [Windows 수정](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8144014887)은 Batch·Foundation·MVC를 포함합니다. `82b46204` 이후 [마지막 변경](https://github.com/leejongyoung/egovframe-runtime/commit/c1b442d853d5cbb67055bed00a5016a3fe84798e)은 CI 보고서에서 누락·취소·실패를 구분한 것으로 제품 코드·실행 조건·매트릭스는 그대로입니다.

## 공식 검사와 포크 단독 실행

공식 저장소의 [HEAD 검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-runs), [HEAD 실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e), [임시 병합 커밋 실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=d27a442d732e5ae239667e14182576e965f515d7)은 각각 0건입니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)의 자동 실행 대상은 `main`이 아니라 `contribution`입니다. 검사 부재를 성공이나 차단 사유로 단정하지 않습니다.

[포크 실행 52410445962](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962)는 `ci/33-matrix-report`에서 [같은 SHA로 수동 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962)했습니다. 아래는 시도별 작업 API에 표시된 57개 작업의 **성공 / 실패 / 취소** 수입니다. 재시도에 앞선 성공 결과가 포함될 수 있어 행끼리 합산하지 않습니다.

| 시도 · 시작 시각(12월 29일 KST) | 패키징 45 | Temurin 시험 9 | CodeQL·보고서 2개 |
| --- | ---: | ---: | ---: |
| [1차 08:41](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1/jobs?per_page=100) | 37 / 1 / 7 | 9 / 0 / 0 | 3 / 0 / 0 |
| [2차 09:36](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2/jobs?per_page=100) | 41 / 0 / 4 | 8 / 0 / 1 | 3 / 0 / 0 |
| [3차 10:14](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3/jobs?per_page=100) | 42 / 0 / 3 | 8 / 0 / 1 | 3 / 0 / 0 |

- **실패:** [1차 Ubuntu Corretto 21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120911907)은 Spring Framework·Security BOM을 가져올 때 `maven.egovframe.go.kr:443` 연결 시간이 초과됐습니다. 코드 변경 없이 [2차 성공](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162147142928)했습니다. 시험 단언 실패가 아닙니다.
- **취소:** 세 시도에서 취소된 작업은 모두 macOS로 러너 이름과 실행 단계가 없습니다. 2차에는 시험 JDK 21, 3차에는 [시험 JDK 17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162171924125)이 미배정됐습니다. 3차 [Corretto 21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835479)·[Temurin 21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835626)·[Zulu 17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835640) 패키징은 세 번 모두 미배정입니다. 보고서 작업의 성공은 전 조합 통과가 아닙니다.
- **별도 근거:** [작성자 집계](https://github.com/leejongyoung/egovframe-runtime/issues/33#issuecomment-8170663897)에서 위 패키징 세 조합은 별도 macOS arm64에서 각각 34/34 프로젝트 성공입니다. 호스팅 성공 수에는 더하지 않습니다. 단독 1차 시험은 외부 DB 모듈 4개를 제외하고 JDK별 Ubuntu·macOS 각 3,099건, Windows 3,096건 통과입니다. [#497](review-497.md)로 복구한 36건을 포함하는 [이전 통합 검증](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2)은 `d2ff8957` + `82b46204`로, 현재 단독 결과가 아닙니다.

## 다음 대응

같은 SHA의 단독 결과가 이미 게시돼 추가 댓글과 재실행은 보류합니다. 답변 전 양쪽 SHA·리뷰·검사를 다시 확인합니다. HEAD가 바뀌면 변경 파일과 새 SHA의 공식·포크 실행부터 대조하고 이전 결과를 승계하지 않습니다. 유지관리자가 한 시도의 전 조합 통과를 요구하면 [포크](fork.md)에서 동일 SHA의 패키징 45개와 시험 9개를 모두 확인한 뒤 실행 링크·시도 번호·미배정 내역을 구분해 제시합니다. [#507](https://github.com/eGovFramework/egovframe-runtime/issues/507)·[#509](https://github.com/eGovFramework/egovframe-runtime/issues/509)·[#511](https://github.com/eGovFramework/egovframe-runtime/issues/511)·[#513](https://github.com/eGovFramework/egovframe-runtime/issues/513) 범위와 관련 없는 README 변경은 별도 브랜치에서 다룹니다.
