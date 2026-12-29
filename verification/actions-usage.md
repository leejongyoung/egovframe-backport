# Actions 사용량과 비용의 확인 범위

**2026-12-29 KST · 비공개 · HOLD.** [PR #12](https://github.com/leejongyoung/egovframe-backport/pull/12)와 병합 후 `main`의 작업은 각각 9개, **총 18개 모두 미시작**이다. GitHub Actions가 결제 실패 **또는** 지출 한도 문제로 시작을 차단했다. 어느 쪽인지는 미확인이다. 코드나 시험의 실패가 아니며 호스팅 검증을 통과한 것도 아니다.

## PR #12와 병합 직후 main

PR의 `head.sha`와 `merge_commit_sha`를 실행의 `head_sha` 및 이벤트와 대조했다. 아래 네 실행은 모두 **시도 1**이며 워크플로와 모든 작업의 결론은 `failure`다.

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
- **종료 2:** 인수·권한·입출력 오류, 빈 목록, 한 페이지(100개)로 완결되지 않는 응답, 출처·시도·커밋 충돌, 작업 ID 중복 또는 시각 역전 등으로 집계하지 않았다.
