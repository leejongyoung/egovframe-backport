# 재빌드·스타터 JAR과 포털 WAR의 출처 기록과 서명 검증

**2026-12-29 KST · Phase 14 / 50 · 두 계열과 시험 산출물 미서명(UNSIGNED) · 배포 보류(HOLD)**

지금 확인할 수 있는 것은 **지정한 모듈의 로컬 파일이 관측 당시와 같은가**이다. `check`가 성공해도 누가 어떤 소스로 빌드했는지는 인증하지 않는다. 현재 [검증 작업](../.github/workflows/verification.yml)에는 서명 단계를 넣지 않았다. 이 절차는 서명·업로드·게시를 실행하지 않는다.

| 질문 | 확인 방법 | 판정 범위 |
| --- | --- | --- |
| JAR과 POM이 같은 묶음인가? | `create`로 관측서를 만들고 `check`로 재계산 | 파일 무결성만 확인. 관측서와 파일을 함께 바꾸면 자체 대조로는 출처를 알 수 없다. |
| 스타터 원본·시험 JAR·SBOM이 맞물리는가? | 같은 명령에 `--source-commit`, `--artifact`, `--sbom`을 함께 지정 | 선택 모듈의 입력·시험 기록·실제 파일을 대조한다. 원본 그대로의 배포물은 아니다. |
| 승인한 자동화가 이 관측서를 만들었나? | 별도의 GitHub/Sigstore 서명 번들로 `verify` | 번들이 없으면 **실패**. 서명 대상은 관측서 파일이며 JAR 자체나 센터의 서명이 아니다. |
| 공식 배포물과 같거나 배포해도 되는가? | [JAR 대조](rebuild-report.md)와 [배포 경계](boundary.md)를 별도 검토 | 어느 명령도 배포 승인, 라이선스 승인, 시험 통과나 SLSA 등급을 부여하지 않는다. |

## Phase 14 · 포털 WAR의 출처와 영속 DB 전환 근거

두 판의 WAR와 [SBOM 두 형식](../sbom/portal.md), PostgreSQL·MySQL·MariaDB의 **기준판 → 이행판 → 백업 복원** 기록을 함께 대조했다. 각 판은 54건 모두 통과했다. 그러나 두 관측서 모두 바깥 서명 번들이 없어 **서명 확인 0/2, 배포 보류**다. 다음 해시는 이 실행의 관측값이지 다른 실행의 신뢰 기준이 아니다.

| 단계 | WAR SHA-256 | 관측서 SHA-256 |
| --- | --- | --- |
| 기준판 3.5.16 | `a0fc3ddd9c252d83c3a5425af26eb3b8d4bdb921859e4f0193c45287f8a7de00` | `26fec5d27b4d93d01d7ccb55637ea497c8a2d4264257c2c784bcac8998ef9bed` |
| 이행판 4.1.4 | `9c76e30ae7980e0de64b7b7f9e41c4481e29c3f773dae757b463f073447c8244` | `fcbdd63f3b646bf6a372b2958bece7c343c724f01e854cebe11e209047ee06d4` |

### 관측서 작성·대조와 번들 누락 확인

저장소 루트에서 `RUN`에 두 판을 함께 빌드한 [포털 실행](../verification/transition/portal/README.md), `STARTERS`에 그 빌드의 네 스타터 실행, `SBOM`에 49번 명세 폴더, `DB_RUN`에 세 DB 전환 실행 폴더를 지정한다. 입력은 읽기 전용으로 두고 각각 **검토자가** 선택한다. 새 관측서는 `build/phase14/50/` 아래에만 만든다. 이미 작성했다면 `--output` 줄을 빼고 `--verify`부터 실행한다.

```sh
set -eu
: "${RUN:?}" "${STARTERS:?}" "${SBOM:?}" "${DB_RUN:?}"
OBS=build/phase14/50/$(basename "$RUN")
portal() {
  module=$1
  shift
  mise exec python@3.12.16 -- python -B -m "verification.transition.portal.$module" \
    --run "$RUN" --starters "$STARTERS" --sbom "$SBOM" --persistence "$DB_RUN" "$@"
}
portal statement --output "$OBS"
portal statement --verify "$OBS"
for phase in baseline migrated; do
  if reason=$(portal signature --phase "$phase" --statement "$OBS/$phase/statement.json" 2>&1); then
    exit 1
  else
    test "$?" -eq 1
    test "$reason" = '포털 출처 서명 검사 실패 · HOLD: 서명 번들 누락: UNSIGNED'
    printf '%s: %s\n' "$phase" "$reason"
  fi
done
```

