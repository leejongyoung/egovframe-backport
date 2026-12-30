# 검증 결과 보관과 대조

> 비공식 검증용 · 배포 금지

[주간 Java 검증](#주간-java-검증)은 통과한 실행의 시험 요약과 SBOM을 보관한다. [호스팅 원본·대조군·진단](#호스팅-원본대조군진단)은 Maven 실패까지 포함해 **실행 시도별로** 최소 집계만 남긴다. 둘은 서로 대체하지 않는다.

## 주간 Java 검증

[Java verification](../.github/workflows/verification.yml)은 매주 월요일 09:17 KST(00:17 UTC)에 기본 브랜치를 검증한다. 예약 시각과 실제 실행 시각은 다를 수 있다. 실행이 없거나 실패한 주는 **미확인**이다. 이전 통과 기록으로 채우지 않는다.

| 범위 | Actions 산출물 | 보관 설정 |
| --- | --- | --- |
| PR·`main` 변경·수동·예약 실행 | 조합별 집계용 XML, 공통 시험의 `parity.json`, `classpath-line43`·`classpath-line51`, `verification-reports` | 14일 |
| **성공한 예약 실행만** | `compatibility-YYYY-MM-DD-실행ID-시도번호` | 90일 |

날짜는 보관 시점의 UTC 날짜다. 같은 날 다시 실행하거나 같은 커밋을 여러 주 검증해도 실행 ID·시도 번호로 구분한다. 저장소 정책에 따라 더 일찍 만료되거나 삭제될 수 있다. 작업 로그·실행 요약과 내려받은 사본은 이 파일 보관 설정의 대상이 아니다.

## 어떤 결과가 남나?

[검증 요약](summary.md)의 공통 7개 조합, 기준 JDK의 Tomcat·DB·예제 각 2개 조합, 두 계열의 빌드 영수증을 다시 대조한다. 시험 누락·실패·건너뜀이나 영수증 불일치가 있으면 장기 보관하지 않는다. 예약 작업은 [의존성 대조](parity.md)에 성공하고 `verification-reports/snapshot.md`의 커밋·SBOM 시점이 해당 실행과 일치해야 보관한다. `parity.json`은 캐시 경로를 제외하고 작업 간에 전달하며 장기 보관본에는 넣지 않는다.

- `summary.md`: 해당 실행의 XML과 영수증에서 다시 만든 판정표다. 90일 보관본만으로 원시 시험을 재집계할 수는 없다.
- `verification-resolved-*.cdx.json`, `receipt-*.json`: 기준 Maven 시험 클래스 경로와 [영수증](../artifacts/integrity.md) 두 쌍이다.
- `verification-resolved-*.spdx.json`: 위 두 쌍을 대조해 **보관 시각**으로 생성한 [SPDX 2.3](../sbom/spdx.md) 두 건이다. 시험용 JAR 목록이지 운영 설치 목록이나 공식 배포 명세가 아니다. 같은 SBOM 시점도 보관 시각이 다르면 SPDX 파일 해시가 달라진다.
- `provenance.md`: 실행 시도·검증 커밋 링크, UTC 보관 시각, [SBOM 시점 ID](../sbom/history.md), 보관본 이름을 기록한다. 시점 ID가 같아도 실행이 같다는 뜻은 아니다.
- `SHA256SUMS`: 위 여덟 파일의 SHA-256 목록이다. 목록 자체의 SHA-256은 `matrix-report` 작업 요약에 보관본 링크와 함께 남긴다. 해시는 서명이나 배포 승인이 아니다.

단기 XML도 집계 필드와 시험 JVM 표식만 전달한다. 원시 XML, 표준 출력·오류 로그, 예외 본문, 호스트·개인 경로, 인증 정보, 캐시, 소스, JAR·WAR 등 바이너리는 보관 묶음에 넣지 않는다. 작업 권한은 `contents: read`이며 결과를 Git·Releases·Packages나 외부 저장소에 쓰지 않는다. [공유 범위](../artifacts/boundary.md)를 지킨다.

## 특정 실행을 다시 받기

공개 저장소에 읽기 권한이 있는 사용자가 저장소 루트에서 실행한다. GitHub CLI로 성공한 예약 실행을 찾고, 해당 실행의 **시도별 작업 요약**에서 보관본 이름과 `SHA256SUMS`의 SHA-256을 따로 확인한다. `RUN`은 화면의 순번이 아니라 `databaseId`다. 여러 시도의 파일을 섞지 않는다.

```sh
gh run list --workflow verification.yml --event schedule --status success --limit 20 \
  --json databaseId,createdAt,headSha,url
```

만료 전에 `RUN`, `NAME`(보관본 이름), `COMMIT`(`headSha` 40자리), `DIGEST`(작업 요약의 `SHA256SUMS` 해시 64자리)를 보관본과 **별도로** 기록한다. GitHub의 업로드 ZIP 해시와 구분한다. 다음 다운로드만 네트워크와 GitHub CLI가 필요하다.

```sh
set -eu
: "${RUN:?}" "${NAME:?}" "${COMMIT:?}" "${DIGEST:?}"
mkdir -p build/compatibility
DEST=$(mktemp -d build/compatibility/download.XXXXXX)
gh run download "$RUN" --name "$NAME" --dir "$DEST"
```

## 오프라인 대조와 장기 보관

Python 3.12와 **해당 검증 시점의 배포 근거 잠금·원장**이 있는 저장소가 필요하다. `DEST`는 파일을 풀어 놓은 디렉터리다. 다른 장비나 새 이름의 디렉터리로 옮겨도 원래 `NAME`, `COMMIT`, `DIGEST`로 검사한다. 받은 파일에서 해시를 다시 계산해 `DIGEST`로 쓰면 안 된다.

```sh
set -eu
: "${DEST:?}" "${NAME:?}" "${COMMIT:?}" "${DIGEST:?}"
python3 -m tools.compatibility_archive verify --input "$DEST" \
  --digest "$DIGEST" --name "$NAME" --commit "$COMMIT"
cat "$DEST/provenance.md"
printf '검증 결과: %s/summary.md\n' "$DEST"
```

`verify`는 파일을 고치지 않는다. 외부 해시, 파일 목록과 각 해시, 이름에 담긴 날짜·실행 ID·시도와 링크, 커밋, 시점 ID, 잠금·영수증, 요약의 통과 건수와 SBOM 행을 대조한다. SPDX는 같은 시각으로 재생성해 바이트 단위로 비교한다. **이전 형식**은 보관본 이름 줄과 SPDX가 모두 없는 여섯 파일과 `SHA256SUMS` 그대로 확인한다. 새 형식에서 SPDX를 빼거나 파일을 추가하면 실패한다. 중복·경로가 든 목록, 링크와 하위 폴더도 거부한다. 오류나 외부 해시 누락 시 해당 시점의 근거로 사용하지 않는다. 다른 시점의 영수증으로 대체하지 않는다.

90일 이후에도 필요하면 대조에 성공한 디렉터리 전체를 접근이 제한된 내부 보관소로 옮기고 위 검사를 반복한다. GitHub의 만료 기한은 늘어나지 않는다. 원래 저장소와 실행 링크를 확인한 뒤 두 날짜의 `summary.md`를 비교한다. 같은 잠금을 쓴 두 시점은 각각 아래 명령으로 별도 이력에 넣고 [이력 비교](../sbom/history.md)의 `compare --history build/compatibility/sbom`으로 계열별 의존성 변화도 확인한다. 이력에는 CycloneDX·영수증 두 쌍만 들어가므로 보관본을 대체하지 않는다.

```sh
python3 -m tools.sbom_history snapshot --input "$DEST" --history build/compatibility/sbom
```

## 로컬 보관 연습

`ROOT`는 `python3 -m tools.run_matrix --integrations`로 만든 **한 실행**의 디렉터리다. 기존 결과가 있으면 다시 빌드하지 않아도 된다. `local-` 표시가 붙은 사본은 Actions 실행 증거가 아니며 자동 만료되지 않는다. 대조 후 정리한다.

```sh
set -e
DIR=$(python3 -m tools.compatibility_archive archive --input "$ROOT" --history build/compatibility)
DIGEST=$(shasum -a 256 "$DIR/SHA256SUMS" | cut -d ' ' -f 1)
python3 -m tools.compatibility_archive verify --input "$DIR" --digest "$DIGEST" --name "${DIR##*/}"
python3 -m unittest discover -s tests -p 'test_compatibility_archive.py'
```

## 호스팅 원본·대조군·진단

[네이티브 시험](runtime/native/README.md)의 14일 보관 기간이 끝나기 전, 비공개 저장소에서 **한 시도의 업로드 ZIP을 그대로** 확보하고 [원장](runtime/native/runs.csv)의 산출물 ID·해시와 대조한다. 압축을 다시 만든 파일이나 압축 해제된 폴더는 받지 않는다. 원장에 등록되지 않은 실행은 자동으로 신뢰하지 않는다.

저장소 루트에서 `CAPTURE`는 `산출물명.zip`들이 있는 폴더, `RUN`과 `ATTEMPT`는 원장의 실행 ID와 시도 번호다. `archive`는 네트워크 없이 **새 JSON 한 개**만 쓴다. 다음은 이전에 내려받은 ZIP으로 실행하는 예다.

```sh
set -eu
: "${CAPTURE:?}" "${RUN:?}" "${ATTEMPT:?}"
mkdir -p build/phase12/05
DEST=$(mktemp -d build/phase12/05/receipt.XXXXXXXX)
FILE="$DEST/$RUN-$ATTEMPT.json"
mise exec python@3.12.16 -- python -m tools.receipt_archive archive \
  --input "$CAPTURE" --output "$FILE" --run "$RUN" --attempt "$ATTEMPT"
```

[보관기](../tools/receipt_archive.py)는 ZIP 해시와 항목 목록, `revision.json`의 실행·러너·원본 정보를 확인하고 `work/result.json`의 프로젝트별 상태와 XML 합계·Maven 종료 코드를 [기존 판독기](../tools/native_compare.py)와 원장으로 대조한다. 실행기 오류, 일부 작업만 남은 시도, 다른 시도의 ZIP이 섞인 폴더는 거부한다. 원본·1차 대조군은 각각 3 OS × 2계열, 추가 진단은 Windows 두 계열과 macOS Beta-2만 대상이다.

- 영수증에는 실행·시도·검증 커밋, 구분, OS·아키텍처, 계열·원본 태그와 커밋, 산출물 ID·ZIP 해시, Maven 종료 코드, 프로젝트와 XML의 집계만 남긴다. 프로젝트 `SKIPPED`는 사례 `skipped`와 다르다. 실행되지 않은 프로젝트를 분모에 더하지 않는다.
- `cases.json` 내용, 메서드명, 예외, 경로, 로그, 원시 XML, ZIP, 캐시나 소스는 옮기지 않는다. 기존 파일을 덮어쓰지 않는다. 같은 근거의 출력은 보관 시각과 경로에 관계없이 같다.
- 출력 JSON은 접근 제한된 내부 보관소로 옮기고 **명령이 출력한 영수증 SHA-256**, 실행·시도, 대조에 사용한 저장소 리비전은 사본과 별도로 기록한다. ZIP 해시와 구분한다. 원장·검사기와 함께 해당 리비전을 보존한다. GitHub 만료 시점은 바뀌지 않는다.

만료 후에는 그 리비전에서 `FILE`에 옮긴 영수증, `DIGEST`에 **따로 기록한 값**을 지정한다. 받은 사본에서 해시를 다시 만들어 넣지 않는다.

```sh
mise exec python@3.12.16 -- python -m tools.receipt_archive verify \
  --input "$FILE" --run "$RUN" --attempt "$ATTEMPT" --digest "$DIGEST"
```

`verify`는 ZIP 없이 외부 해시·정규 JSON·원장·소스 고정값과 프로젝트 수 및 상태의 일관성을 확인한다. 원장에 없는 프로젝트 상태별 수는 별도 해시로 보전하며, XML이나 개별 프로젝트를 재집계할 수는 없다. `archive`·`restore`·`verify` 모두 종료 0은 **자료 대조 완료**, 1은 자료 처리 실패, 2는 인자 오류다. 해시는 서명이나 실행 주체 인증이 아니다. 시험 성공·채택·배포 승인을 뜻하지 않으며 두 계열 모두 **HOLD**다.

### 실행 시도별 복구

`SOURCE`에 장기 보관한 **영수증 파일**을 지정한다. 영수증을 잃었지만 원본 ZIP이 모두 남아 있다면 대신 **해당 시도의 ZIP 폴더**를 지정한다. 두 경우 모두 위와 같은 리비전과 별도로 보관한 **영수증** 해시가 필요하다. ZIP 폴더에서는 원장에 지정된 각 ZIP을 직접 읽어 영수증을 다시 만든다. 옆에 있는 추출본이나 영수증으로 누락분을 채우지 않는다.

```sh
set -eu
: "${SOURCE:?}" "${RUN:?}" "${ATTEMPT:?}" "${DIGEST:?}"
mkdir -p build/phase13/05
BASE=$(mktemp -d build/phase13/05/recovery.XXXXXXXX)
DEST="$BASE/$RUN-$ATTEMPT"
mise exec python@3.12.16 -- python -B -m tools.receipt_archive restore \
  --input "$SOURCE" --output "$DEST" --run "$RUN" --attempt "$ATTEMPT" --digest "$DIGEST"
mise exec python@3.12.16 -- python -B -m tools.receipt_archive verify \
  --input "$DEST" --run "$RUN" --attempt "$ATTEMPT" --digest "$DIGEST"
cat "$DEST/summary.md"
```

`restore`는 입력과 해시를 대조한 뒤 **새 폴더**에 `receipt.json`과 OS·계열별 `summary.md`만 쓰고 다시 읽어 확인한다. ZIP을 풀거나 사례별 정보를 복구하지 않는다. 기존 폴더에 합치거나 ZIP 폴더 안에 쓰지 않는다. 사본을 옮긴 뒤에는 `DEST`를 옮긴 위치로 바꿔 마지막 `verify`부터 실행한다. 원래 입력은 필요 없다. 파일 추가·누락, 링크, 영수증이나 재생성한 요약과의 바이트 차이는 거부한다.

### 이전 호스팅 결과의 오프라인 대조 · 2026-12-29 KST

보관 중인 ZIP 15개로 실행별 영수증을 만들고 세 파일 모두 `verify`로 대조했다(각 종료 0). **새 호스팅 실행이 아니다.** 아래 값은 `native-receipt-v1` JSON의 해시다.

| 구분 · 시도 1 | ZIP | 영수증 SHA-256 |
| --- | ---: | --- |
| [원본 52468091367](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1) | 6 | `08b97c607cedd736435e9bfe8ad26f6d34ff7a114b5272ec65582486b4c4dde0` |
| [1차 대조군 52474598740](https://github.com/leejongyoung/egovframe-backport/actions/runs/52474598740/attempts/1) | 6 | `10eaf2fe067ffee610dc5eb33b02addbdea0a750f4fc3b0d5a6c4af7069d9327` |
| [추가 진단 52477356831](https://github.com/leejongyoung/egovframe-backport/actions/runs/52477356831/attempts/1) | 3 | `2180ddcdba21bc9e2252ccb15e73affde590543a7079b82115944b1fd1c3d288` |

세 시도를 원본 ZIP 15개와 보관 영수증 3개에서 각각 따로 복구했다. 복구본 6개의 오프라인 `verify`는 모두 종료 0이었다. 시도별 두 요약과 영수증은 각각 바이트 단위로 일치했고 입력 파일의 SHA-256은 바뀌지 않았다. [당시 Maven 성공](runtime/native/comparison.md)은 원본 **0/6**, 1차 대조군 **1/6**, 추가 진단 **0/3** 그대로다.

### 세 시도 일괄 복구와 재대조

`restore-all`은 위 표의 세 시도만 대상으로 한다. `ORIGINAL`, `CONTROL`, `DIAG`는 순서대로 원본·1차 대조군·추가 진단의 ZIP 폴더다. `RECEIPTS`에는 별도 보관한 `52468091367-1.json`, `52474598740-1.json`, `52477356831-1.json`만 둔다. 해시는 입력에서 새로 계산하지 않고 위 표의 고정값을 사용한다.

```sh
set -eu
: "${ORIGINAL:?}" "${CONTROL:?}" "${DIAG:?}" "${RECEIPTS:?}"
mkdir -p build/phase15/30
BASE=$(mktemp -d build/phase15/30/recovery.XXXXXXXX)
DEST="$BASE/paired"
mise exec python@3.12.16 -- python -B -m tools.receipt_archive restore-all \
  --original "$ORIGINAL" --control "$CONTROL" --diagnostic "$DIAG" \
  --receipts "$RECEIPTS" --output "$DEST"
mise exec python@3.12.16 -- python -B -m tools.receipt_archive verify-all --input "$DEST" \
  --original "$ORIGINAL" --control "$CONTROL" --diagnostic "$DIAG" --receipts "$RECEIPTS"
```

- `restore-all`은 새 `DEST`에 시도별로 `실행ID-zips`와 `실행ID-receipt`를 따로 만든다. ZIP에서 재집계한 영수증과 별도 보관한 영수증, 양쪽에서 만든 요약이 각각 바이트 단위로 일치해야 한다. 같은 파일을 하드 링크로 두 곳에 놓으면 내용이 같아도 실패한다. 기존 폴더에 덮어쓰지 않고, 한 시도라도 실패하면 새 복구본 전체를 남기지 않는다.
- 위 `verify-all`은 **원본·복구본**을 다시 읽는다. ZIP만 보존한 폴더도 허용하지만, 내려받을 당시의 `artifacts.json`이나 추출 폴더가 있으면 둘 다 온전해야 한다. 목록의 실행 ID·커밋·산출물 ID·크기·해시를 원장 및 ZIP과 대조하고 추출 파일을 ZIP 내용과 비교한다. 원본·대조군의 `actions.json`, 진단의 `execution.json`이 있으면 실행 연결도 확인한다. 서로 다른 시도에서 산출물 ID나 ZIP 해시를 재사용할 수 없다. 입력 경로를 중복 지정하거나 네 입력 중 일부만 지정해도 실패한다.
- 원본이 만료되었거나 복구본만 옮겼다면 `mise exec python@3.12.16 -- python -B -m tools.receipt_archive verify-all --input "$DEST"`로 **복구본만** 대조한다. 여섯 폴더에 파일 추가·누락, 링크, 고정 해시·원장·검증 커밋·요약 불일치가 없어야 한다. 원본의 현재 상태나 복구 경위까지 증명하지는 않는다. ZIP이 만료되어 영수증만 남았다면 위의 **실행 시도별 복구**를 사용한다.
- 두 명령 모두 종료 0은 **자료 일치**, 1은 처리 실패, 2는 인자 오류다. 실제 ZIP 15개와 영수증 3개로 일괄 복구하고 새 복구본과 기존 복구본을 각각 재대조한 결과 모두 종료 0이었다. 입력 18개의 SHA-256은 그대로였다. 새 호스팅 실행이나 배포 승인이 아니며 두 계열과 `egov.3` 모두 **HOLD**다.

### 2026-12-30 미착수 그룹 재실행

보관 중인 ZIP 15개와 영수증 3개로 일괄 복구(`restore-all`)와 원본·복구본 대조(`verify-all`)를 각각 다시 돌렸다. 두 명령 모두 종료 0(`build/phase15/30/recovery.gCnwU2y1`)이다. 세 시도를 영수증에서 개별 복구(`restore`)한 뒤 `verify`로 재대조한 결과도 모두 종료 0이었다. 당시 Maven 성공은 원본 0/6·1차 대조군 1/6·추가 진단 0/3 그대로다.
