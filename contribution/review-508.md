# 실행환경 PR #508 검토 — JDK 25와 Windows 호환성

**2026-12-29 14:31–14:34 KST 재조회 — [공식 #508](https://github.com/eGovFramework/egovframe-runtime/pull/508)은 리뷰 대기 중이며 [HEAD `c1b442d8`](https://api.github.com/repos/eGovFramework/egovframe-runtime/git/ref/pull/508/head)에 공식 검사는 없습니다.** [같은 SHA의 포크 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e)은 1건이고 세 시도 모두 `failure`입니다. **실행 단계에서 실패한 작업은 Ubuntu의 BOM 조회 1건**입니다. macOS 16건은 러너 배정 전에 취소됐고 Windows 시험은 세 JDK 모두 통과했습니다. 두 문제를 구분해 확인하되 제출 코드를 바꾸거나 시험을 줄일 근거는 없습니다.

- 공식 `main` [89b47b26](https://github.com/eGovFramework/egovframe-runtime/commit/89b47b26edfc57d2033fe04412ddd9e45960fd31) ← `leejongyoung:upstream-submit-19` [c1b442d8](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e). 열림·초안 아님·충돌 없음(`MERGEABLE`)이지만 리뷰가 필요해 병합 차단 중입니다(`REVIEW_REQUIRED`, `BLOCKED`).
- [제출 리뷰](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/reviews), [코드 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/comments), [지정 검토자](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508/requested_reviewers)는 각각 0건입니다. [대화 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/508/comments) 5건 모두 작성자 글이며 [마지막 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721)은 10:50 KST입니다.

## 어느 커밋의 결과인가

| 제출 순서 | 변경과 해석 |
| --- | --- |
| [① `51648a7a`](https://github.com/leejongyoung/egovframe-runtime/commit/51648a7a52780418b5bdb37b1dafd69b5206bde0) | Java 17 타깃을 유지하고 JDK 25·수동 실행·CI용 센터 저장소를 추가했습니다. [초기 Windows Batch 실패](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52115592157/attempts/2)는 이 시점의 결과입니다. |
| [② `82b46204`](https://github.com/eGovFramework/egovframe-runtime/pull/508/commits/82b462044413e74eb33602c661b5c019cb277cc6) | `DefaultItemWriter`와 Batch·Foundation·MVC 시험을 수정했습니다. [앞선 개별 변경을 합친 시점](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8144014887)이며 #497의 시험 복구는 포함하지 않았습니다. |
| [③ `c1b442d8`](https://github.com/leejongyoung/egovframe-runtime/commit/c1b442d853d5cbb67055bed00a5016a3fe84798e) | `ci.yml`의 결과 보고에서 누락·취소·실패를 구분했습니다. ②의 제품 코드·실행 조건·매트릭스는 그대로입니다. **아래 단독 결과는 ③ 기준**입니다. |

## 공식 검사와 포크 단독 실행

공식 저장소에서 HEAD의 [검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/check-runs)·[커밋 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/c1b442d853d5cbb67055bed00a5016a3fe84798e/status)·[실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=c1b442d853d5cbb67055bed00a5016a3fe84798e)과 [임시 병합 SHA](https://api.github.com/repos/eGovFramework/egovframe-runtime/pulls/508) `d27a442d`의 [검사](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/check-runs)·[커밋 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/d27a442d732e5ae239667e14182576e965f515d7/status)·[실행](https://api.github.com/repos/eGovFramework/egovframe-runtime/actions/runs?head_sha=d27a442d732e5ae239667e14182576e965f515d7)은 모두 0건입니다. [기준 CI](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/.github/workflows/ci.yml#L4-L8)의 자동 실행 대상은 `main`이 아니라 `contribution`입니다. 검사 부재를 성공이나 차단 사유로 단정하지 않습니다.

[포크 실행 52410445962](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962)는 `ci/33-matrix-report`에서 [같은 SHA로 수동 실행](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962)했습니다. 아래는 시도별 작업 API에 표시된 57개 작업의 **성공 / 실패 / 취소** 수입니다. [패키징](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L24-L43)은 3개 OS × JDK 17·21·25 × 5개 배포판, [시험](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L120-L138)은 같은 OS·JDK에서 Temurin만 사용합니다.

| 시도 · 시작 시각(12월 29일 KST) | 패키징 45 | Temurin 시험 9 | CodeQL·보고서 2개 |
| --- | ---: | ---: | ---: |
| [1차 08:41](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1/jobs?per_page=100) | 37 / 1 / 7 | 9 / 0 / 0 | 3 / 0 / 0 |
| [2차 09:36](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2/jobs?per_page=100) | 41 / 0 / 4 | 8 / 0 / 1 | 3 / 0 / 0 |
| [3차 10:14](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3/jobs?per_page=100) | 42 / 0 / 3 | 8 / 0 / 1 | 3 / 0 / 0 |

**3차에 새로 성공한 패키징은 1개입니다.** [2차](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/2) 37개와 [3차](https://api.github.com/repos/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/3) 41개는 해당 시도 시작 전에 이미 끝났습니다. 작업 ID가 달라도 직전 시도와 조합명·시작 및 종료 시각·러너 ID가 일치했습니다. 따라서 패키징 성공은 37 + 4 + 1 = 42개 조합이며 표의 행끼리 합산하지 않습니다.

[보고서 코드](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L65-L104)는 작업별 최신 결과(`filter: 'latest'`)를 집계합니다. 3차 [패키징 보고서](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/artifacts/18105380678)와 [시험 보고서](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/artifacts/18103809243) 모두 예정 수와 조회 수는 같지만 `전체 성공 미확인`입니다.

### 실패와 취소의 구분

- **Ubuntu Corretto 21 패키징 실패 1건.** [1차 로그](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162120911907)에서 `maven cache is not found` 이후 [루트 POM](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/pom.xml#L508-L542)의 Spring Framework `6.2.19-egov.2`·Security `6.5.11-egov.2`·Batch `5.2.6-egov.2`·Integration `6.5.10-egov.2` BOM 4개 모두 `maven.egovframe.go.kr:443` 연결 시간 초과로 해석하지 못했습니다. 컴파일·시험 전 오류입니다. [2차 로그](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162147142928)는 같은 Corretto `21.0.13+1.2`와 명령에서 `Cache restored successfully` 후 `BUILD SUCCESS`입니다. 빈 캐시에서 다운로드가 복구됐다는 근거는 아닙니다.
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

- [작성자 검증](https://github.com/leejongyoung/egovframe-runtime/issues/33#issuecomment-8170663897): 별도 macOS arm64·Maven 3.9.16에서 같은 SHA로 Zulu 17.0.21.1, Corretto 21.0.13.1, Temurin 21.0.13.1 각각 34/34 프로젝트 성공입니다. `-Dmaven.test.skip=true`를 사용한 패키징이며 호스팅 성공 수나 시험 실적에 더하지 않습니다.
- [단독 1차 시험](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/attempts/1)은 [외부 DB 모듈 4개](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L11-L14)를 제외했습니다. 9개 로그에서 시험 클래스별 행을 빼고 모듈 요약 24개씩을 다시 합산했습니다. Windows [17](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066304)·[21](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066294)·[25](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52410445962/job/162138066308)는 각각 3,104건 중 3,096건 통과·8건 건너뜀, Ubuntu·macOS는 각각 3,099건 통과·5건 건너뜀입니다. 모두 실패·오류 0건입니다.
- [#497](review-497.md)로 복구한 36건을 포함하는 [이전 통합 검증 `f5c19c27`](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52251084035/attempts/2)은 `d2ff8957` + `82b46204`입니다. [후속 Windows 대조 `490580de`](https://github.com/leejongyoung/egovframe-runtime/actions/runs/52439804145/attempts/1)는 `2d30f4c4` + `c1b442d8`입니다. [Windows 3,132건 통과](../verification/platform.md#공개-비교-자료--별도-제품-시험)는 두 PR을 함께 적용한 결과이며 #508 단독 실적이 아닙니다.

## 다음 대응

**문의 시 답변안 · 미게시** — “제출본 `c1b442d8` 단독으로 포크 1차 시험 9개가 모두 통과했습니다. 다만 Ubuntu Corretto 21 패키징은 센터 BOM 조회 중 연결 시간이 초과됐고, 다음 성공은 캐시를 복원한 결과입니다. macOS 패키징 세 조합은 세 차례 모두 러너가 배정되지 않았습니다. 3차의 42/45와 8/9는 전체 통과가 아닙니다. 필요하면 빈 저장소에서의 의존성 해석과 미배정 세 조합의 패키징을 따로 확인하겠습니다.”

[기존 댓글](https://github.com/eGovFramework/egovframe-runtime/pull/508#issuecomment-8170936721)에 단독 결과가 있어 추가 게시나 재실행은 하지 않았습니다. 답변 전 기준·HEAD·임시 병합 SHA와 리뷰·공식 검사를 다시 확인합니다. HEAD가 달라지면 이전 실행을 새 커밋의 결과로 쓰지 않습니다.

### 검증 요청이 있을 때의 최소 CI 계획

제출 워크플로에는 조합 선택 입력이 없습니다. 별도 검증이 승인되면 [포크](fork.md)의 진단용 워크플로에서 **검증 설정 커밋과 체크아웃할 제출 SHA를 따로 기록**하고 `c1b442d853d5cbb67055bed00a5016a3fe84798e`를 고정합니다. 아래 네 작업은 제출 CI 전체를 다시 돌린 결과가 아닙니다.

1. **Ubuntu Corretto 21 한 건.** `ubuntu-latest`에서 Corretto `21.0.13+1.2`와 [CI 설정](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/maven-settings.xml#L4-L22)을 유지합니다. `setup-java` 캐시를 사용하지 않고 `show-download-progress: true`로 전송을 기록합니다. 아래처럼 비어 있는 전용 저장소를 지정해 네 BOM을 `egovframe`에서 실제로 받고 `verify`까지 성공하는지 따로 판정합니다. 시간 초과가 반복되면 시각·저장소 ID·좌표를 남겨 접근 문제로 분리합니다. BOM 교체나 무조건 재시도로 가리지 않습니다.

   ```sh
   repo=$(mktemp -d "$RUNNER_TEMP/m2-508.XXXXXXXX") || exit 1
   mvn -B -s .github/maven-settings.xml -Dfile.encoding=UTF-8 \
     -Duser.timezone=Asia/Seoul -Dmaven.repo.local="$repo" \
     -U -Dmaven.test.skip=true verify
   ```

2. **호스팅 macOS arm64 세 건.** 대기 상황이 나아지면 `macos-latest`에서 Zulu 17·Corretto 21·Temurin 21만 `matrix.include`로 지정하고 `max-parallel: 1`로 순차 실행합니다. [제출 패키징 명령](https://github.com/leejongyoung/egovframe-runtime/blob/c1b442d853d5cbb67055bed00a5016a3fe84798e/.github/workflows/ci.yml#L34-L43)을 그대로 사용해 러너 아키텍처·JDK 버전과 34개 프로젝트의 `verify` 결과를 남깁니다. 다시 미배정이면 미확인으로 두고 로컬 결과로 채우지 않습니다. 3차에만 빠진 Temurin 17 시험은 이미 두 번 통과해 이 범위에서 제외합니다.

**한 시도 전체 성공이 요구되면** 위 진단과 별도로 제출 SHA의 정규 CI에서 패키징 45개·시험 9개가 해당 시도 시작 후 모두 실행돼 통과하고 보고서 두 개·CodeQL도 성공해야 합니다. 이전 성공을 물려받은 집계로 대신하지 않습니다.
