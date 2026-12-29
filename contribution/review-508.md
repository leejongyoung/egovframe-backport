# 실행환경 PR #508 검토 — JDK 25와 Windows 호환성

**2026-12-29 UTC, [최신 작성자 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721) 반영 시점** — [#508](https://github.com/eGovFramework/egovframe-runtime/pull/508)은 `main` [89b47b26](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31) ← `leejongyoung:upstream-submit-19` [c1b442d8](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e)입니다. 열림·초안 아님·충돌 없음(`MERGEABLE`)이지만 리뷰가 필요해 병합 차단 중입니다(`REVIEW_REQUIRED`, `BLOCKED`).

[제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/reviews), [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/comments), [지정 검토자](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/requested_reviewers), [업스트림 HEAD 검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-runs)는 각각 0건입니다. 대화 댓글 5건은 작성자 글입니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)의 자동 실행 대상은 `contribution`입니다. 검사 부재를 성공이나 차단 사유로 단정하지 않습니다.

## 현재 제출본 단독 검증

[수정한 CI](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml)는 Java 17 타깃을 유지하면서 JDK 25를 추가합니다. 세 운영체제 × JDK 17·21·25에서 5개 배포판의 패키징은 45조합, Temurin 시험은 9조합입니다. [Windows 수정](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8144014887)은 Batch·Foundation·MVC를 포함합니다. 마지막 커밋은 보고서가 누락·취소·실패와 성공을 구분하도록 CI만 변경했습니다.

[포크 실행 52410445962](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962)의 작업 API를 시도별로 대조했습니다. **전체 결론은 `failure`입니다.**

| 같은 SHA의 시도 | 패키징 | Temurin 시험 | CodeQL·보고서 2개 |
| --- | --- | --- | --- |
| [1차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1) | 성공 37 · 실패 1 · 취소 7 | 9/9 성공 | 3/3 성공 |
| [3차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3) | 성공 42 · 실패 0 · 취소 3 | 성공 8 · 취소 1 | 3/3 성공 |

- 1차 Ubuntu Corretto 21의 Maven 접속 시간 초과는 [동일 커밋에서 해소](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162147142928)됐습니다. 3차 취소는 macOS 러너가 배정되지 않은 Zulu 17·Temurin 21·Corretto 21 패키징 및 Temurin 17 시험입니다. [별도 macOS arm64 패키징](https://github.com/leejongyoung/egovframe-runtime/issues/33#issuecomment-8170663897) 각 34/34 프로젝트 성공은 호스팅 CI 성공 수에 더하지 않습니다.
- 작성자 보고 기준 단독 1차 시험은 외부 DB 의존 4개를 제외한 30개 프로젝트에서 JDK별 Ubuntu·macOS 각 3,099건, Windows 3,096건 통과입니다. [#497](review-497.md)을 합친 [이전 검증본](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2)은 `d2ff8957` + `82b46204`로 별도 측정한 결과입니다. 누락 시험 복구 36건이 포함되므로 현재 단독 결과와 섞지 않습니다.

## 다음 대응

같은 SHA의 단독 결과가 이미 게시돼 추가 댓글은 보류합니다. 유지관리자가 단일 실행의 전 조합 통과를 요구하면 [포크](fork.md)에서 미배정 조합을 포함해 재검증하고, 시도 번호와 결과를 분리해 제시합니다. 새 커밋이 생기면 기존 결과를 승계하지 않습니다. [#507](https://github.com/eGovFramework/egovframe-runtime/issues/507)·[#509](https://github.com/eGovFramework/egovframe-runtime/issues/509)·[#511](https://github.com/eGovFramework/egovframe-runtime/issues/511)·[#513](https://github.com/eGovFramework/egovframe-runtime/issues/513) 범위와 관련 없는 README 변경은 별도 브랜치에서 다룹니다.
