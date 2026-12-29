# CI 소요 시간과 비용 · Phase 12-06

**2026-12-29 KST · 비공개 저장소 · HOLD.** 이전 [원본·대조군·진단](actions.md)의 호스팅 작업 15개는 합계 **157분 10초** 실행됐다. 작업별로 올리면 **165분**, 조회일의 표준 러너 단가로 환산하면 **USD 4.990**이다. **실제 청구액은 미확인**이다. [PR #11](https://github.com/leejongyoung/egovframe-backport/pull/11)의 9개 작업은 러너가 시작되지 않았다. 이 다섯 실행은 월 전체 사용량이나 Phase 12 변경 후의 실측이 아니다.

## 시도 1의 소요 시간

GitHub Actions의 `completed_at − started_at`을 작업별로 구했다. **경과**는 첫 러너 작업 시작부터 마지막 작업 종료까지다. **누적**은 병렬 작업도 각각 더한 시간이다. 둘 다 분:초이며 워크플로 생성부터 배정 전까지의 대기는 제외한다. 러너에서 실행한 실패 작업은 포함한다.

| 실행 · 시도 1 | 실행 / 전체 | 경과 | 누적 | 작업별 올림 분 (Linux / Windows / macOS) | 환산 USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| [원본 52468091367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | 6 / 6 | 14:47 | 62:20 | 16 / 22 / 27 | 1.990 |
| [대조군 52474598740](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | 6 / 6 | 15:03 | 62:54 | 20 / 19 / 28 | 2.046 |
| [진단 52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) | 3 / 3 | 11:32 | 31:56 | 0 / 21 / 12 | 0.954 |
| [PR #11 Java 52481443308](https://github.com/leejongyoung/egovframe-backport/actions/runs/52481443308/attempts/1) | 0 / 8 | — | — | — | — |
| [PR #11 Catalog 52481443197](https://github.com/leejongyoung/egovframe-backport/actions/runs/52481443197/attempts/1) | 0 / 1 | — | — | — | — |

- 세 네이티브 실행은 모두 워크플로 실패다. [시험 원장](runtime/native/runs.csv)에서 Maven 성공은 대조군 Linux Beta-2 한 작업뿐이다. 시간은 합쳐도 서로 다른 커밋의 시험 결과를 합쳐 판정하지 않는다.
- PR 두 실행의 `head_sha`는 `dce38f9e53357c799555befc10f5029e34705707`이다. Ubuntu를 요청한 작업마다 API 시각 차는 2~14초지만 러너 이름이 비어 있고 단계가 0개다. 9개 모두 체크 주석에 결제 실패 **또는** 지출 한도 문제로 시작하지 못했다고 나온다. 어느 쪽인지, 이후 해소됐는지는 알 수 없다. 시험 실패나 청구액 0으로 해석하지 않는다.

## OS별 환산과 한계

[GitHub 러너 단가·올림 규칙](https://docs.github.com/en/billing/reference/actions-runner-pricing)과 [Actions 과금 기준](https://docs.github.com/en/billing/concepts/product-billing/github-actions)을 2026-12-29에 조회했다. 비공개 저장소의 표준 x64 러너로 가정하고 **작업마다** `⌈초 / 60⌉ × OS별 분당 USD`를 더했다. 예를 들어 원본 Linux는 560초와 337초이므로 합계를 올린 15분이 아니라 10 + 6 = 16분이다.

| 러너 라벨 | 작업 | 누적 초 | 올림 분 | USD/분 | 환산 USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ubuntu-24.04` | 4 | 2,038 | 36 | 0.006 | 0.216 |
| `windows-2025` | 6 | 3,545 | 62 | 0.010 | 0.620 |
| `macos-15-intel` | 5 | 3,847 | 67 | 0.062 | 4.154 |
| 합계 | 15 | 9,430 | 165 | — | 4.990 |

작업 시각은 과금 원장이 아니다. 포함 사용액 차감 전의 계산 비용만 비교했다. 저장소 소유자의 요금제·공유 잔여액·실제 계량 분·순지출은 조회하지 않았다. 아티팩트와 캐시의 시간별 저장 비용도 별도다. 실제 금액은 소유자가 같은 청구 기간의 [사용 내역](https://docs.github.com/en/billing/how-tos/products/view-productlicense-use)에서 저장소·러너 SKU별 총액과 차감 후 금액을 확인해야 한다.

## 다음 실행의 판단 기준

1. **차단 해소와 잔여액을 확인하기 전에는 추가 유료 지출 허용액을 USD 0으로 둔다.** [로컬 CI](local-ci.md)로 먼저 검사하고, 호스팅 재시도나 한도 변경으로 해결하지 않는다. 아래는 계획 기준이지 계정에 적용한 제한이 아니다.
2. **전체 행렬은 한 번에 약 15분, USD 2 안팎이었다.** [네이티브 작업](../.github/workflows/native.yml) 여섯 개가 각각 제한 시간 40분을 모두 쓰는 경우의 예산은 `2 × 40 × (0.006 + 0.010 + 0.062) = USD 6.240`이다. 다른 예약분을 뺀 가용액이 이보다 작으면 전체 실행을 보류한다. 재시도·저장 비용은 이 계산에 없으며 청구 상한 보장이 아니다.
3. **macOS가 환산액의 83.2%**다. 중간 진단은 로컬에서 공통 실패를 먼저 제거한 뒤 해당 OS·계열로 한정한다. 예를 들어 대조군의 macOS Beta-2 한 작업은 697초로 USD 0.744였다. 진단 세 작업의 USD 0.954를 여섯 작업의 대체 비용으로 보지 않는다. 최종 비교에는 여전히 같은 입력의 세 OS·두 계열이 필요하다.

## 읽기 전용 재현

저장소 루트에서 Actions·Checks 읽기 권한이 있는 `gh`로 실행한다. [집계 도구](../tools/actions_usage.py)는 [시도별 작업 목록](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt)을 GET 한다. 표의 초·올림 분을 대조하고 위 단가를 적용한다. 종료 0은 분류 완료이지 CI 통과가 아니다. 1은 미확인 작업, 2는 조회·입력 오류다.

```sh
mise exec python@3.12.16 -- python -m tools.actions_usage --online \
  --run 52468091367:1 --run 52474598740:1 --run 52477356831:1 \
  --run 52481443308:1 --run 52481443197:1
```

PR의 차단 사유는 작업별 체크 주석에서 확인한다. 로그·아티팩트·계정 정보는 받지 않는다.

```sh
repo=leejongyoung/egovframe-backport
for run in 52481443308 52481443197; do
  gh api "repos/$repo/actions/runs/$run/attempts/1/jobs?per_page=100" \
    --jq '.jobs[].check_run_url' | while read -r check; do
    gh api "$check/annotations" --jq '.[] | [.annotation_level, .message] | @tsv'
  done
done
```
