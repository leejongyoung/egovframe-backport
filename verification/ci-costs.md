# CI 소요 시간과 비용

**2026-12-30 01:00 KST 조회 · 비공개 저장소 · HOLD.** [PR #14와 병합 직후 main](actions-usage.md)의 Catalog·Java 네 실행은 모두 시도 1이다. **19개 작업이 배정 전 차단됐고 1개는 조건상 건너뛰었다.** 러너에서 실행된 작업은 없다. 재시도·신규 실행·설정 변경은 하지 않았다.

## 차단 사유와 비용 판정

GitHub Actions가 PR 10개와 `main` 9개 작업의 체크에 각각 `failure` 주석을 하나씩 남겼다. [PR Catalog](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537589571/job/162546734160)와 [main Java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537703529/job/162547217284)를 포함해 19개 모두 다음 문구로 시작한다.

> The job was not started because recent account payments have failed or your spending limit needs to be increased.

- **확인:** 최근 결제 실패 **또는** 지출 한도 문제로 GitHub가 시작을 막았다. 19개 모두 `runner_id=0`, 단계 0개다. API 시각 차 2~8초씩(합계 110초)을 작업별로 올려 19분으로 계산하지 않는다. [main의 select-java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52537703529/job/162547136955)는 `skipped`이고 주석이 없다.
- **미확인:** 둘 중 어느 사유인지, 제한이 해소됐는지, 실제 청구액이 얼마인지는 이 주석으로 알 수 없다. 20개 모두 비용 환산에서 제외했다. 청구액 0이나 무료 사용량 소진을 뜻하지 않는다. 계정·결제 내역은 조회하지 않았다.
- **PR #13과 병합 후 main:** [PR Catalog](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524479804/job/162501949855)와 [main Java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524511506/job/162502133055)를 포함해 19개에 같은 실패 주석이 하나씩 있었다. [main의 select-java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52524511506/job/162502062383)만 주석 없이 건너뛰었다.
- **이전 기록:** PR #12와 병합 후 `main`에서는 각각 9개씩 18개 모두 차단됐다. [PR Catalog](https://github.com/leejongyoung/egovframe-backport/actions/runs/52492937503/job/162395384459)와 [main Java](https://github.com/leejongyoung/egovframe-backport/actions/runs/52493010769/job/162395632581)를 포함해 각각 같은 실패 주석 하나가 있었다. API 시각 차 2~8초도 환산하지 않았다.

## 이전 비교 자료 · 시도 1의 소요 시간

이전 [원본·대조군·진단](actions.md)의 호스팅 작업 15개는 합계 **157분 10초** 실행됐다. 작업별로 올리면 **165분**, 조회일의 표준 러너 단가로 환산하면 **USD 4.990**이다. [PR #11](https://github.com/leejongyoung/egovframe-backport/pull/11)의 9개 작업은 러너가 시작되지 않았다. 이 다섯 실행은 월 전체 사용량이나 PR #12·`main`의 실행 비용이 아니다.

GitHub Actions의 `completed_at − started_at`을 작업별로 구했다. **경과**는 첫 러너 작업 시작부터 마지막 작업 종료까지다. **누적**은 병렬 작업도 각각 더한 시간이다. 둘 다 분:초이며 워크플로 생성부터 배정 전까지의 대기는 제외한다. 러너에서 실행한 실패 작업은 포함한다.

| 실행 · 시도 1 | 실행 / 전체 | 경과 | 누적 | 작업별 올림 분 (Linux / Windows / macOS) | 환산 USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| [원본 52468091367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | 6 / 6 | 14:47 | 62:20 | 16 / 22 / 27 | 1.990 |
| [대조군 52474598740](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | 6 / 6 | 15:03 | 62:54 | 20 / 19 / 28 | 2.046 |
| [진단 52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) | 3 / 3 | 11:32 | 31:56 | 0 / 21 / 12 | 0.954 |
| [PR #11 Java 52481443308](https://github.com/leejongyoung/egovframe-backport/actions/runs/52481443308/attempts/1) | 0 / 8 | — | — | — | — |
| [PR #11 Catalog 52481443197](https://github.com/leejongyoung/egovframe-backport/actions/runs/52481443197/attempts/1) | 0 / 1 | — | — | — | — |

- 세 네이티브 실행은 모두 워크플로 실패다. [시험 원장](runtime/native/runs.csv)에서 Maven 성공은 대조군 Linux Beta-2 한 작업뿐이다. 시간은 합쳐도 서로 다른 커밋의 시험 결과를 합쳐 판정하지 않는다.
- PR #11 두 실행의 `head_sha`는 `dce38f9e53357c799555befc10f5029e34705707`이다. Ubuntu를 요청한 작업마다 API 시각 차는 2~14초지만 러너 이름이 비어 있고 단계가 0개다. 9개 모두 같은 결제·한도 경고를 받았다.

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

1. **추가 유료 지출 허용액은 USD 0이다.** 소유자가 차단 해소와 같은 청구 기간의 잔여 포함량·다른 예약분·저장 비용을 확인하고 실행 범위와 예산을 승인하기 전에는 [로컬 CI](local-ci.md)만 사용한다. 재시도나 한도 변경으로 상태를 시험하지 않는다. 아래는 계획 기준이지 계정에 적용한 제한이나 청구 상한이 아니다.
2. **자동 실행도 예산에 포함한다.** PR #13 당시 [Catalog](https://github.com/leejongyoung/egovframe-backport/blob/d9c0325c96dceb358dbef2c7f2617e2653753cb4/.github/workflows/catalog.yml#L19-L22)와 [Java](https://github.com/leejongyoung/egovframe-backport/blob/d9c0325c96dceb358dbef2c7f2617e2653753cb4/.github/workflows/verification.yml)의 제한 시간을 모두 쓴다고 가정하면 PR은 `5 + 3 + 7 × 15 + 5 = 118분`, 병합 후 `main`은 PR 전용 선택 작업을 뺀 `115분`이다. 각 한 번씩 표준 Linux x64에서 실행할 계획액은 `233 × 0.006 = USD 1.398`이다. 문서 전용 생략을 미리 차감하지 않는다. 추가 커밋·예약 실행·재시도는 별도다.
3. **재개 승인 후에도 실제 배정을 확인한다.** 먼저 승인 범위 내 한 번의 Catalog 검사(5분 기준 USD 0.030)에서 실행 ID·시도·커밋과 러너 배정·단계·결과를 확인한다. 같은 경고가 나오거나 배정이 불명확하면 중단한다. Catalog 성공만으로 Java나 네이티브 검증을 통과 처리하지 않는다.
4. **네이티브 전체 행렬은 별도다.** 과거 한 번에 약 15분, USD 2 안팎이었다. [네이티브 작업](../.github/workflows/native.yml) 여섯 개가 각각 제한 시간 40분을 모두 쓰는 경우의 예산은 `2 × 40 × (0.006 + 0.010 + 0.062) = USD 6.240`이다. 다른 예약분을 뺀 가용액이 이보다 작으면 전체 실행을 보류한다.
5. **macOS가 환산액의 83.2%**다. 중간 진단은 로컬에서 공통 실패를 먼저 제거한 뒤 해당 OS·계열로 한정한다. 예를 들어 대조군의 macOS Beta-2 한 작업은 697초로 USD 0.744였다. 진단 세 작업의 USD 0.954를 여섯 작업의 대체 비용으로 보지 않는다. 최종 비교에는 여전히 같은 입력의 세 OS·두 계열이 필요하다.

## 읽기 전용 재현

작업 시간은 [사용량 집계 명령](actions-usage.md#재현)으로 시기별로 따로 확인한다. 이전 자료에서 실제 러너에 배정된 작업의 올림 분에만 위 단가를 적용한다.

Actions·Checks 읽기 권한이 있는 `gh`로 [작업별 체크 주석](https://docs.github.com/en/rest/checks/runs#list-check-run-annotations)을 GET 한다. 출력은 실행 ID, 체크 ID, 전체 주석 수, 위 문구와 일치하는 실패 주석 수다. PR #14와 `main`에서 `162547136955`만 `0 / 0`, 나머지 19개는 `1 / 1`이다. 이전 기록은 [시기별 실행 ID](actions-usage.md#재현)로 바꾸면 된다. 로그·아티팩트·결제 API는 사용하지 않는다.

```sh
repo=leejongyoung/egovframe-backport
for run in 52537589571 52537589367 52537703562 52537703529; do
  gh api --method GET "repos/$repo/actions/runs/$run/attempts/1/jobs?per_page=100" \
    --jq '.jobs[].check_run_url' | while read -r check; do
    count=$(gh api --method GET "$check/annotations?per_page=100" \
      --jq '[length, ([.[] | select(.annotation_level == "failure" and (.message | startswith("The job was not started because recent account payments have failed or your spending limit needs to be increased.")))] | length)] | @tsv') || exit 1
    printf '%s\t%s\t%s\n' "$run" "${check##*/}" "$count"
  done
done
```
