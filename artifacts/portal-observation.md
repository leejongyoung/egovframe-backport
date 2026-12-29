# 포털 WAR와 빌드 입력의 연결 대조

**미서명 로컬 관측서다.** [포털 통합 시험](../verification/transition/portal/README.md)에 쓴 두 WAR가 각각 어느 소스·POM·스타터·[SBOM](../sbom/portal.md)과 일치하는지 확인한다. 같은 시험용 좌표를 쓰는 기준판과 이행판을 파일명만으로 구분하지 않는다. `egov.3`와 두 계열 모두 **HOLD**다.

## 쓰기 중지·복귀 기록까지 대조하기 (v3)

`RUN`에 새 포털 실행 폴더, `STARTERS`에 같은 빌드의 네 스타터 실행 폴더, `SBOM`에 그 WAR로 [다시 만든 두 판의 명세](../sbom/portal.md), `FREEZE_RUN`에 같은 두 WAR를 사용한 복귀 실행 폴더를 지정한다. 네 경로는 관측서에서 읽지 않고 검토자가 독립적으로 선택한다.

```sh
OBS=build/phase15/51/$(basename "$FREEZE_RUN")
portal_proof() {
  module=$1
  shift
  mise exec python@3.12.16 -- python -B -m "verification.transition.portal.$module" \
    --run "$RUN" --starters "$STARTERS" --sbom "$SBOM" --freeze-run "$FREEZE_RUN" "$@"
}
(
  set -e
  portal_proof statement --output "$OBS"
  portal_proof statement --verify "$OBS"
  for phase in baseline migrated; do
    if reason=$(portal_proof signature --phase "$phase" --statement "$OBS/$phase/statement.json" 2>&1); then
      exit 1
    else
      status=$?
      printf '%s (%s): %s\n' "$phase" "$status" "$reason"
      test "$status" = 1
      test "$reason" = '포털 출처 서명 검사 실패 · HOLD: 서명 번들 누락: UNSIGNED'
    fi
  done
)
```

`portal-observation:v3`는 각 판의 WAR 전체와 CycloneDX·SPDX·명세 영수증의 SHA-256에 더해 `predicate.freeze`에 같은 포털 실행 이름, 두 WAR 해시, 복귀 영수증의 크기·해시와 조합별 관측 파일 해시·측정값을 담는다. JDK 21·25 × PostgreSQL·MySQL·MariaDB × 백업 직후·조회 전용 전환 뒤 **12개 조합 모두** 기록과 로그에서 재검증해야 한다. 부분 실행, 다른 WAR, 바뀐 영수증은 거부한다. [기존 전환·복원 관측서(v2)](attestation.md)의 `--persistence`로 대체하거나 함께 지정할 수 없다.

이미 생성한 경우 `--output`을 생략한다. 생성·재대조는 각각 종료 0이어야 한다. 별도 서명 번들이 없다면 두 판의 `signature`는 각각 **종료 1 · `서명 번들 누락: UNSIGNED`**가 정상이다. 입력 오류나 재대조 실패도 종료 1일 수 있으므로 사유를 구분한다. 이 명령은 서명을 발급하지 않으며, 대조에 성공해도 배포는 **HOLD**다.

## 복귀 기록 없이 생성과 재대조 (v1)

저장소 루트에서 `RUN`은 포털 실행 폴더, `STARTERS`는 포털 빌드에 지정한 [네 스타터 실행 폴더](../verification/transition/starters/README.md)로 둔다. 두 실행의 전용 Maven 저장소와 실행 사본을 보존한다. `SBOM`은 같은 `RUN`으로 생성한 두 판의 명세 폴더다.

```sh
SBOM=build/phase15/50/$(basename "$RUN")
OBS=build/phase13/39/$(basename "$RUN")
portal_statement() {
  mise exec python@3.12.16 -- python -B -m verification.transition.portal.statement \
    --run "$RUN" --starters "$STARTERS" --sbom "$SBOM" "$1" "$OBS"
}
portal_statement --output && portal_statement --verify
```

`--output`은 새 폴더에 `baseline/statement.json`과 `migrated/statement.json`을 만든다. 기존 파일은 `--verify`로만 대조한다. 매번 입력부터 두 판을 다시 계산한다. 생성·일치는 종료 `0`, 근거 누락·불일치나 파일 처리 실패는 `1`, 인자 오류는 `2`다. 화면의 SHA-256은 **관측서 파일**의 값이다.

## 한 판을 읽는 법

[in-toto Statement v1](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md)의 `subject`는 실행 폴더 기준 `단계/portal/target/portal-1.war`와 **WAR 전체**의 SHA-256이다. 자체 `predicateType`은 `urn:egovframe-backport:portal-observation:v1`이다.

- `src_sha256`은 시험을 포함한 로컬 포털 `src`와 빌드 사본을 대조한 값이다. 모듈 POM은 WAR 내장본과, Boot 버전별 부모 POM은 전용 저장소 사본과도 맞춘다. Maven·시험 결과와 WAR 속 클래스·리소스를 확인한다.
- `starter_revision`은 **스타터 원본**의 Beta-2 고정 커밋이지 포털의 커밋이 아니다. `starters`에는 모듈별 원본 및 시험 소스, POM, 시험 JAR의 해시를 둔다. 같은 단계의 네 JAR이 WAR와 명세에 동일한 좌표·경로·바이트로 들어 있어야 한다. 기준·이행 시험의 성공으로 무수정 컴파일 실패를 상쇄하지 않는다.
- `sbom`은 내장 JAR 수와 CycloneDX·SPDX·영수증의 크기와 해시를 묶는다. 기준판 영수증에서 공통 생성 시각만 받아 WAR와 Maven 시험 경로로 두 판의 명세 전체를 다시 만든다. 명세와 영수증을 함께 바꿔도 재생성한 바이트와 다르면 거부한다. 이 시각은 공인 빌드 시각이 아니다.

`UNSIGNED`·`HOLD`는 일치해도 바뀌지 않는다. 로컬 입력과 기록의 정합성만 확인하며, 소스에서 같은 바이너리가 재현될지나 누가 빌드했는지는 입증하지 않는다. [별도 서명 검사](attestation.md)는 단계별로 대조를 마친 관측서 한 건을 대상으로 한다.
