# 실행환경 PR #508 검토 — JDK 25와 Windows 호환성

**2026-12-29 13:18–13:21 KST 조회 — [공식 #508](https://github.com/eGovFramework/egovframe-runtime/pull/508)은 리뷰 대기 중이며 [HEAD `c1b442d8`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/508/head)에 공식 검사는 없습니다.** [같은 SHA의 포크 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e)은 1건이고 세 시도 모두 `failure`입니다. Windows 시험은 세 JDK 모두 통과했습니다. 호스팅 macOS 패키징 3개는 세 번 모두 러너를 배정받지 못했습니다.

- 공식 `main` [89b47b26](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31) ← `leejongyoung:upstream-submit-19` [c1b442d8](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e). 열림·초안 아님·충돌 없음(`MERGEABLE`)이지만 리뷰가 필요해 병합 차단 중입니다(`REVIEW_REQUIRED`, `BLOCKED`).
- [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/reviews), [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/comments), [지정 검토자](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/requested_reviewers)는 각각 0건입니다. [대화 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/508/comments) 5건 모두 작성자 글이며 [마지막 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721)은 10:50 KST입니다.
- [제출 CI](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml)는 Java 17 타깃을 유지하면서 세 운영체제 × JDK 17·21·25에서 5개 배포판을 패키징하고 Temurin으로 시험합니다. [Windows 수정](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8144014887)은 Batch·Foundation·MVC를 포함합니다. `82b46204` 이후 [마지막 변경](https://github.com/leejongyoung/egovframe-runtime/commit/c1b442d853d5cbb67055bed00a5016a3fe84798e)은 CI 보고서에서 누락·취소·실패를 구분한 것으로 제품 코드·실행 조건·매트릭스는 그대로입니다.

## 공식 검사와 포크 단독 실행

공식 저장소에서 HEAD의 [검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-runs)·[커밋 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/status)·[실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e)과 [임시 병합 SHA](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508) `d27a442d`의 [검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/check-runs)·[커밋 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/status)·[실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=d27a442d732e5ae239667e14182576e965f515d7)은 모두 0건입니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)의 자동 실행 대상은 `main`이 아니라 `contribution`입니다. 검사 부재를 성공이나 차단 사유로 단정하지 않습니다.

[포크 실행 52410445962](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962)는 `ci/33-matrix-report`에서 [같은 SHA로 수동 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962)했습니다. 아래는 시도별 작업 API에 표시된 57개 작업의 **성공 / 실패 / 취소** 수입니다. 패키징 성공 중 [2차](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2) 37개와 [3차](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3) 41개는 작업 시작 시각이 해당 시도 시작보다 앞선 기존 결과입니다. 새로 성공한 패키징은 각각 4개와 1개이므로 행끼리 합산하지 않습니다.

| 시도 · 시작 시각(12월 29일 KST) | 패키징 45 | Temurin 시험 9 | CodeQL·보고서 2개 |
| --- | ---: | ---: | ---: |
| [1차 08:41](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1/jobs?per_page=100) | 37 / 1 / 7 | 9 / 0 / 0 | 3 / 0 / 0 |
| [2차 09:36](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2/jobs?per_page=100) | 41 / 0 / 4 | 8 / 0 / 1 | 3 / 0 / 0 |
| [3차 10:14](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3/jobs?per_page=100) | 42 / 0 / 3 | 8 / 0 / 1 | 3 / 0 / 0 |

[보고서 코드](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L65-L104)는 작업별 최신 결과(`filter: 'latest'`)를 집계합니다. 3차 [패키징 보고서](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/artifacts/18105380678)와 [시험 보고서](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/artifacts/18103809243) 모두 예정 수와 조회 수는 같지만 `전체 성공 미확인`입니다.

### 실패와 취소의 구분

- **Ubuntu Corretto 21 패키징 실패 1건.** [1차 로그](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120911907)에서 `maven cache is not found` 이후 [루트 POM](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/pom.xml#L508-L542)의 Spring Framework `6.2.19-egov.2`·Security `6.5.11-egov.2`·Batch `5.2.6-egov.2`·Integration `6.5.10-egov.2` BOM 4개 모두 `maven.egovframe.go.kr:443` 연결 시간 초과로 해석하지 못했습니다. 컴파일·시험 전 오류입니다. [2차 로그](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162147142928)는 같은 Corretto `21.0.13+1.2`와 명령에서 `Cache restored successfully` 후 `BUILD SUCCESS`입니다. 빈 캐시에서 다운로드가 복구됐다는 근거는 아닙니다.
- **macOS 취소 16건(7+5+4).** 모두 `runner_id=0`, 러너 이름 없음, 실행 단계 0개입니다. 각 작업의 검사 주석에 호스팅 러너가 여러 시도 후에도 작업을 받지 못했다는 오류와 macOS arm64 용량 제약으로 대기가 길어질 수 있다는 안내가 함께 있습니다([1차](https://api.github.com/repos/leejongyoung/egovframe-runtime/check-runs/162120911974/annotations)·[2차](https://api.github.com/repos/leejongyoung/egovframe-runtime/check-runs/162155818993/annotations)·[3차](https://api.github.com/repos/leejongyoung/egovframe-runtime/check-runs/162164835640/annotations) 예시). 주석의 `failure`는 작업 결론 `cancelled`와 구별합니다. JDK 설치나 Maven 실행까지 진행된 작업이 아닙니다.

### 호스팅 macOS에서 남은 조합

3차에 취소된 **4개**와 세 시도 내내 성공 기록이 없는 **3개**를 구분합니다. 패키징은 15개 중 12개, Temurin 시험은 3개 모두 호스팅 러너에서 한 번 이상 성공했습니다.

| 3차 미배정 작업 | 1차 | 2차 | 3차 |
| --- | --- | --- | --- |
| [Zulu 17 패키징](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835640) | 미배정 | 미배정 | 미배정 |
| [Corretto 21 패키징](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835479) | 미배정 | 미배정 | 미배정 |
| [Temurin 21 패키징](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835626) | 미배정 | 미배정 | 미배정 |
| [Temurin 17 시험](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162171924125) | [성공](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066245) | [성공](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162155819084) | 미배정 |

1차 미배정 중 Semeru 21·Corretto 25·Temurin 25 패키징은 2차에, [Zulu 25 패키징](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162164835433)은 3차에 성공했습니다. [2차 미배정 JDK 21 시험](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162155818993)도 [3차 성공](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162171924032)입니다.

### 별도 근거와 적용 범위

- [작성자 검증](https://github.com/leejongyoung/egovframe-runtime/issues/33#issuecomment-8170663897): 별도 macOS arm64·Maven 3.9.16에서 같은 SHA로 Zulu 17.0.21.1, Corretto 21.0.13.1, Temurin 21.0.13.1 각각 34/34 프로젝트 성공입니다. `-Dmaven.test.skip=true`를 사용한 패키징이며 호스팅 성공 수나 시험 실적에 더하지 않습니다.
- [단독 1차 시험](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1)은 [외부 DB 모듈 4개](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L11-L14)를 제외했습니다. Windows [17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066304)·[21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066294)·[25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066308) 로그의 모듈 요약 24개를 각각 합산하면 3,104건 중 3,096건 통과·8건 건너뜀·실패와 오류 0건입니다. 작성자 집계에서 Ubuntu·macOS는 JDK별 3,099건 통과입니다.
- [#497](review-497.md)로 복구한 36건을 포함하는 [이전 통합 검증](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2)은 `d2ff8957` + `82b46204`입니다. [후속 Windows 대조](../verification/platform.md#공개-비교-자료--별도-제품-시험)의 3,132건도 두 PR을 함께 적용한 결과로 단독 시험과 구분합니다.

## 다음 대응

같은 SHA의 단독 결과가 이미 게시돼 추가 댓글과 재실행은 보류합니다.

- 답변 전 양쪽 SHA·리뷰·검사를 다시 확인합니다. 기준 브랜치가 바뀌면 임시 병합 SHA와 검사를 다시 대조하고, HEAD가 바뀌면 새 변경 파일과 공식·포크 실행을 확인해 이전 결과를 승계하지 않습니다.
- **호스팅 근거 요청 시:** 먼저 미확인 패키징 3개와 러너 미배정 주석을 제시합니다. 재검증이 승인되면 macOS arm64 대기 상황을 확인한 뒤 같은 SHA·같은 러너 조건에서 이 세 조합의 배정과 `verify` 성공을 확인합니다. 한 시도의 전 조합 통과가 조건이면 [포크](fork.md)에서 패키징 45개와 시험 9개 모두 해당 시도 시작 뒤 실제로 실행돼 성공해야 합니다. 실패 작업만 다시 실행한 집계로 대신하지 않습니다.
- **BOM 시간 초과 재발 시:** [CI 저장소 설정](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/maven-settings.xml#L4-L22)과 [패키징 명령](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L34-L43)을 유지하고 별도의 빈 Maven 로컬 저장소에서 네 BOM의 전송 결과를 대조합니다. 같은 연결 오류가 반복되면 시각·저장소 ID·좌표를 정리해 저장소 접근 문제로 분리합니다. 캐시 적중만으로 해결됐다고 판단하거나 BOM 버전을 바꾸지 않습니다.
- [#507](https://github.com/eGovFramework/egovframe-runtime/issues/507)·[#509](https://github.com/eGovFramework/egovframe-runtime/issues/509)·[#511](https://github.com/eGovFramework/egovframe-runtime/issues/511)·[#513](https://github.com/eGovFramework/egovframe-runtime/issues/513) 범위와 관련 없는 README 변경은 별도 브랜치에서 다룹니다.
