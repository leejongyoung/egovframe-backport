# Actions 사용량과 비용의 확인 범위

**2026-12-30 01:00 KST 조회 · 비공개 · HOLD.** [PR #14](https://github.com/leejongyoung/egovframe-backport/pull/14)와 병합 직후 `main`의 작업 20개 중 **실행 0개, 결제·한도 문제로 미시작 19개, 조건상 건너뜀 1개**다. 네 실행의 `failure`는 코드나 시험의 실패를 뜻하지 않는다. 호스팅 검증도 통과하지 않았다. [차단 사유와 재개 조건](ci-costs.md)을 확인하기 전에는 재시도하지 않는다.

## PR #14와 병합 직후 main

GitHub에서 PR의 `head.sha`와 `merge_commit_sha`로 조회한 실행은 각각 2개다. 네 실행 모두 **시도 1**, `completed / failure`다. 아래 시각은 2026-12-29 KST다.

- `pull_request` · PR #14: `10b277b84cedc9c128995e1279701cd94d0a0daf`
- `push` · `main`: `729176a9af4f7047f448d35bfac1941ad7bb8f5c` (23:07:50 병합)

| 실행 | 생성 시각 | 실행 / 미시작 / 건너뜀 | 미시작 작업의 API 시각 차 합계(초) |
| --- | ---: | ---: | ---: |
| [PR #14 Catalog 52537589571](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537589571/attempts/1) | 23:07:15 | 0 / 1 / 0 | 3 |
| [PR #14 Java 52537589367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537589367/attempts/1) | 23:07:15 | 0 / 9 / 0 | 50 |
| [main Catalog 52537703562](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537703562/attempts/1) | 23:07:53 | 0 / 1 / 0 | 2 |
| [main Java 52537703529](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537703529/attempts/1) | 23:07:53 | 0 / 8 / 1 | 55 |

실패 19개 모두 `runner_id=0`, `runner_group_id=0`, 단계 0개다. `completed_at − started_at` 합계 **110초**(PR 53초, main 57초)는 러너 사용량에서 제외했다. 미확인 작업 0개, **집계 대상 러너 시간 0초**이며 실제 실행 구간과 청구액은 알 수 없다.

[main의 select-java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537703529/job/162547136955)만 [PR 전용 조건](https://github.com/leejongyoung/egovframe-backport/blob/729176a9af4f7047f448d35bfac1941ad7bb8f5c/.github/workflows/verification.yml#L22-L23)으로 `skipped`다. PR의 `select-java`는 차단됐고 두 실행 모두 Java 행렬 7개와 `matrix-report`가 등록됐지만 시작되지 않았다.

## PR #13과 병합 직후 main

GitHub에서 PR의 `head.sha`와 `merge_commit_sha`를 각 실행의 이벤트·`head_sha`와 대조했다. 모두 **시도 1**, `completed / failure`다.

- `pull_request` · PR #13: `becebe4b538606a19dc9a425a933e23f4a535b40`
- `push` · `main`: `d9c0325c96dceb358dbef2c7f2617e2653753cb4` (21:51:40 KST 병합)

| 실행 | 생성 시각(KST) | 실행 / 미시작 / 건너뜀 | 미시작 작업의 API 시각 차 합계(초) |
| --- | ---: | ---: | ---: |
| [PR #13 Catalog 52524479804](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524479804/attempts/1) | 21:51:31 | 0 / 1 / 0 | 2 |
| [PR #13 Java 52524479816](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524479816/attempts/1) | 21:51:31 | 0 / 9 / 0 | 55 |
| [main Catalog 52524511508](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524511508/attempts/1) | 21:51:43 | 0 / 1 / 0 | 1 |
| [main Java 52524511506](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524511506/attempts/1) | 21:51:43 | 0 / 8 / 1 | 48 |

- 실패 19개는 모두 `runner_id=0`, `runner_group_id=0`, `steps=[]`다. 요청한 Ubuntu 라벨과 API 시각 차 **106초**(PR 57초, main 49초)는 러너 실행 근거가 아니다. 미확인 0개, **집계 대상 러너 시간 0초**이며 청구액은 미확인이다.
- [main의 select-java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524511506/job/162502062383)는 [PR 전용 조건](https://github.com/leejongyoung/egovframe-backport/blob/d9c0325c96dceb358dbef2c7f2617e2653753cb4/.github/workflows/verification.yml#L22-L24)으로 `skipped`다. 러너·그룹 ID가 `null`이고 단계가 없다. 시작 21:51:44, 종료 21:51:43 KST로 역전된 시각은 그대로 보존하되 차이를 계산하지 않는다. 차단 건수에도 넣지 않는다.
- PR에서는 `select-java`도 차단됐다. 문서 전용 변경으로 판정한 것이 아니다. PR과 `main` 모두 Java 행렬 7개와 `matrix-report`가 등록됐지만 실행되지 않았다.

## PR #12와 병합 직후 main

[PR #12](https://github.com/leejongyoung/egovframe-backport/pull/12)와 병합 후 `main`의 이전 기록이다. 아래 네 실행은 모두 **시도 1**이며 워크플로와 모든 작업의 결론은 `failure`다.

- `pull_request` · PR #12: `44c69248246b9df9b2843afbab9031d5197c3da5`
- `push` · `main`: `c784dcea9b3300bc26c9f1e00081c484b74d1f85` (18:38:56 KST 병합)

| 실행 | 생성 시각(KST) | 실행 / 미시작 | 단계 합계 | 작업별 API 시각 차 합계(초) |
| --- | ---: | ---: | ---: | ---: |
| [PR #12 Catalog 52492937503](https://github.com/leejongyoung/egovframe-backport/actions/runs/52492937503/attempts/1) | 18:38:31 | 0 / 1 | 0 | 2 |
| [PR #12 Java 52492937732](https://github.com/leejongyoung/egovframe-backport/actions/runs/52492937732/attempts/1) | 18:38:31 | 0 / 8 | 0 | 47 |
| [main Catalog 52493010788](https://github.com/leejongyoung/egovframe-backport/actions/runs/52493010788/attempts/1) | 18:38:59 | 0 / 1 | 0 | 2 |
| [main Java 52493010769](https://github.com/leejongyoung/egovframe-backport/actions/runs/52493010769/attempts/1) | 18:38:59 | 0 / 8 | 0 | 52 |

모두 `runner_id=0`, `runner_group_id=0`, `steps=[]`다. 요청한 Ubuntu 라벨은 배정 증거가 아니다. `completed_at − started_at`의 합 **103초**(PR 49초, main 54초)는 러너 사용량에서 제외했다. 미시작 18개, 건너뜀 0개, 미확인 0개로 **집계 대상 러너 시간은 0초**다. 차단 사유는 시각이나 러너 ID가 아니라 [각 작업의 GitHub 체크 주석](ci-costs.md)에서 확인했다. 이 표는 월간 사용량이나 실제 청구액을 나타내지 않는다.

## 이전 비교 자료

[PR #11](https://github.com/leejongyoung/egovframe-backport/pull/11)의 검사 9개는 모두 러너 배정 전에 끝났다. 반면 [이전 원본·대조군·진단](actions.md)의 15개 작업은 실패한 작업까지 포함해 **9,430초(2시간 37분 10초)** 실행됐다. 아래 다섯 실행의 **시도 1**은 위 네 실행과 별도 집계다.

| 실행 | 실행 / 미시작 | 실행 구간(초) | 작업 누적(초) | 작업별 올림(분) |
| --- | ---: | ---: | ---: | ---: |
| [PR #11 Catalog](https://github.com/leejongyoung/egovframe-backport/actions/runs/52481443197/attempts/1) | 0 / 1 | — | 0 | 0 |
| [PR #11 Java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52481443308/attempts/1) | 0 / 8 | — | 0 | 0 |
| [원본](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | 6 / 0 | 887 | 3,740 | 65 |
| [시험 대조군](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | 6 / 0 | 903 | 3,774 | 67 |
| [추가 진단](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) | 3 / 0 | 692 | 1,916 | 33 |

- PR #11 커밋 `dce38f9e53357c799555befc10f5029e34705707`의 작업은 `failure`이며 시작·종료 시각 차가 합계 56초(3초·53초)다. 하지만 모두 `runner_id=0`, 그룹 없음, 단계 0개다. 당시 GitHub 경고도 같은 결제·한도 문제를 가리켰다. [로컬 대체 검증](https://github.com/leejongyoung/egovframe-backport/pull/11#issuecomment-8179466115)은 호스팅 성공이나 소비 시간으로 넣지 않았다.
- 이전 [실측 원장](runtime/native/runs.csv)의 세 실행과 시도·커밋이 같은 작업은 모두 `GitHub Actions` 그룹에서 러너가 배정되고 단계가 기록됐다. 이 중 14개는 실패했다. 아래 합산은 **자원 사용량**만 나타낸다. 서로 다른 시험 결과를 합쳐 성공으로 바꾸지 않는다.

| 러너 라벨 | 작업 | 작업 누적(초) | 작업별 올림(분) |
| --- | ---: | ---: | ---: |
| `macos-15-intel` | 5 | 3,847 | 67 |
| `windows-2025` | 6 | 3,545 | 62 |
| `ubuntu-24.04` | 4 | 2,038 | 36 |
| 합계 | 15 | 9,430 | 165 |

실행 구간은 측정한 작업 중 가장 이른 시작부터 가장 늦은 종료까지다. 누적은 작업마다 `completed_at − started_at`을 더하므로 병렬 시간도 각각 센다. 올림은 각 작업의 초를 60으로 나누고 올린 뒤 합한 **비교값**이다. macOS가 누적 시간은 가장 길지만 비용 순위는 알 수 없다. **165분은 청구 분이 아니며 미시작 9건도 0원 판정이 아니다.** [GitHub 청구 기준](https://docs.github.com/en/billing/concepts/product-billing/github-actions)에 따라 실제 청구를 확인하려면 권한 있는 관리자가 해당 기간의 러너별 적용 단가·포함량·할인·저장 비용 등을 사용 내역과 대조해야 한다. 계정·청구 자료는 조회하거나 변경하지 않았다.

## 재현

[집계 도구](../tools/actions_usage.py)는 `--online`에서만 `gh api`로 이 저장소의 [시도별 작업 목록](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt)을 GET 한다. Actions 읽기 권한이 필요하다. 작업 실행·재시도, 로그·산출물 다운로드, 결제 API 호출은 없다. `--save-input`은 선택 사항이다. 작업명·단계 내용·러너 이름·사용자 정의 라벨을 제외한 JSON만 `build/` 아래 새 파일에 보관한다. 기존 파일이 있으면 해당 `--online` 명령을 생략한다.

**PR #14와 main**: 두 커밋의 실행 목록에서 이벤트·시도·결론을 확인한다. 작업 목록을 새로 받을 때만 `mktemp`부터 `--save-input`까지 실행한다. 이미 받은 경우 `out`에 보관 디렉터리를 지정하고 마지막 명령만 실행한다. 기대값은 종료 0, 실행 0개·미시작 19개·건너뜀 1개·미확인 0개다.

```sh
repo=leejongyoung/egovframe-backport
gh api --method GET "repos/$repo/pulls/14" --jq '{head:.head.sha,base:.base.ref,merged_at,merge_commit_sha}'
for sha in 10b277b84cedc9c128995e1279701cd94d0a0daf 729176a9af4f7047f448d35bfac1941ad7bb8f5c; do
  gh api --method GET "repos/$repo/actions/runs?head_sha=$sha&per_page=100" \
    --jq '{total_count,runs:[.workflow_runs[] | {id,run_attempt,name,event,head_branch,head_sha,created_at,status,conclusion}]}'
done
mkdir -p build/phase15/31
out=$(mktemp -d build/phase15/31/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.actions_usage --online \
  --run 52537589571:1 --run 52537589367:1 --run 52537703562:1 \
  --run 52537703529:1 --save-input "$out/attempts.json"
mise exec python@3.12.16 -- python -B -m tools.actions_usage --input "$out/attempts.json"
```

**PR #13과 main**: PR·실행 메타데이터는 읽기 권한으로 대조한다. 저장한 작업 목록의 오프라인 집계도 종료 0, 미시작 19개·건너뜀 1개·미확인 0개여야 한다.

```sh
repo=leejongyoung/egovframe-backport
gh api --method GET "repos/$repo/pulls/13" --jq '{head:.head.sha,base:.base.ref,merged_at,merge_commit_sha}'
for run in 52524479804 52524479816 52524511508 52524511506; do
  gh api --method GET "repos/$repo/actions/runs/$run/attempts/1" \
    --jq '{id,run_attempt,name,event,head_branch,head_sha,created_at,status,conclusion}'
done
mise exec python@3.12.16 -- python -B -m tools.actions_usage --online \
  --run 52524479804:1 --run 52524479816:1 --run 52524511508:1 \
  --run 52524511506:1 --save-input build/phase14/01/attempts.json
mise exec python@3.12.16 -- python -B -m tools.actions_usage --input build/phase14/01/attempts.json
```

**PR #12와 main**: `--input`에는 도구가 저장한 `실행 ID:시도 번호`별 JSON을 넣는다. 마지막 명령은 각 시도에서 러너·그룹 ID와 단계 수가 모두 0인 실패 작업 수를 센다. 차례대로 1, 8, 8, 1이다.

```sh
mise exec python@3.12.16 -- python -B -m tools.actions_usage --online \
  --run 52492937503:1 --run 52492937732:1 --run 52493010788:1 \
  --run 52493010769:1 --save-input build/phase13/01/attempts.json
mise exec python@3.12.16 -- python -B -m tools.actions_usage --input build/phase13/01/attempts.json
jq -r 'to_entries | sort_by(.key)[] | [.key, .value.total_count,
  ([.value.jobs[] | select(.conclusion == "failure" and .runner_id == 0
    and .runner_group_id == 0 and .step_count == 0)] | length)] | @tsv' \
  build/phase13/01/attempts.json
```

**이전 비교 자료**:

```sh
mise exec python@3.12.16 -- python -B -m tools.actions_usage --online \
  --run 52481443197:1 --run 52481443308:1 --run 52468091367:1 \
  --run 52474598740:1 --run 52477356831:1 --save-input build/phase12/01/attempts.json
mise exec python@3.12.16 -- python -B -m tools.actions_usage --input build/phase12/01/attempts.json
```

오프라인 집계는 파일에 있는 모든 시도를 구분해 표시한다. 이전 [성공 여부 집계](actions.md)의 `actions.json`에는 시간과 러너 정보가 없어 대체할 수 없다. 로컬 JSON만으로 GitHub 출처가 증명되지는 않는다.

- **종료 0:** 제공된 작업의 분류가 끝났다. CI 통과를 뜻하지 않는다. 완료한 작업 중 러너 ID가 양수이고 단계와 양쪽 시각이 있는 작업만 실행 시간에 포함한다. 러너와 단계가 없는 명시적 건너뜀은 미시작과 구분한다.
- **종료 1:** 진행 중이거나 배정·단계·시각 근거가 불충분한 작업이 있다. 미확인 작업은 시간 합계에서 제외한다.
- **종료 2:** 인수·권한·입출력 오류, 빈 목록, 한 페이지(100개)로 완결되지 않는 응답, 출처·시도·커밋 충돌, 작업 ID 중복 또는 시각 역전 등으로 집계하지 않았다. 러너와 그룹이 배정되지 않고 단계가 없는 `completed / skipped` 작업만 시각 차를 계산하지 않아 역전을 허용한다.

### 2026-12-30 미착수 그룹 재실행

네 실행 상태를 `gh`로 다시 조회했다. 실패 19개·조건상 건너뜀 1개·러너 실행 0개로 위 표와 일치한다. 미시작 원인은 결제·지출 한도 그대로다. BILLING 정정 전에는 재시도하지 않는다.
