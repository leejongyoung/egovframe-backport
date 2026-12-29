# 주간 예약 실행과 실패 알림

[Weekly health](../.github/workflows/weekly-health.yml)는 월요일 **13:17 KST**(04:17 UTC)에 비공개 저장소 `leejongyoung/egovframe-backport`의 `main`에서 아래 네 워크플로의 **현재 활성 상태와 최근 2주 예약**을 점검한다. 점검이 한 주 빠져도 다음 주에 직전 주의 누락·실패가 드러난다. [점검 실행 목록](https://github.com/leejongyoung/egovframe-backport/actions/workflows/weekly-health.yml)의 **Summary**에서 예약·생성 시각, 실행 링크와 시도 번호, 실패·누락 작업을 확인한다.

| 월요일 KST | 필수 작업 | 실행 성공 후 별도로 읽을 자료 |
| --- | --- | --- |
| 07:17 [상위 프로젝트 관측](../.github/workflows/upstream.yml) | `observe` | [관측 자료](weekly.md)의 변경·조회 불가 경고 |
| 08:27 [Spring 권고](../.github/workflows/advisories.yml) | `disclosures` | `review.csv`와 [공급자 근거](../advisories/evidence.md) |
| 09:17 [Java 검증](../.github/workflows/verification.yml) | [JDK 표](jdks.csv)의 제외 항목을 뺀 7개 작업과 `matrix-report` | [시험 집계](summary.md)와 [예약 보관본](retention.md) |
| 09:47 [웹 예제](../.github/workflows/web-sample.yml) | `board` | `line51` [화면 보고서](web-sample/report.md). `line43`은 수동 전용 |

## 판정과 대응

- **현재 활성 상태:** [워크플로 정보](https://docs.github.com/en/rest/actions/workflows#get-a-workflow)의 `state`가 네 건 모두 `active`여야 한다. 최근 실행이 전부 성공해도 이후 비활성화·삭제되거나 상태를 확인할 수 없으면 통과하지 않는다. 이때 예약 표의 과거 성공은 그대로 두고 표 아래에 해당 워크플로 링크를 표시한다. `main`의 파일·예약 정의와 비활성 사유를 확인한다. 점검 도구는 설정을 바꾸지 않는다.
- 각 예약 시각부터 다음 예약 직전까지를 한 주로 본다. 조회 시각까지 생성된 `schedule` 중 `created_at`이 가장 늦은 실행을 고른다. `push`, `pull_request`, `workflow_dispatch`, 다른 브랜치와 전주 성공은 대신 쓰지 않는다. 시도 번호가 2 이상이면 최근 시도가 성공해도 최초 시도를 직접 확인한다.
- **생성 대기 / 예약 누락:** 해당 주 기록이 없으면 3시간까지는 대기로 구분하고 이후에는 누락으로 표시한다. 두 경우 모두 통과하지 않는다. 워크플로 링크에서 `main`의 예약 정의, 활성 상태, [GitHub Actions 장애](https://www.githubstatus.com/)를 확인하고 지연 시 다시 조회한다. 기록 부재만으로 미실행·삭제·지연을 구별할 수 없다.
- **실패 / 미완료 / 작업 누락:** 실행과 필수 작업 모두 `completed`와 `success`여야 한다. 실행 링크에서 실패 단계, 러너 배정·승인 대기, 취소·건너뜀과 작업 이름을 확인한다. 예상 밖 작업과 중복도 통과시키지 않는다. 의도한 일정·작업 변경이면 [점검 도구](../tools/weekly_health.py)의 예약표와 필수 작업도 같이 수정한다. 작업 안의 조건부 단계, 경고와 산출물 내용은 이 판정에 포함되지 않는다.
- **목록 미확인:** 접근 권한, 인증, API 제한과 응답 완전성을 확인한다. 한 목록은 100건까지 읽고 `total_count`와 다르면 통과시키지 않는다. 작업의 `run_id`나 `run_attempt`가 빠지거나 선택한 실행·시도와 다르면 그 작업 목록을 신뢰하지 않는다. 수동 재실행은 별도 승인 대상이며 이 점검은 실행을 요청하지 않는다.

## GitHub 기본 알림

한 건이라도 확인이 필요하면 요약을 남기고 작업을 실패시켜 Actions 오류 주석과 실패 알림을 사용한다. 담당자는 [알림 설정](https://github.com/settings/notifications)의 **System → Actions**에서 **On GitHub** 또는 **Email**, 필요하면 **Only notify for failed workflows**를 선택하고 저장한다([설정 안내](https://docs.github.com/en/subscriptions-and-notifications/how-tos/managing-github-actions-notifications)). [예약 알림은 cron 구문을 마지막으로 수정한 사용자에게 간다](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). 전원 수신이나 외부 전송을 보장하지 않는다.

점검 자체도 GitHub 예약이라 지연·누락될 수 있다. 월요일 오후에 점검 기록이 없다면 아래 명령으로 직접 조회한다. `--weeks`는 최근 1~4주를 지정한다. 로컬 기본값은 1주, 주간 점검은 2주이므로 같은 실패가 다음 주에도 표시될 수 있다.

기록이 비면 워크플로의 `created_at`을 대조한다. 등록 **전** 시각은 성공도 누락도 아니므로 분모에서 뺀다. 등록 시각을 읽지 못하면 누락으로 단정하지 않는다. 등록일은 기존 워크플로에 나중에 예약을 추가한 날과 다를 수 있다.

2026-12-29 13:26 KST에 `--online --weeks 2`로 조회한 네 워크플로는 모두 `active`이고 같은 날 등록됐다. 12월 21일·28일의 8건은 모두 등록 전이어서 점검 대상이 없었다(종료 코드 1). [세 작업](weekly.md)과 [웹 검증 #1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52440505610)은 모두 수동 실행이다. 첫 예약 대상은 **2027-01-04**다. 예약 실행과 실제 알림 수신은 별도로 확인해야 한다.

## 로컬 조회와 오프라인 재현

저장소 루트에서 Python 3.12로 실행한다. **실제 조회는 `--online`을 명시할 때만** 인증된 `gh api`로 워크플로 정보, [실행 목록](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow)과 [해당 시도의 작업 목록](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt)을 GET 한다. Actions에서는 `contents: read`, `actions: read` 및 해당 단계의 내장 `github.token`만 사용한다. 별도 비밀값, 로그 다운로드, 댓글·이슈 등록이나 외부 알림 서비스는 필요 없다.

```sh
python3 -m tools.weekly_health --online
python3 -m tools.weekly_health --online --weeks 2
```

다음은 실제 기록이 아닌 **오프라인 예시**다. `now`는 시간대가 있는 조회 시각, `state`와 `runs`는 파일명별 현재 상태와 실행 응답, `jobs`는 선택한 실행 ID별 해당 시도의 작업 응답이다. 등록 전 예약을 제외하려면 최상위 `created_at`에 파일명별 등록 시각을 넣는다. 이 예시는 상위 관측만 성공하고 나머지 3건은 예약 누락으로 종료 코드 1을 반환한다. 파일·JSON·기준 시각 오류 또는 잘못된 인수는 2, 전부 성공하면 0이다.

```sh
mkdir -p build/phase8/34
cat > build/phase8/34/weekly.json <<'JSON'
{
  "now": "2027-01-04T13:17:00+09:00",
  "state": {
    "upstream.yml": "active", "advisories.yml": "active",
    "verification.yml": "active", "web-sample.yml": "active"
  },
  "runs": {
    "upstream.yml": {"total_count": 1, "workflow_runs": [
      {"id": 1, "run_attempt": 1, "event": "schedule", "head_branch": "main",
       "created_at": "2027-01-03T22:19:00Z", "status": "completed", "conclusion": "success"}
    ]},
    "advisories.yml": {"total_count": 0, "workflow_runs": []},
    "verification.yml": {"total_count": 0, "workflow_runs": []},
    "web-sample.yml": {"total_count": 0, "workflow_runs": []}
  },
  "jobs": {
    "1": {"total_count": 1, "jobs": [
      {"run_id": 1, "run_attempt": 1, "name": "observe", "status": "completed", "conclusion": "success"}
    ]}
  }
}
JSON
python3 -m tools.weekly_health --input build/phase8/34/weekly.json
```
