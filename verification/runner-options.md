# 자체 호스팅 러너를 도입할 것인가

**2026-12-29 KST · 비공개 저장소 · 도입 보류.** 신뢰하는 변경은 [로컬 CI](local-ci.md)로 먼저 검사한다. 세 OS의 새 네이티브 결과가 필요하면 소유자가 차단 해소와 가용 예산을 확인한 뒤 기존 GitHub 호스팅 방식을 우선한다. 개인 PC를 상시 러너로 연결하지 않는다. 러너 등록·워크플로 전환·호스팅 실행·결제 변경은 하지 않았다. **두 계열과 `egov.3` 모두 HOLD**다.

[PR #12와 병합 후 main](actions-usage.md)의 Catalog·Java 작업 18개는 전부 배정 전 차단됐다. [GitHub 체크 주석](ci-costs.md)은 결제 실패 또는 지출 한도 문제를 가리킨다. 어느 쪽인지, 자체 호스팅 작업이라면 배정될지는 미확인이다. 자체 호스팅도 GitHub Actions의 작업 배정이 필요하므로 차단 해소 수단으로 간주하지 않는다.

## Phase 14 · 03 — 지금 자체 러너에 배정할 수 있는 작업은 0개

[정책 검사기](../tools/runner_policy.py)로 [워크플로 13개](../.github/workflows/)의 이벤트·작업 정의 16개·`runs-on`을 읽었다. 행렬을 펼친 작업 수나 실제 실행 횟수가 아니다. **종료 1(`HOLD`)**이다. 전용 수동 워크플로, 검토한 전체 SHA, 지정 실행자와 전용 그룹 접근 근거가 없다. 호스트를 탐색하거나 러너를 등록하지 않았다.

| 구분 | 현재 워크플로 | 자체 러너를 허용하지 않는 이유 |
| --- | --- | --- |
| 자동 실행 가능 7개 | `catalog`, `verification`, `native`, `advisories`, `upstream`, `web-sample`, `weekly-health` | PR·푸시·예약 중 하나 이상으로 시작한다. 특히 [Catalog](../.github/workflows/catalog.yml)는 읽기 권한에 체크아웃 자격 증명도 남기지 않지만 PR이 바꾼 Python과 시험을 실행한다. 현재 `runs-on`만 바꾸면 안 된다. |
| 수동 전용 6개 | `evidence`, `platform`, `reproducibility`, `runtime`, `services`, `windows-tests` | 전용 그룹을 지정한 작업이 없다. 수동 실행은 선택한 브랜치·작업 코드의 신뢰나 장비의 전용 사용을 보장하지 않는다. |

14개 작업은 호스팅 이미지 이름을 직접 지정한다. 나머지 2개는 [Native](../.github/workflows/native.yml)의 `matrix.platform.image`와 [Platform](../.github/workflows/platform.yml)의 `matrix.runner`로 세 OS의 호스팅 이미지를 선택한다. 라벨만으로 실제 배정 환경을 증명할 수는 없다.

```sh
mise exec python@3.12.16 -- python -B -m tools.runner_policy
mise exec python@3.12.16 -- python -B -m unittest tests.test_runner_policy
```

첫 명령은 각 파일의 `blocked_by`를 포함한 JSON을 출력한다. 두 번째는 PR·추가 단계·자격 증명 보존·다른 커밋·공유 그룹 등을 거부하는 [경계 시험](../tests/test_runner_policy.py)이다. 워크플로를 실행하지 않는다.

### 재검토 방법

소유자가 별도 검토를 요청할 때만 **신뢰하는 검사기 사본**에서 다음 입력을 대조한다. 검토 대상 브랜치의 검사기를 실행하지 않는다. 아래 명령은 보관 자료가 있을 때의 사용법으로, 이번에 그 자료를 만들거나 그룹을 변경하지 않았다.

```sh
mise exec python@3.12.16 -- python -B -m tools.runner_policy \
  --workflows "$REVIEW_TREE/.github/workflows" --reviewed-sha "$REVIEWED_SHA" \
  --operator "$OPERATOR" --access "$ACCESS_JSON"
```

- `REVIEW_TREE`는 소유자가 독립적으로 확인한 40자리 커밋 `REVIEWED_SHA`의 변경 없는 사본이어야 한다. `OPERATOR`는 소유자가 지정한 GitHub 로그인이다. 검사기는 Git·네트워크를 사용하지 않으므로 파일과 커밋의 대응, 자료 출처와 최신성은 소유자가 확인한다.
- 허용 대상으로 대조하는 파일명은 `isolated-catalog.yml` 하나다. 기존 블록 표기의 이벤트·작업 목록은 설명용이다. 허용 여부는 [검사기의 `HEADER`](../tools/runner_policy.py)와 [해시 및 명령을 대조한 Catalog](local-ci.md)에서 업로드 전까지의 `steps`를 합친 **전문 일치**로 판단한다. 비공개 원본·보호된 `main`·지정 실행자·수동 첫 시도만 대상으로 한다. 전용 그룹에서 Linux x64 단일 작업, 5분 제한, `contents: read`, SHA로 고정한 액션만 인정한다. 다른 표기나 추가 작업·캐시·비밀 입력도 인정하지 않는다.
- `ACCESS_JSON`은 [GitHub 러너 그룹 API](https://docs.github.com/en/rest/actions/self-hosted-runner-groups)의 두 보관 응답을 한 JSON 객체로 묶은 것이다. `group` 키에 조직 그룹 단건 응답을, 그 응답의 `selected_repositories_url` **문자열을 키로** 해당 저장소 목록 응답을 넣는다. 토큰이나 요청 헤더는 넣지 않는다. 기본·상속 그룹이 아닌 `egovframe-catalog-jit`에서 `visibility: selected`, 공개 저장소 금지, 비공개 원본 한 곳만 요구한다. `restricted_to_workflows: true`이고 `selected_workflows`가 `leejongyoung/egovframe-backport/.github/workflows/isolated-catalog.yml@<전체 SHA>` 하나여야 한다. [조직 전용 그룹](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access)이나 워크플로별 제한을 쓸 수 없으면 개인 러너나 공유 그룹으로 대신하지 않는다.
- 종료 2는 입력 오류, 1은 보류다. **종료 0(`STATIC_MATCH_ONLY`)도 등록·실행 승인이 아니다.** 그룹 정책과 파일의 정적 대조일 뿐이다. `jit` 라벨은 일회용 VM의 증거가 아니며 아래 통신 차단·작업별 폐기·운영 승인 중 하나라도 미확인이라면 배정하지 않는다.

## 수동 네이티브 시험의 자격은 별도로 확인한다

**2026-12-30 KST · Windows x64·Intel macOS 신규 실행 0건, 모두 HOLD.** 승인된 일회용 환경과 요청서가 없다. Catalog 그룹 자료나 과거 호스팅 ZIP은 새 수동 실행의 근거가 아니다. [현재 Native 워크플로](../.github/workflows/native.yml)는 수동 외에 푸시 경로도 있고 [전체 시험 실행기](runtime/native/run.py)는 GitHub 호스팅 전용이다. 아래 검사는 호스트를 탐색하거나 작업을 시작하지 않는다.

| `--native` 대상 | 실제로 필요한 환경 | 격리와 범위 |
| --- | --- | --- |
| `windows-sql`, `windows-vfs` | Windows Server 2025 x64, 4.3.2, JDK 8 | [SQL](runtime/controls/windows-data.md)·[VFS](runtime/controls/windows-vfs.md)는 호스팅 작업 안에서만 가능하다. [동적 WFP](runtime/native/windows.md)로 JVM의 IPv4·IPv6 바인드와 송신 차단, 사전 바인드 거부와 작업·세션 종료가 필요하다. **수동 로컬 요청은 항상 거부**한다. |
| `windows-batch`, `windows-unc` | Windows Server 2025 x64, Beta-2, JDK 17 x64 | [Batch 경로 선별 시험](runtime/controls/windows-batch.md)은 일회용 환경 밖으로 통신하지 못하게 별도 격리한다. 로컬 고정 드라이브만 쓰는 시험은 UNC 권한이 아니다. UNC는 이미 준비된 작업 전용 `\\127.0.0.1\egov-batch`만 별도 검토한다. 외부 공유·공유 생성·권한 변경은 제외한다. |
| `macos-premain`, `macos-ai` | 실제 Intel Mac, macOS 15 x86_64, Beta-2, Temurin 17 x64 | [계측](runtime/controls/premain/README.md)과 [AI](runtime/controls/macos-ai.md)는 각각 별도 요청이다. [사전 검사](runtime/controls/premain/intel.py)에서 Apple Silicon·Rosetta·Actions를 거부한다. `sandbox-exec`으로 통신을 막고 검증한 오프라인 캐시와 폐기할 사본만 쓴다. |

```sh
mise exec python@3.12.16 -- python -B -m tools.runner_policy --native windows-sql
mise exec python@3.12.16 -- python -B -m tools.runner_policy --native macos-ai \
  --operator "$OPERATOR" --reviewed-sha "$REVIEWED_SHA" \
  --request "$REQUEST_JSON" --approved-request-sha256 "$OWNER_DIGEST"
```

- 첫 명령처럼 요청서 없이 대상만 지정하면 필수 조건 `required`와 보류 사유를 출력하고 종료 1이다. 두 번째는 소유자가 **별도 경로에서** 지정한 실행자·검토 커밋·요청서 원본 바이트의 SHA-256이 이미 있을 때만 쓴다. 검사 시 요청서에서 직접 계산한 값을 승인 지문으로 대신하지 않는다.
- 요청서는 해당 대상과 실행자·커밋을 지정했을 때의 `required` 필드 전부에 `expires_utc`(UTC `YYYY-MM-DDTHH:MM:SSZ`)만 추가한 JSON 객체다. `source_commit`은 [원본 원장](../artifacts/releases.csv)의 커밋이다. `disposable`은 작업 후 폐기, `translated`는 CPU 변환 실행, `credentials`와 `shared_cache`는 자격 증명과 공유 캐시 제공 여부다. 명령·환경 변수·경로·비밀값을 넣지 않는다. 조건 불일치·만료는 종료 1, 중복 키·링크·Catalog 옵션 혼용 등 입력 오류는 종료 2다.
- 종료 0은 **요청 내용의 정적 일치**뿐이다. 지문 발급자, 장비 실물과 격리 상태, 일회성 승인 사용 여부는 증명하지 않는다. 운영 책임자가 별도로 확인하기 전에는 실행하지 않는다. 실행 및 배포 판정은 계속 `HOLD`다. 실제 비교 시 원본과 한 조건만 바꾼 사본을 반복하고 각 실행의 OS·CPU·JDK·격리 근거, 종료 코드, 통과 포함 사례 ID·생략 사유·리액터 미실행을 구분해 보관한다. 선별 시험을 [전체 회귀](runtime/native/README.md)로 세지 않는다.

## 어떤 결과를 얻을 수 있나

| 선택 | 가능한 검증 | 대체할 수 없는 것 |
| --- | --- | --- |
| 로컬, 러너 등록 없음 | 현재 작업 트리의 Catalog와 선택적 Java 통합 시험. [macOS arm64](runtime/line51.md)와 [Linux aarch64 컨테이너](platform.md)의 과거 실측도 별도 비교 가능 | Linux x64·Windows x64·macOS Intel의 새 실행. 로컬 Windows ARM64 VM은 기존 기록에서 미실행이며 시작해도 x64가 아니다. |
| [GitHub 표준 호스팅](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) | [네이티브 행렬](../.github/workflows/native.yml)의 `ubuntu-24.04`·`windows-2025`·`macos-15-intel` 각각에 `line43`/Temurin 8과 `line51`/Temurin 17, 총 6개 | [공통 회귀 시험](platform.md) 성공은 원본 전체 시험 성공이 아니다. [과거 원본](actions.md)은 Maven 성공 0/6이다. |
| 격리된 일회용 자체 호스팅 | 별도 전용 환경이 확보되면 Linux x64에서 Catalog부터 독립 비교할 후보 | 현재 [네이티브 실행기](runtime/native/run.py)는 `RUNNER_ENVIRONMENT=github-hosted`가 아니면 거부한다. 라벨 변경만으로 이식할 수 없고 환경값을 위장하지 않는다. |

네이티브로 범위를 넓히려면 OS 이름뿐 아니라 다음 조건을 **별도로** 충족해야 한다. 지금은 세 환경을 갖춘 자체 호스팅 근거가 없다.

- [Linux](runtime/native/linux.py): Ubuntu 24.04 x64에서 `sudo`·`unshare`로 시험 전용 네트워크 이름공간과 루프백을 준비하고 권한을 낮춘다. 공유 호스트의 특권 컨테이너로 대체하지 않는다.
- [Windows](runtime/native/windows.py): 빌드 26100 이상과 JVM용 WFP 필터가 필요하다. [GitHub 자체 호스팅 지원 목록](https://docs.github.com/en/actions/reference/runners/self-hosted-runners)에 Windows Server 2025는 명시돼 있지 않다. 이전 서버 버전이나 Windows 11 결과로 `windows-2025` 동등성을 주장하지 않는다.
- [macOS](runtime/native/macos.py): macOS 15 x86_64와 `sandbox-exec`이 필요하다. Apple Silicon이 아닌 전용 Intel Mac 환경과 사용권을 먼저 확보해야 한다.

## 비용을 얼마나 줄일 수 있나

[GitHub 과금 기준](https://docs.github.com/en/billing/concepts/product-billing/github-actions)상 자체 호스팅 러너의 Actions 연산료는 **USD 0**이다. 비공개 표준 호스팅은 소유자의 월 포함 사용액에서 먼저 차감한다. 아티팩트·캐시 저장료는 별도이며 포함량 초과분은 각각 GB·월당 USD 0.25, 0.07이다. 계정의 요금제·잔여액·실청구액은 확인하지 않았다.

[과거 원본·대조군·진단 15개 작업](ci-costs.md)의 작업별 올림 분에 [공시 단가](https://docs.github.com/en/billing/reference/actions-runner-pricing)를 적용하면 Linux `36 × 0.006`, Windows `62 × 0.010`, macOS `67 × 0.062`로 **합계 USD 4.990**이다. 월 비용이나 새 실행의 견적이 아니다. 이 중 Linux만 옮긴다고 가정해도 비교 대상 연산료는 **USD 0.216**뿐이며 포함액 안이라면 직접 절감액은 없을 수 있다. 가장 큰 항목인 Intel macOS(USD 4.154)는 현재 로컬 장비로 대체할 수 없다.

전용 장비·VM 대기 및 실행 시간, OS 사용권, 전력·통신, 외부 로그 보관, 이미지 갱신과 운영 인건비는 견적이 없다. 같은 기간에 **실제로 줄일 수 있는 초과 청구액**과 이 추가 비용을 비교하기 전에는 절감 효과를 인정하지 않는다.

## 일회용 러너를 다시 검토할 조건

[GitHub 보안 지침](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners)은 비공개 저장소에서도 포크·PR의 코드가 러너와 자격 증명에 접근할 위험을 경고한다. 다음은 이 저장소의 도입 조건이며 하나라도 충족하지 못하면 등록하지 않는다.

1. **명시적 선택:** 소유자가 대상 저장소·검토한 워크플로와 전체 커밋 SHA·OS·작업 수·기한·비용 한도·운영 책임자를 지정해 한 번만 허용한다. 기본은 비활성이다. 별도 수동 실행에만 배정되도록 접근을 제한하고 PR·포크·자동 푸시·예약 작업과 다른 저장소는 제외한다. 라벨이나 수동 버튼만으로 접근을 통제할 수 없다면 중단한다.
2. **작업마다 새 VM:** 패치한 전용 이미지에 최신 러너를 준비하고 [일회용 JIT 러너](https://docs.github.com/en/actions/reference/runners/self-hosted-runners#ephemeral-runners-for-autoscaling) 하나에 최대 한 작업만 배정한다. 등록 권한은 VM 밖에서 관리한다. 액션은 전체 SHA로 고정하고 `contents: read`만 허용하며 체크아웃 자격 증명을 남기지 않는다. 배포 키·개인 홈·공유 캐시·호스트 Docker 소켓을 제공하지 않는다.
3. **통신·폐기:** 내부망과 클라우드 메타데이터 접근을 막고 러너에 필요한 GitHub HTTPS 및 준비 단계의 승인된 의존성 출처만 허용한다. 시험 격리에 실패하면 중단한다. 민감정보를 제외한 러너 진단 로그를 접근 제한된 외부 저장소에 보관한다. 자동 등록 해제는 삭제가 아니므로 실패·취소·시간 초과에도 별도 관리 절차로 등록 해제와 VM·디스크 폐기를 확인한다.
4. **근거 분리:** 커밋·실행/시도·OS/CPU·이미지·JDK·격리 상태와 시험 집계를 자체 호스팅으로 표시한다. 미배정·환경 오류는 시험 실패나 성공으로 바꾸지 않는다. 기존 GitHub 호스팅 영수증을 덮어쓰거나 누락 조합을 다른 환경의 결과로 채우지 않는다.

### 2026-12-30 미착수 그룹 재실행

정책 검사기를 다시 실행했다. 종료 1(HOLD)로 워크플로 13개·작업 정의 16개 중 배정 가능 0개, 경계 시험도 통과다. 러너를 등록하거나 워크플로를 바꾸지 않았다.