생성·대조는 각각 **종료 0**, 번들 없는 검사는 각 판 **종료 1**이어야 한다. 사용 오류(2), 입력 누락이나 대조 실패를 미서명 확인으로 세지 않는다. `portal-observation:v2`는 [기존 관측서](portal-observation.md)의 소스·POM·스타터·시험·명세 대조에 더해 두 WAR의 실제 SHA-256을 세 DB의 각 기동·업무 단계와 대조한다. 영수증만으로는 부족하다. 단계별 서버 로그, 신청·첨부·승인 이력과 백업·복귀 지문에서 재집계한 결과가 모두 일치해야 한다. `predicate.persistence`에는 두 WAR 해시, DB별 관측 파일 해시와 공통 영수증의 크기·해시만 넣는다. DB 원문이나 비밀번호는 넣지 않는다.

### 이미 발급된 포털 서명 수락 조건

[서명 주체와 신뢰 기준](#서명-주체와-신뢰-기준) 및 [오프라인 검사](#이미-발급된-번들의-오프라인-검사)를 적용한다. 위 `portal` 함수를 사용해 승인된 번들이 **이미 있을 때만** 한 판씩 검사한다. `OBS_SHA256`은 검토자가 별도 경로로 고정한 해당 판의 관측서 SHA-256이다. 받은 파일이나 번들에서 방금 계산한 값으로 대신하지 않는다. `COMMIT`은 서명 워크플로를 검토한 커밋이지 스타터 원본 커밋이 아니다.

```sh
portal signature --phase migrated \
  --statement "$OBS/migrated/statement.json" --statement-sha256 "${OBS_SHA256:?}" \
  --bundle "${BUNDLE:?}" --trusted-root "${TRUSTED_ROOT:?}" --root-sha256 "${ROOT_SHA256:?}" \
  --repo leejongyoung/egovframe-backport --repo-id "${REPO_ID:?}" --commit "${COMMIT:?}" \
  --run-id "${RUN_ID:?}" --attempt "${ATTEMPT:?}"
```

두 판의 파일명은 모두 `statement.json`이다. 따라서 번들이 있으면 **지정한 단계와 네 입력 폴더로 관측서를 다시 계산**해 파일 전체를 대조한다. 단계나 파일명이 다르거나 영속 DB 근거가 없으면 중단한다. 이어 `gh attestation verify`가 검증한 비공개 저장소·워크플로·실행과 SLSA 주장을 독립 기준에 맞춘다. 공개 시험 번들만 주고 신뢰 루트를 생략한 대조도 종료 1로 거부했다. 종료 0은 지정 실행이 **그 관측서 한 건**에 발급한 바깥 서명에만 해당한다. 내부 `UNSIGNED`·`HOLD`를 바꾸거나 WAR 직접 서명, 센터 인증, 빌드 재현성이나 배포 승인으로 해석하지 않는다. `egov.3`와 두 계열 모두 **HOLD**다.

**Phase 13 / 39–40 기록**은 기존 [v1 대조](portal-observation.md)대로 `--persistence` 없이 확인한다. `signature --statement`만 지정하는 번들 누락 검사는 당시 두 판 모두 종료 1이었다. v1은 DB 전환을 입증하지 않으므로 새 서명 수락 대상이 아니다.

## Phase 12 · 스타터 시험 산출물 대조

[스타터 실행](../verification/transition/starters/README.md)의 `RUN`과 [같은 시험 JAR에서 작성한 CycloneDX](../sbom/trial.md)의 파일 경로 `CDX`를 지정한다. 두 입력과 전용 Maven 저장소를 읽기 전용으로 둔다. 예시는 Beta-2 Logging의 `migrated` 단계다. 세 옵션 중 일부만 지정하면 사용법 오류(종료 2)이며, 기존 모듈 검사로 대신하지 않는다.

```sh
set -eu
umask 077
: "${RUN:?}" "${CDX:?}"
mkdir -p build/phase12/40
OUT=$(mktemp -d build/phase12/40/run.XXXXXXXX)
set -- --line 5.1.0-Beta-2 --tree "$RUN" --module logging \
  --source-commit 617153f5854ed707b93a3783f2b95743035460b1 \
  --artifact "$RUN/migrated/logging/target/trial-logging-1.jar" \
  --sbom "$CDX" --statement "$OUT/logging.json"
python3 -m tools.attestation create "$@"
python3 -m tools.attestation check "$@"
if python3 -m tools.attestation verify "$@" 2>"$OUT/verify.err"; then
  exit 1
else
  test "$?" -eq 1
  grep -F 'HOLD: 서명 번들 누락: UNSIGNED' "$OUT/verify.err"
fi
```

1. `--source-commit`은 [릴리스 원장](releases.csv)과 스타터 실행기의 원본 커밋에 모두 일치해야 한다. 서명 워크플로의 검토 커밋 `--commit`과 다르다. 실행기는 원본 `src`의 경로·내용을 고정값과 대조하고 각 단계의 소스·시험·POM 사본을 다시 구성해 비교한다. 재컴파일하거나 Maven을 실행하지 않는다.
2. 선택한 모듈의 세 단계 기록을 로그·시험 XML·패키지에서 다시 계산하고 `results.json`의 해당 행과 대조한다. `baseline` 또는 `migrated`에서 시험과 패키징이 성공한 JAR만 받는다. `unchanged`는 컴파일 단계다. 다른 단계의 실패나 다른 모듈의 결과를 이 JAR의 성공으로 바꾸지 않는다.
3. JAR·내장 POM·모듈 및 부모 POM·`target/classpath.txt`·실제 의존 JAR에서 `trial.cdx.json`을 다시 만들어 파일 전체와 대조한다. 주 구성 요소의 SHA-256은 실행 기록의 JAR과 같아야 한다. SPDX·영수증은 [39번 검사](../sbom/trial.md)에서 따로 확인한다.
4. `trial-starter-observation:v1` 관측서에는 실행 폴더 기준 JAR 경로와 SHA-256, 원본 기준, 원본·시험 `src` 해시, 선택 행과 실행 기록 전체·CycloneDX의 크기 및 해시를 남긴다. `check`와 `verify`는 매번 입력부터 재계산한다. 누락·변경은 종료 1이다. 서명 번들이 없으면 `check`가 성공해도 `verify`는 종료 1이다. 번들이 있을 때도 아래와 같은 비공개 서명 정책을 적용한다.

**로컬 Logging 단독 실행 관측**: `create`·`check` 성공, 번들 없는 `verify`는 `UNSIGNED`로 거부했다. 아래 SHA-256은 이 실행의 기록이며 새 빌드의 기대값이 아니다. 다른 모듈이나 릴리스 후보 전체의 출처를 보증하지 않는다.

| 대상 | SHA-256 |
| --- | --- |
| `trial-logging-1.jar` | `2dc0847885b4c0423217bc3eb282aa47ae195956b20c09cd8d04af2e821f297e` |
| `trial.cdx.json` | `9b1ef8eaca1dfc96d23ef97936509792c6096596b234eeda11e25dbc6fc0670c` |
| 미서명 관측서 | `f2893531900a9c404705daeed92bad54568d5dc6d9b4ed1f2fc6d62e82218704` |

## Phase 11 · 로컬에서 한 모듈 확인하기

Python 3.12 이상으로 저장소 루트에서 실행한다. [4.3.2 원본 빌드](../verification/runtime/line43.md) 또는 [5.1.0-Beta-2 빌드](../verification/runtime/line51.md)의 **같은 실행**에서 나온 트리를 읽기 전용으로 둔다. 아래는 두 트리의 공통 모듈을 따로 확인하는 예다. 이 단계에는 GitHub CLI나 네트워크가 필요 없다.

```sh
set -eu
umask 077
mkdir -p build/phase11/38
OUT=$(mktemp -d build/phase11/38/run.XXXXXX)
MODULE=Foundation/org.egovframe.rte.fdl.cmmn
for pair in 43:4.3.2 51:5.1.0-Beta-2; do
  n=${pair%:*}
  set -- --line "${pair#*:}" --tree "build/phase7/source$n" \
    --module "$MODULE" --statement "$OUT/$n.json"
  python3 -m tools.attestation create "$@"
  python3 -m tools.attestation check "$@"
  # 서명 자료 없이 같은 관측서를 제출하면 이 단계에서만 종료 1이어야 한다.
  if python3 -m tools.attestation verify "$@" 2>"$OUT/$n.err"; then
    exit 1
  else
    test "$?" -eq 1
    grep -F 'HOLD: 서명 번들 누락: UNSIGNED' "$OUT/$n.err"
  fi
done
```

`--module`은 루트 POM의 모듈 경로다. POM 전용 프로젝트, 다른 계열, 빠진 JAR, 링크 경유 파일은 받지 않는다. 관측서는 입력 트리 밖 `build/` 아래의 새 JSON에만 쓴다. 기존 관측서를 덮지 않는다. 대조할 때는 **기존 파일에 `check`만** 실행한다. 새로운 `create` 결과로 이전 시점의 근거를 대신하지 않는다.

1. [근거 잠금](integrity.md)과 원장을 대조하고 지정 태그의 루트 `pom.xml` SHA-256을 검사한다. `reference_root_pom.commit`은 실행환경의 **비교 기준**이지 작업 트리 전체나 개별 소스가 그 커밋에서 왔다는 확인이 아니다.
2. 모듈 `pom.xml`에서 Maven 좌표를 읽고 `target/<artifactId>-<version>.jar`의 `META-INF/maven/<groupId>/<artifactId>/pom.xml`과 해시를 대조한다. 매니페스트의 `Build-Jdk-Spec`과 Maven JAR Plugin 버전은 **파일에 적힌 값**이다. 실제 빌드 명령·JDK 배포판·캐시나 전체 의존성을 역추정하지 않는다.
3. [in-toto Statement v1](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md)의 `subject`에 루트 기준 JAR 경로와 **압축 파일 전체**의 SHA-256을 둔다. 자체 관측 유형 `urn:egovframe-backport:local-build-observation:v1`의 `predicate`에는 태그, 기준 루트 POM, 모듈 POM 해시·크기, 좌표, JAR 크기, 매니페스트 표기와 `UNSIGNED`·`HOLD`를 둔다. [SLSA 빌드 출처](https://slsa.dev/spec/v1.2/build-provenance)나 서명 봉투로 꾸미지 않는다. `check`는 관측서에서 경로나 기준을 가져오지 않고 재계산한 JSON과 바이트 단위로 비교한다.

위 모듈을 로컬에서 대조한 **관측서** SHA-256은 4.3.2 `67e8f67f12632f9c368ef66238ffce956c28206e2786f80244332635640b8aad`, 5.1.0-Beta-2 `e263f6ff1279a6d8cae148239de66d700d228198ff6e9f46e5408016043ad9c7`이다. 둘 다 미서명이며 서명 번들 누락 시 `verify`는 종료 코드 1로 거부했다. 이는 해당 입력 두 건의 기록이지 새 빌드의 기대값이 아니다. [ZIP 시각 등의 차이](jar-delta.md)만 있어도 해시는 달라진다. **실제 관측서 서명 검증 성공은 0/2**다.

## 서명 주체와 신뢰 기준

다음은 **별도 승인 후에만** 사용할 설계다. 비공개 저장소는 [GitHub Enterprise Cloud 지원 여부](https://github.com/actions/attest#readme)와 외부 전송 권한부터 확인한다. 지원되지 않거나 승인되지 않으면 미서명을 유지한다. 공개 저장소로 전환하거나 공개 로그에 대신 올리지 않는다. [GitHub의 비공개 Sigstore 인스턴스](https://docs.github.com/en/actions/concepts/security/artifact-attestations)는 공개 투명성 로그를 사용하지 않는다.

- 빌드 담당자는 보호된 `main`의 검토 완료 커밋에서만 전용 `.github/workflows/build-provenance.yml`을 직접 실행하도록 한다. 현재 설치된 워크플로가 아니다. GitHub 호스팅 러너, 전체 커밋으로 고정한 액션, 관리자 승인 환경을 사용한다. PR·포크·외부 파일을 받아 서명하지 않는다. 동일 실행의 고정 소스, 빌드 명령, 도구 버전, 시험·SBOM·관측서 해시를 실행 ID와 시도 번호별로 내부 보관한다.
- 서명 권한을 빌드 코드에 주지 않는다. 분리한 작업이 같은 실행에서 나온 대상의 해시와 승인 기준을 재확인하고, [GitHub의 `actions/attest`](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) 기본 출처 모드에서 **관측서 한 파일만** 대상으로 한다. 그 작업에만 `id-token: write`와 `attestations: write`가 필요하다. 저장소는 읽기 전용으로 두고 패키지·레지스트리 쓰기 권한은 주지 않는다. 이 액션은 GitHub에 증명을 전송하므로 지금 실행하지 않는다. 비공개 키를 저장소에 보관하지 않는다.
- 검토자는 대상 파일과 **다른 신뢰 경로**로 GitHub 저장소 이름·숫자 ID, 검토한 `main`의 커밋, 실행 ID·시도 번호와 신뢰 루트의 SHA-256을 확보한다. 이 커밋은 위 실행환경 기준 커밋과 다르다. 저장소 이름의 재사용은 인증서의 숫자 ID로 구별한다. 번들과 함께 받은 기준을 그대로 신뢰하지 않는다.

## 이미 발급된 번들의 오프라인 검사

[GitHub 오프라인 절차](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline)에 따라 권한 있는 관리자가 별도 환경에서 대상 관측서의 번들과 최신 신뢰 루트를 확보한다. `gh attestation trusted-root`의 기본 출력에는 공개·비공개 루트가 모두 있다. 검토자는 **GitHub 비공개 인스턴스의 루트만** 분리해 마지막 LF를 포함한 JSONL로 고정한다. [CLI 2.108.0의 처리 규칙](https://github.com/cli/cli/blob/v2.108.0/pkg/cmd/attestation/verification/sigstore.go#L106-L165)상 `--no-public-good`은 공개 루트가 섞인 파일도 거부한다. 새 자료 반입마다 폐기·교체 여부를 확인한다. 오프라인 사본만으로 이후의 폐기를 알 수 없다.

검증 환경은 네트워크를 차단하고, 검토한 [GitHub CLI](https://cli.github.com/manual/gh_attestation_verify)와 검사 코드, 기준 및 입력 파일을 다른 프로세스가 바꿀 수 없게 둔다. 아래는 5.1.0-Beta-2의 예다. `REPO`는 `소유자/저장소`, `REPO_ID`는 숫자, `COMMIT`은 40자리 소문자, `ROOT_SHA256`은 64자리 소문자다. `RECORD`는 받은 관측서이고 `BUNDLE`은 별도 서명 번들이다.

```sh
set -eu
: "${RECORD:?}" "${BUNDLE:?}" "${TRUSTED_ROOT:?}" "${ROOT_SHA256:?}"
: "${REPO:?}" "${REPO_ID:?}" "${COMMIT:?}" "${RUN_ID:?}" "${ATTEMPT:?}"
python3 -m tools.attestation verify \
  --line 5.1.0-Beta-2 --tree build/phase7/source51 \
  --module Foundation/org.egovframe.rte.fdl.cmmn --statement "$RECORD" \
  --bundle "$BUNDLE" --trusted-root "$TRUSTED_ROOT" --root-sha256 "$ROOT_SHA256" \
  --repo "$REPO" --repo-id "$REPO_ID" --commit "$COMMIT" \
  --run-id "$RUN_ID" --attempt "$ATTEMPT"
```

1. `verify`는 `check`부터 다시 수행한다. 입력은 DSSE 번들 한 건과 고정한 루트 한 줄이다. `gh attestation verify`에 GitHub Actions OIDC 발급자, 전용 워크플로의 정확한 인증서 주체, 저장소, `refs/heads/main`, 소스·서명자 커밋, GitHub 호스팅 러너, `https://slsa.dev/provenance/v1` 유형을 요구한다. 빈 홈·설정 폴더를 사용하며 호스트의 인증 토큰을 전달하지 않는다. 네트워크 차단은 실행 환경에서 한다.
2. 도구가 검증한 **한 건**에서만 검증 시각과 대상 한 파일의 [파일명](https://github.com/actions/attest/blob/main/src/subject.ts)·SHA-256을 확인한다. 관측서 파일명을 바꾸지 않는다. 인증서의 비공개 저장소·숫자 ID, `workflow_dispatch`, 호스팅 러너, 워크플로 경로·커밋, 실행 URL을 확인한다. `RUN_ID`, `ATTEMPT`는 양의 정수다. 같은 커밋의 다른 실행·재시도로 대신하지 않는다.
3. [Actions가 작성한 SLSA 주장](https://github.com/actions/toolkit/blob/main/packages/attest/src/provenance.ts)의 빌드 유형, 워크플로와 실행 조건, Git 입력 커밋, 빌더와 실행 URL을 기준 및 인증서와 대조한다. **주장은 인증서나 독립된 빌드 기록을 대신하지 못한다.** 성공 시 해당 실행 URL을 표시한다. 내부 관측서는 계속 `UNSIGNED`이며 서명은 바깥의 GitHub 출처 증명에만 있다.

누락·불일치, CLI 미설치·실패, 결과가 없거나 여러 건이면 중단한다. 비정상 종료 시 `check` 성공으로 대신하지 않는다. 해당 파일과 실행 기록을 분리 보존하고 책임자에게 기준과 재빌드 이력을 다시 확인한다. 검증에 성공해도 **HOLD**는 해제하지 않는다. 원본·번들·개인 경로·로그는 Git이나 외부 기여 자료에 넣지 않는다.

## 별도 대조군: 공개된 시험 서명

[GitHub CLI 2.108.0 시험 자료](https://github.com/cli/cli/tree/v2.108.0/pkg/cmd/attestation/test/data)의 `custom-issuer-artifact`는 **다른 저장소의 11바이트 시험 파일**이다. 아래 준비 단계는 공개 파일 세 개만 새 폴더로 받는다. 키를 만들거나 파일을 실행하지 않는다. 미리 받은 경우 준비 단계를 생략하고 `FX`에 그 폴더를 지정한다.

```sh
set -eu
umask 077
mkdir -p build/phase11/38
FX=$(mktemp -d build/phase11/38/fixture.XXXXXXXX)
URL=https://raw.githubusercontent.com/cli/cli/v2.108.0/pkg/cmd/attestation/test/data
for file in custom-issuer-artifact custom-issuer.sigstore.json trusted_root.json; do
  curl -qfsS --proto '=https' "$URL/$file" -o "$FX/$file"
done
```

네트워크를 차단한 뒤 저장소 루트에서 다음을 실행한다. 일반 단위 시험과 별개이며 `gh`나 입력이 없으면 실패한다.

```sh
python3 -m tests.test_attestation "$FX"
```

[시험 코드](../tests/test_attestation.py)는 세 SHA-256을 먼저 대조한다. 시험에서만 공개 루트와 시험 전용 발급자·워크플로를 지정한다. macOS arm64에서 네트워크를 차단한 뒤 `gh` 2.108.0으로 **시험 서명 한 건과 SLSA 주장 대조에 성공**했다. 파일에 줄바꿈을 추가하자 서명 검사가 실패했다. 저장소 ID·대상 이름·시도 번호 또는 검사 중인 주장 속 커밋을 바꾼 네 경우도 각각 거부했다. 공개 자료를 그대로 `verify`의 비공개 정책에 넣자 실패했다. 이 대조군의 성공은 **이 저장소의 서명·신뢰 근거가 아니다**.

외부 규격과 도구 문서 확인일: 2026-12-29 KST.

### 2026-12-30 미착수 그룹 재실행

새 실행 쌍으로 관측서를 새로 만들고(`build/phase14/50/run-k54h0p73`) `--verify` 대조했다. 생성·대조는 종료 0이고, 서명 번들 없는 검사는 두 판 모두 기대대로 종료 1(서명 번들 누락: UNSIGNED)이다. 서명 확인 0/2, 배포 보류(HOLD)는 그대로다.
