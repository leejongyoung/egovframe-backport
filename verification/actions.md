# 한 커밋의 GitHub Actions 결과 대조

**현재 실행 선택:** [PR #12와 병합 후 main의 18개 작업](actions-usage.md)은 러너 배정 전에 차단됐다. [로컬·GitHub 호스팅·자체 호스팅 비교](runner-options.md)에 따라 로컬 검사를 우선하고, 아래 과거 실행으로 새 커밋의 성공을 대신하지 않는다.

**Phase 9 · 검증 전용 브랜치.** [3개 OS 공통 회귀 시험](platform.md)에서 [같은 수동 실행](https://github.com/leejongyoung/egovframe-backport/actions/runs/52457889883)의 6개 조합과 보고서 작업까지 7/7 통과했다. 결과를 온라인으로 조회한 뒤 저장한 입력으로 같은 표를 재생했다. [Windows 전용 원본 5건](runtime/windows/README.md)은 다른 커밋에서 실행했으므로 이 집계에 포함하지 않는다.

## Phase 8 · 당시 검증 계획

2026-12-29에 비공개 저장소 `leejongyoung/egovframe-backport`의 [main 병합 커밋 `5d7e178a`](https://github.com/leejongyoung/egovframe-backport/commit/5d7e178afc925a7a7532c92c48e9d017b301a79b)을 조회했다. **푸시 검증 2건과 별도 수동 검증 1건**에서 필수 작업 14개가 모두 성공했다. 같은 입력을 오프라인에서 다시 집계한 결과도 일치했다. 이 커밋 이후의 변경이나 예약 실행에 대한 결과는 아니다.

| 워크플로 | 이벤트 | 실행 ID · 시도 | 성공/필수 | 작업 근거 |
| --- | --- | --- | --- | --- |
| [Catalog](../.github/workflows/catalog.yml) | `push` | [52443739611 · 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739611/attempts/1) | 1/1 | [validate](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739611/job/162232876116) |
| [Java verification](../.github/workflows/verification.yml) | `push` | [52443739509 · 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509/attempts/1) | 8/8 | [JDK 조합](jdks.csv) 중 제외 항목을 뺀 7개와 [matrix-report](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509/job/162233784862) |
| [Platform regression](../.github/workflows/platform.yml) | `workflow_dispatch` | [52443783513 · 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443783513/attempts/1) | 5/5 | Linux·Windows 각각 `line43`/Temurin 8, `line51`/Temurin 17과 [report](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443783513/job/162233453196) |

## 조회와 재현

저장소 루트에서 Python 3.12로 실행한다. [집계 도구](../tools/actions_summary.py)는 `--online`일 때만 인증된 `gh api`로 [커밋별 실행 목록](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository)과 [선택한 시도의 작업 목록](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt)을 GET 한다. Actions 읽기 권한이 필요하다. 실행 요청·재시도·로그 다운로드는 하지 않는다.

```sh
set -- --commit bde98c78833170cc92eb297e10e2fb277483247a \
  --branch verify/phase9-native-runners --expect platform.yml:workflow_dispatch
python3 -m tools.actions_summary "$@" --online --save-input build/phase9/33/actions.json
python3 -m tools.actions_summary "$@" --input build/phase9/33/actions.json
```

`--save-input`은 선택 사항이다. `runs`에는 해당 SHA의 실행 목록, `jobs`에는 선택한 실행 ID별 해당 시도의 작업 목록을 저장한다. 두 목록 모두 `total_count`와 판정에 필요한 필드만 담는다. `--input`은 네트워크 조회 없이 같은 검증 계획과 인수로 재현할 때 쓴다. 로컬 JSON은 GitHub의 원본 증명이 아니다.

## 별도 수동 검증

수동 실행은 `--expect 파일명:workflow_dispatch`로 집계한다. 전용 브랜치의 자동 실행은 아래의 별도 이벤트로 구분한다. 예약 작업이나 `main`의 필수 성공 조건으로 추가하지 않는다.

| 워크플로 | 판정 범위 |
| --- | --- |
| [windows-tests.yml](runtime/windows/README.md) | Beta-2의 Windows 전용 메서드 다섯 건. 공통 회귀 시험과 별도다. |
| [native.yml](runtime/native/README.md) | 두 태그 × 세 OS. `verify/phase10-native-runners`는 원본, `verify/phase11-runtime-controls`는 시험 전용 대조군이다. 각 전용 푸시는 `--expect native.yml:push`로 조회한다. `main` 기본 검사·소비자 시험과 별개다. |
| [runtime.yml](runtime/workflow.md) | 원본 두 계열. 4.3.2의 MVC 실패를 확인해도 해당 작업은 실패로 유지한다. |
| [reproducibility.yml](runtime/reproducibility-ci.md) | 원본 Beta-2, 4.3.2 실패 대조군, 4.3.2 재컴파일 파생본. 실패 대조군의 검증 성공은 원본 빌드 성공이 아니다. |
| [services.yml](../.github/workflows/services.yml) | MongoDB, Redis, Cassandra, R2DBC, Boot 다섯 작업. 일부만 실행한 결과로 채울 수 없다. |

## 실행환경 원본·시험 대조군·추가 진단 구분

[실측 원장](runtime/native/runs.csv)은 GitHub에서 기한 내 내려받은 ZIP 15개의 실행 ID·시도·커밋·아티팩트 ID·SHA-256·Maven 종료와 시험 집계를 담는다. GitHub의 파일 길이·다이제스트, ZIP 내용과 압축 해제본, 태그 커밋·루트 POM·OS·계열·시도 및 시험 변경 해시를 각각 대조했다. `xml`은 보고서 수, `skipped`는 XML에 있는 건너뜀 수다. 원본 아카이브 해시나 제품 서명이 아니다. `runs.csv`만으로 개별 사례를 복원하거나 도구의 입력을 대체할 수 없다.

| 검증 | 실행 (시도 1) | Maven 성공 / 작업 수 | 사용 범위 |
| --- | --- | ---: | --- |
| 원본 | [52468091367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | 0/6 | 원본의 전체 기본 시험 |
| 시험 대조군 | [52474598740](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | 1/6 | Linux Beta-2만 성공. `--expect native.yml:push`는 전체 실패를 보고한다. |
| 추가 진단 | [52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) | 0/3 | [해당 커밋의 전용 행렬](https://github.com/leejongyoung/egovframe-backport/blob/b15792aaca3c8da279a65e5e06dbb3803711e7f1/.github/workflows/native.yml)만 사용. 원본·대조군의 재시도나 여섯 작업의 대체 결과가 아니다. |

추가 진단은 같은 비공개 검증 브랜치의 별도 커밋에서 `--variant diagnostic`으로 실행했다. 현재 브랜치 끝을 첫 대조군으로 취급하지 않는다. [실행기](runtime/native/run.py)는 WFP와 macOS 격리를 그대로 두고 다음 조합만 허용한다. `diagnostic-` 자료를 원본·대조군 비교 입력에 섞지 않는다.

- Windows 4.3.2: 시험 대조군과 같은 파일을 사용하고 [데이터 접근](runtime/controls/windows-data.md)·[파일 처리](runtime/windows/line43.md)의 예외 위치를 정해진 표식으로만 기록한다.
- Windows Beta-2: [Batch](runtime/controls/windows-batch.md) 시험의 자원 정리와 잘못된 경로의 실제 예외 형식을 구분한다. 실행환경 제품 코드는 변경하지 않는다.
- macOS Intel Beta-2: [Reactive](runtime/controls/macos-reactive.md)·[Boot Logging](runtime/controls/macos-logging.md)·[Excel](runtime/beta-coverage.md) 세 모듈 시험에서 Mockito를 JVM 시작과 함께 로드한다. [AI 제한](runtime/controls/macos-ai.md)은 그대로다.

## 결과 읽기

- `--expect 파일명:이벤트`를 필요한 만큼 지정한다. 기대 목록을 실제 조회 결과에서 추측하지 않는다. 지정하지 않은 조합은 판정하지 않는다. 허용 조합은 `--help`에서 확인한다.
- [Java 경로 판정](ci-selection.md)은 검증 8건과 별개다. `select-java`가 있으면 PR에서는 성공, 나머지 이벤트에서는 건너뜀이어야 한다. 문서 전용 PR에서 Java 작업을 생략한 경우 `--expect verification.yml:pull_request`는 전체 검증 성공으로 집계하지 않는다.
- 저장소와 원본 저장소, 전체 `head_sha`, `head_branch`, 워크플로 경로와 이벤트를 대조한다. 같은 조합에서는 생성 시각이 최신인 실행을 선택하고 동률이면 큰 실행 ID, 같은 실행이면 높은 시도 번호를 쓴다. 이전 성공이나 다른 이벤트로 실패·누락을 채우지 않는다. 재실행에서 일부 작업만 다시 돌았다면 이전 시도와 합치지 않는다.
- **종료 코드 0**은 모든 대상 실행과 해당 시도의 필수 작업이 각각 `completed`·`success`인 경우다. **1**이면 실행·작업 링크에서 실패·취소·미완료·누락·중복·예상 외 작업 또는 작업 목록 미확인을 확인한다. 누락만으로 미실행과 기록 삭제를 구별할 수 없다. **2**이면 인수·입출력 파일·권한과 실행 목록의 완전성을 확인한다. GitHub 검색 한도 1,000건을 넘는 실행 목록이나 `total_count`와 맞지 않는 목록은 통과시키지 않는다.

작업 수는 시험 건수가 아니다. 단계별 조건, 수동 입력값과 산출물 내용은 별도로 [Java 시험 집계](summary.md)와 [운영체제별 영수증](platform.md)에서 확인한다. 예약 시각별 누락은 [주간 점검](health.md)에서 다룬다.
