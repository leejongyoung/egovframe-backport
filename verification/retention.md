# 주간 호환성 검증 결과 보관과 대조

> 비공식 검증용 · 배포 금지

[Java verification](../.github/workflows/verification.yml)은 매주 월요일 09:17 KST(00:17 UTC)에 기본 브랜치를 검증한다. 예약 시각과 실제 실행 시각은 다를 수 있다. 실행이 없거나 실패한 주는 **미확인**이다. 이전 통과 기록으로 채우지 않는다.

| 범위 | 비공개 Actions 산출물 | 보관 설정 |
| --- | --- | --- |
| PR·`main` 변경·수동·예약 실행 | 조합별 집계용 XML, 공통 시험의 `parity.json`, `classpath-line43`·`classpath-line51`, `verification-reports` | 14일 |
| **성공한 예약 실행만** | `compatibility-YYYY-MM-DD-실행ID-시도번호` | 90일 |

날짜는 보관 시점의 UTC 날짜다. 같은 날 다시 실행하거나 같은 커밋을 여러 주 검증해도 실행 ID·시도 번호로 구분한다. 저장소 정책에 따라 더 일찍 만료되거나 삭제될 수 있다. 작업 로그·실행 요약과 내려받은 사본은 이 파일 보관 설정의 대상이 아니다.

## 어떤 결과가 남나?

[검증 요약](summary.md)의 공통 7개 조합, 기준 JDK의 Tomcat·DB·예제 각 2개 조합, 두 계열의 빌드 영수증을 다시 대조한다. 시험 누락·실패·건너뜀이나 영수증 불일치가 있으면 장기 보관하지 않는다. 예약 작업은 [의존성 대조](parity.md)까지 성공해야 보관한다. `parity.json`은 캐시 경로를 제외하고 작업 간에 전달하며 장기 보관본에는 넣지 않는다.

- `summary.md`: 해당 실행의 XML과 영수증에서 다시 만든 판정표다. 90일 보관본만으로 원시 시험을 재집계할 수는 없다.
- `verification-resolved-*.cdx.json`, `receipt-*.json`: 기준 Maven 시험 클래스 경로와 [영수증](../artifacts/integrity.md) 두 쌍이다.
- `provenance.md`: 실행 시도·검증 커밋 링크, UTC 보관 시각, [SBOM 시점 ID](../sbom/history.md)를 기록한다. 시점 ID가 같아도 실행이 같다는 뜻은 아니다.
- `SHA256SUMS`: 위 여섯 파일의 SHA-256 목록이다. 목록 자체의 SHA-256은 `matrix-report` 작업 요약에 보관본 링크와 함께 남긴다. 해시는 서명이나 배포 승인이 아니다.

단기 XML도 집계 필드와 시험 JVM 표식만 전달한다. 원시 XML, 표준 출력·오류 로그, 예외 본문, 호스트·개인 경로, 인증 정보, 캐시, 소스, JAR·WAR 등 바이너리는 보관 묶음에 넣지 않는다. 작업 권한은 `contents: read`이며 결과를 Git·Releases·Packages나 외부 저장소에 쓰지 않는다. [공유 범위](../artifacts/boundary.md)를 지킨다.

## 특정 실행을 다시 받기

비공개 저장소에 읽기 권한이 있는 사용자가 저장소 루트에서 실행한다. GitHub CLI로 성공한 예약 실행을 찾고, 해당 실행의 **시도별 작업 요약**에서 보관본 이름과 `SHA256SUMS`의 SHA-256을 따로 확인한다. `RUN`은 화면의 순번이 아니라 `databaseId`다. 여러 시도의 파일을 섞지 않는다.

```sh
gh run list --workflow verification.yml --event schedule --status success --limit 20 \
  --json databaseId,createdAt,headSha,url
```

`RUN`, `NAME`(보관본 이름), `DIGEST`(작업 요약의 64자리 해시)를 지정한 뒤 아래 명령을 실행한다. 로컬 검증에는 Python 3.12와 `shasum`이 필요하다. **해당 실행의 검증 커밋**에서 영수증을 대조한다. 근거 잠금이 달라지면 새 영수증으로 덮어쓰지 않는다.

```sh
set -eu
: "${RUN:?}" "${NAME:?}" "${DIGEST:?}"
mkdir -p build/compatibility
DEST=$(mktemp -d "build/compatibility/$NAME.XXXXXX")
gh run download "$RUN" --name "$NAME" --dir "$DEST"
(
  cd "$DEST"
  printf '%s  SHA256SUMS\n' "$DIGEST" | shasum -a 256 -c -
  shasum -a 256 -c SHA256SUMS
  cat provenance.md
)
POINT=$(python3 -m tools.sbom_history snapshot --input "$DEST" --history build/compatibility/sbom)
grep -Fx "SBOM 시점: \`$POINT\`" "$DEST/provenance.md"
printf '검증 결과: %s/summary.md\n' "$DEST"
```

링크의 실행 ID·시도와 커밋이 선택한 실행과 같은지 확인한다. 두 날짜를 비교하려면 각각 빈 폴더에 받아 `summary.md`의 조합별 판정을 대조한다. 같은 배포 근거 잠금을 사용한 두 시점은 [이력 비교](../sbom/history.md)의 `compare --history build/compatibility/sbom`으로 계열별 의존성 변화도 확인한다. 파일이 만료됐거나 해시가 다르면 해당 시점의 근거로 사용하지 않는다.

## 로컬 보관 연습

`ROOT`는 `python3 -m tools.run_matrix --integrations`로 만든 **한 실행**의 디렉터리다. 기존 결과가 있으면 다시 빌드하지 않아도 된다. `local-` 표시가 붙은 사본은 Actions 실행 증거가 아니며 자동 만료되지 않는다. 대조 후 정리한다.

```sh
set -e
DIR=$(python3 -m tools.compatibility_archive archive --input "$ROOT" --history build/compatibility)
(cd "$DIR" && shasum -a 256 -c SHA256SUMS)
python3 -m unittest discover -s tests -p 'test_compatibility_archive.py'
```
