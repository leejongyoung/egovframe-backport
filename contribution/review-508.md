# 실행환경 PR #508 검토 — JDK 25와 Windows 호환성

**2026-12-30 01:18–01:19 KST · [공식 #508](https://github.com/eGovFramework/egovframe-runtime/pull/508)은 리뷰 대기(HOLD)입니다.** 12월 29일 22:49–22:51 KST 대비 기준·[제출 HEAD](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/508/head)·임시 병합 SHA와 변경 파일 12개의 비교 결과가 같습니다. 새 리뷰·수정 요청·댓글은 없고 제출 HEAD와 임시 병합의 공식 검사도 여전히 0건입니다. 기준에서 뒤처지지 않아 리베이스를 보류합니다. 공개 메타데이터만 다시 읽었으며 제출 코드 실행·CI 재요청·댓글 게시는 하지 않았습니다.

- 공식 [`main`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/heads/main) `89b47b26` ← `leejongyoung:upstream-submit-19` `c1b442d8`. [두 SHA 비교](https://api.github.com/repos/eGovFramework/egovframe-runtime/compare/89b47b26edfc57d2033fe04412ddd9e45960fd31...c1b442d853d5cbb67055bed00a5016a3fe84798e)에서 공통 조상은 `main` 끝과 같고 제출본이 3커밋 앞서며 뒤처진 커밋은 없습니다. [PR](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508)은 열림·초안 아님·미병합, `mergeable=true`, `rebaseable=true`입니다. 리베이스 **가능**은 요청이나 승인과 다릅니다.
- **병합 판단:** 이번 REST `mergeable_state`는 `blocked`입니다. [GraphQL](https://docs.github.com/en/graphql/reference/objects#pullrequest)에서도 `MERGEABLE`·`canBeRebased=true`와 함께 `reviewDecision=REVIEW_REQUIRED`, `mergeStateStatus=BLOCKED`를 확인했습니다. 이전 공개 URL 응답의 `clean`이나 충돌 없음은 리뷰 완료를 뜻하지 않습니다.
- [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/reviews), [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/comments), [지정 검토자·팀](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/requested_reviewers)은 각각 0건입니다. [대화 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/508/comments?per_page=100) 5건 모두 작성자 글이며 ID·작성자·본문·작성 및 수정 시각이 직전 저장본과 일치합니다. [마지막 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721)과 PR의 `updated_at`은 12월 29일 10:50:21 KST입니다.
- [작성자 포크의 제출 브랜치](https://api.github.com/repos/leejongyoung/egovframe-runtime/git/ref/heads/upstream-submit-19)와 공식 PR HEAD가 일치합니다. [임시 병합 참조](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/508/merge)는 `d27a442d`입니다. 3커밋·12파일(+130/−121), GraphQL `reviewThreads` 전체·미해결 모두 0건입니다. [타임라인 35건](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/508/timeline?per_page=100)의 마지막 항목은 12:18:01 KST [포크 #36](https://github.com/leejongyoung/egovframe-runtime/pull/36)에서의 참조이지 새 리뷰나 요청이 아닙니다. 연결된 [#507](https://github.com/eGovFramework/egovframe-runtime/issues/507)·[#509](https://github.com/eGovFramework/egovframe-runtime/issues/509)·[#511](https://github.com/eGovFramework/egovframe-runtime/issues/511)·[#513](https://github.com/eGovFramework/egovframe-runtime/issues/513)은 모두 열려 있고 댓글은 각각 0건입니다.
- [포크 검사](https://api.github.com/repos/leejongyoung/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-runs?filter=all)의 `total_count=171`은 세 시도 각각 57개 작업이 표시된 결과입니다. 서로 다른 조합 171개가 아닙니다. [포크 커밋 상태](https://api.github.com/repos/leejongyoung/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/status)와 공식 HEAD·임시 병합의 커밋 상태는 모두 0건입니다. 집계 `pending`은 실행 중이라는 근거가 아닙니다. [PR 상태](review-497.md#두-pr의-조회-기록-대조)와 [작업별 결과](ci-508.md#포크-작업의-오프라인-대조)를 따로 대조합니다.

## 어느 커밋의 결과인가

| 제출 순서 | 변경과 해석 |
| --- | --- |
| [① `51648a7a`](https://github.com/leejongyoung/egovframe-runtime/commit/51648a7a52780418b5bdb37b1dafd69b5206bde0) | Java 17 타깃을 유지하고 JDK 25·수동 실행·CI용 센터 저장소를 추가했습니다. [초기 Windows Batch 실패](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52115592157/attempts/2)는 이 시점의 결과입니다. |
| [② `82b46204`](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/82b462044413e74eb33602c661b5c019cb277cc6) | `DefaultItemWriter`와 Batch·Foundation·MVC 시험을 수정했습니다. [앞선 개별 변경을 합친 시점](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8144014887)이며 #497의 시험 복구는 포함하지 않았습니다. |
| [③ `c1b442d8`](https://github.com/leejongyoung/egovframe-runtime/commit/c1b442d853d5cbb67055bed00a5016a3fe84798e) | `ci.yml`의 결과 보고에서 누락·취소·실패를 구분했습니다. ②의 제품 코드·실행 조건·매트릭스는 그대로입니다. **아래 단독 결과는 ③ 기준**입니다. |

## 공식 검사와 포크 단독 실행

공식 검사 묶음(`check-suites`)도 [제출 HEAD](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-suites)·[임시 병합](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/check-suites) 각각 0건이고 제출 커밋의 GraphQL `statusCheckRollup`은 `null`입니다.

공식 저장소에서 HEAD의 [검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-runs)·[커밋 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/status)·[실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e)과 [임시 병합 SHA](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508) `d27a442d`의 [검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/check-runs)·[커밋 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/status)·[실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=d27a442d732e5ae239667e14182576e965f515d7)은 모두 0건입니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)의 자동 실행 대상은 `main`이 아니라 `contribution`입니다. 검사 부재를 성공이나 차단 사유로 단정하지 않습니다.

[임시 병합 커밋](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/commits/d27a442d732e5ae239667e14182576e965f515d7)의 두 부모는 위 기준과 제출 HEAD이며, [제출본](https://api.github.com/repos/leejongyoung/egovframe-runtime/git/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e)과 트리가 같습니다(`37081cd78930d817ac2c0c6b36914e4d46ab0ea5`). [제출 CI](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L4-L9)도 수동 실행만 추가하고 `pull_request.branches`는 그대로입니다. [GitHub의 대상 브랜치 조건](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow#using-filters-to-target-specific-branches-for-pull-request-events)상 `main` 대상인 이 PR은 자동 실행 범위 밖입니다. 소스가 같아도 포크의 수동 실행은 공식 검사로 등록되지 않습니다.

[같은 SHA의 포크 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e)은 `ci/33-matrix-report`의 [수동 실행 52410445962](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962) 1건이며 세 시도 모두 `failure`입니다. **실행 중 실패는 Ubuntu BOM 조회 1건, 러너 배정 전 취소는 macOS 16건**입니다. Windows 시험은 세 JDK 모두 통과했습니다. 아래는 기존 시도별 작업 API에 표시된 57개 작업의 **성공 / 실패 / 취소** 수입니다. [패키징](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L24-L43)은 3개 OS × JDK 17·21·25 × 5개 배포판, [시험](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L120-L138)은 같은 OS·JDK에서 Temurin만 사용합니다.

| 시도 · 시작 시각(12월 29일 KST) | 패키징 45 | Temurin 시험 9 | CodeQL·보고서 2개 |
| --- | ---: | ---: | ---: |
| [1차 08:41](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1/jobs?per_page=100) | 37 / 1 / 7 | 9 / 0 / 0 | 3 / 0 / 0 |
| [2차 09:36](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2/jobs?per_page=100) | 41 / 0 / 4 | 8 / 0 / 1 | 3 / 0 / 0 |
| [3차 10:14](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3/jobs?per_page=100) | 42 / 0 / 3 | 8 / 0 / 1 | 3 / 0 / 0 |

**3차에 새로 성공한 패키징은 1개입니다.** [2차](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2) 37개와 [3차](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3) 41개는 해당 시도 시작 전에 이미 끝났습니다. 작업 ID가 달라도 직전 시도와 조합명·시작 및 종료 시각·러너 ID가 일치했습니다. 따라서 패키징 성공은 37 + 4 + 1 = 42개 조합이며 표의 행끼리 합산하지 않습니다.

[보고서 코드](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L65-L104)는 작업별 최신 결과(`filter: 'latest'`)를 집계합니다. 3차 [패키징 보고서](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/artifacts/18105380678)와 [시험 보고서](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/artifacts/18103809243) 모두 예정 수와 조회 수는 같지만 `전체 성공 미확인`입니다.

### 실패와 취소의 구분

- **Ubuntu Corretto 21 패키징 실패 1건.** [1차 로그](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120911907)에서 `maven cache is not found` 이후 [루트 POM](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/pom.xml#L508-L542)의 Spring Framework `6.2.19-egov.2`·Security `6.5.11-egov.2`·Batch `5.2.6-egov.2`·Integration `6.5.10-egov.2` BOM 4개 모두 `maven.egovframe.go.kr:443` 연결 시간 초과로 해석하지 못했습니다. 컴파일·시험 전 오류입니다. [2차 로그](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162147142928)는 같은 Corretto `21.0.13+1.2`와 명령에서 `Cache restored successfully` 후 `BUILD SUCCESS`입니다. 빈 캐시에서 다운로드가 복구됐다는 근거는 아닙니다.
  - 두 로그의 이미지도 `ubuntu-26.04` / `20261214.36.1`로 같습니다. 1차 08:42:14 KST `Scanning for projects...` → 08:42:55 `Non-resolvable import POM`·`Connect timed out`·종료 코드 1, 2차 09:36:25 캐시 복원 → 09:37:16 프로젝트 34개 성공입니다. 캐시 미적중은 빈 로컬 저장소를 보증하지 않고 `-U`를 사용한 2차도 네 BOM의 재전송을 입증하지 않습니다.
- **같은 시각의 Ubuntu 대조군.** 1차 [Corretto 17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120911821)·[Corretto 25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120911818)·[Temurin 21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120912003)도 Maven 캐시를 찾지 못했지만 같은 명령으로 성공했습니다. `setup-java`가 전송 로그를 생략해(`-ntp`) 네 파일의 다운로드 경로까지는 확인할 수 없습니다. 센터 전체 장애나 Corretto 21 자체 결함으로 단정하지 않습니다.
- **macOS 취소 16건(패키징 14·시험 2).** 모두 `runner_id=0`, 러너 이름 없음, 실행 단계 0개입니다. 16건 각각의 검사 주석에 호스팅 러너가 여러 시도 후에도 작업을 받지 못했다는 오류와 macOS arm64 용량 제약으로 대기가 길어질 수 있다는 안내가 함께 있습니다([1차](https://api.github.com/repos/leejongyoung/egovframe-runtime/check-runs/162120911974/annotations)·[2차](https://api.github.com/repos/leejongyoung/egovframe-runtime/check-runs/162155818993/annotations)·[3차](https://api.github.com/repos/leejongyoung/egovframe-runtime/check-runs/162164835640/annotations) 예시). 주석의 `failure`는 작업 결론 `cancelled`와 구별합니다. JDK 설치나 Maven 실행까지 진행된 작업이 아닙니다.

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

아래 사례 수와 위 오류 원인은 **이전 로그·작성자 기록**에서 가져왔습니다. 이번 작업 목록 조회로 사례별 결과를 다시 검증한 것은 아닙니다. 공식 `main` 대상의 이 변경은 [Beta-2 대조군](../verification/runtime/controls/windows-batch.md)이나 Boot 4 스타터의 시험 결과가 아닙니다.

- [작성자 검증](https://github.com/leejongyoung/egovframe-runtime/issues/33#issuecomment-8170663897): 별도 macOS arm64·Maven 3.9.16에서 같은 SHA로 Zulu 17.0.21.1, Corretto 21.0.13.1, Temurin 21.0.13.1 각각 34/34 프로젝트 성공입니다. `-Dmaven.test.skip=true`를 사용한 패키징이며 호스팅 성공 수나 시험 실적에 더하지 않습니다.
- [단독 1차 시험](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1)은 [외부 DB 모듈 4개](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L11-L14)를 제외했습니다. 9개 로그에서 시험 클래스별 행을 빼고 모듈 요약 24개씩을 다시 합산했습니다. Windows [17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066304)·[21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066294)·[25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066308)는 각각 3,104건 중 3,096건 통과·8건 건너뜀, Ubuntu·macOS는 각각 3,099건 통과·5건 건너뜀입니다. 모두 실패·오류 0건입니다.
- [#497](review-497.md)로 복구한 36건을 포함하는 [이전 통합 검증 `f5c19c27`](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2)은 `d2ff8957` + `82b46204`입니다. [후속 Windows 대조 `490580de`](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145/attempts/1)는 `2d30f4c4` + `c1b442d8`입니다. [Windows 3,132건 통과](../verification/platform.md#공개-비교-자료--별도-제품-시험)는 두 PR을 함께 적용한 결과이며 #508 단독 실적이 아닙니다.

## 다음 대응

**문의별 답변안 · 미게시** — 새 요청이 있을 때 해당 대화에 필요한 내용만 [별도 승인](approval.md) 대상으로 검토합니다.

- **공식 검사가 왜 없나요?** “`main` 대상인 이 PR은 [현재 CI의 `contribution` 조건](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)에 해당하지 않습니다. 제출 SHA의 포크 실행은 공식 검사로 간주하지 않았습니다. 공식 실행이 필요하다면 허용하시는 대상 브랜치와 실행 방법을 알려 주시겠습니까?”
- **실패한 매트릭스를 어떻게 확인하나요?** “`c1b442d8` 단독 [1차 시험](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1)은 9/9 성공했지만 Ubuntu Corretto 21 패키징은 센터 BOM 연결 시간이 초과됐고 다음 성공은 캐시 복원 후입니다. [3차](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3) 패키징 42/45·시험 8/9는 전체 통과가 아닙니다. 빈 저장소에서 네 BOM 전송 확인과 세 번 모두 미배정인 macOS Zulu 17·Corretto 21·Temurin 21 패키징을 별도 확인하는 범위로 충분한지, 같은 시도의 전체 결과가 필요한지 알려 주시겠습니까?”

[기존 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721)에 단독 결과가 있어 추가 게시나 재실행은 하지 않았습니다. 답변 전 기준·HEAD·임시 병합 SHA와 리뷰·공식 검사를 다시 확인합니다. HEAD가 달라지면 이전 실행을 새 커밋의 결과로 쓰지 않습니다.

### 검증 요청이 있을 때의 최소 CI 계획

제출 워크플로에는 조합 선택 입력이 없습니다. [포크 전용 실행안과 판정 기준](ci-508.md)에 따라 Ubuntu Corretto 21은 빈 저장소에서 네 BOM 전송과 패키징을, 호스팅 macOS arm64는 성공 기록이 없는 세 조합의 러너 배정과 패키징을 확인합니다. **정규 CI나 공식 검사 대신 쓰지 않습니다.** 공식 `main` 검사까지 필요하다면 유지관리자에게 대상 브랜치와 허용된 실행 방법부터 확인하고, 제출 브랜치·PR 대상·권한은 변경하지 않습니다.

**한 시도 전체 성공이 요구되면** 위 진단과 별도로 제출 SHA의 정규 CI에서 패키징 45개·시험 9개가 해당 시도 시작 후 모두 실행돼 통과하고 보고서 두 개·CodeQL도 성공해야 합니다. 이전 성공을 물려받은 집계로 대신하지 않습니다.

### 2026-12-30 미착수 그룹 재실행

공개 상태를 다시 조회했다. 열림이고 공식 댓글 0건이다. 저장소에서 센터 문의의 접수·회신 근거를 찾지 못한 상태는 그대로다.
