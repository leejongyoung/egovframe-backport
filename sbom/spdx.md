# 검증 SBOM 이력을 SPDX로 내보내고 대조하기

[검증 이력](history.md)의 한 시점에서 **Maven 시험 클래스 경로**를 계열별 [SPDX 2.3 JSON](https://spdx.github.io/spdx-spec/v2.3/document-creation-information/) 두 개로 내보낸다. 관리 버전 목록이나 공식 배포 명세가 아니다. [CycloneDX 원본](README.md)과 [빌드 영수증](receipts.md)을 그대로 보관한다. SPDX만으로 시점 ID를 복원하거나 시험 JAR의 출처를 입증할 수 없다.

## 같은 기준으로 생성·확인하기

저장소 루트에서 Python 3.12로 실행한다. `RUN`은 한 실행에서 받은 두 계열의 검증 자료가 있는 경로다. 아래는 [비공개 Java 검증](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509) 보관본을 사용한 예다. 다른 실행에는 그 실행의 `snapshot.md`에서 따로 기록한 시점 ID를 사용한다.

```sh
set -eu
RUN=build/phase8/31/hosted-52443739509
HISTORY=build/phase9/18/history
POINT=27b3403016624fe2f33f8d0f2478b2cecf988c21a5a6351105f432e5bde83f00
test "$(python3 -m tools.sbom_history snapshot --history "$HISTORY" --input "$RUN/sbom")" = "$POINT"
CREATED=2026-12-29T05:23:15Z
OUT=build/phase9/18/spdx
python3 -m tools.spdx --history "$HISTORY" --snapshot "$POINT" --created "$CREATED" --output "$OUT"
python3 -m tools.spdx --history "$HISTORY" --snapshot "$POINT" --created "$CREATED" --verify "$OUT"
```

- **새 문서**는 `CREATED=$(date -u '+%Y-%m-%dT%H:%M:%SZ')`로 최초 생성 시각을 정하고 시점 ID·도구 리비전·출력 해시와 함께 별도 기록한다. 시험 실행 시각이나 배포일이 아니다. 이후 재현할 때는 현재 시각이나 대조 대상에서 값을 읽지 않고 그 기록을 사용한다.
- `--output`은 보관소 밖의 저장소 `build/` 아래 **새 디렉터리**에 `verification-resolved-4.3.2.spdx.json`과 `verification-resolved-5.1.0-Beta-2.spdx.json`을 함께 쓴다. 기존 디렉터리는 덮어쓰지 않는다. 이미 생성했다면 마지막 `--verify` 명령만 실행한다.
- 두 명령 모두 시점 ID와 **현재 잠금 원장에 따른 두 영수증**을 다시 검사한다. `--verify`는 같은 입력으로 다시 만든 JSON과 두 파일을 바이트 단위로 대조한다. 공백·순서 변경, 파일 추가·누락, 링크, 한 계열의 해시나 관계만 변한 경우도 실패한다. 원본과 결과를 수정하지 않는다. 성공은 `0`, 대조·입출력 실패는 `1`, 명령 인수 오류는 `2`다. 다른 빌드끼리 구성만 비교할 때는 [이력 비교](history.md)를 사용한다.

## 항목과 관계 읽기

| 검증 자료 | SPDX에서 확인할 내용 |
| --- | --- |
| 계열과 입력 | `name`에 계열, 문서 `comment`에 시점 ID와 해당 CycloneDX·영수증 각각의 SHA-256을 남긴다. `documentNamespace`는 이 필드 자체를 제외한 문서의 SHA-256으로 구별한다. 다운로드 주소가 아니다. |
| JAR 식별 | `name`은 artifactId, `versionInfo`는 버전이다. `externalRefs`의 `PACKAGE-MANAGER` / `purl`에 그룹과 classifier까지 포함한 원래 PURL을 넣는다. `SPDXID`는 PURL의 SHA-256으로 구별하고 `checksums`의 `SHA256`은 **JAR 바이트**의 해시다. |
| 관측 범위 | 각 패키지의 `comment`에 `scope: excluded`와 배포 JAR 대조 결과를 남긴다. 범위 밖 JAR도 빠뜨리지 않는다. `DESCRIBES`는 문서가 그 JAR을 설명한다는 뜻이다. 입력에 없는 직접·전이 의존 관계나 운영 필수 관계는 만들지 않는다. |
| 권리 정보 | `dataLicense: CC0-1.0`은 **SPDX 메타데이터**에만 적용된다. JAR 내부 파일은 분석하지 않았고(`filesAnalyzed: false`), 선언·판단 라이선스와 저작권, 다운로드 위치는 `NOASSERTION`이다. 권리 부재나 재배포 허가를 뜻하지 않는다. |

## 직접 대조한 표본 · 2026-12-29 KST

위 보관본의 `snapshot.md`에 적힌 검증 커밋은 `5d7e178afc925a7a7532c92c48e9d017b301a79b`다. 시점 ID와 두 영수증을 확인하고 위 `CREATED`로 생성·재대조했다. 두 문서 모두 원본과 이름·버전·PURL·JAR 해시가 일치했고 각 패키지를 가리키는 관계가 하나씩 있었다. 이 변환은 **로컬에서 실행**했으며 해당 커밋의 CI가 SPDX를 생성한 것은 아니다.

| 계열 | 패키지 / DESCRIBES | 배포 일치 / 범위 밖 | SPDX 파일 SHA-256 |
| --- | ---: | ---: | --- |
| 4.3.2 | 23 / 23 | 17 / 6 | `b7ba23b6c49e013c01c10e33b77ac8c811a37d65b8321764afcbac5fc4dc61ed` |
| 5.1.0-Beta-2 | 25 / 25 | 19 / 6 | `78a3c89699e4988815636ee013be9d5a83bf868c3bf8233e413f2967164cdcde` |

두 파일 모두 [공식 v2.3 JSON 스키마](https://raw.githubusercontent.com/spdx/spdx-spec/v2.3/schemas/spdx-schema.json) 검사와 `spdx-tools` 문서 검사에서 오류가 없었다. 형식 검사만으로는 다른 JAR의 유효한 해시를 바꿔 넣은 경우를 잡을 수 없으므로 원본과의 대조도 필요하다.

오프라인 단위시험은 `python3 -m unittest discover -s tests -p 'test_spdx.py'`로 실행한다. 별도 형식 검사는 위 스키마를 `build/phase9/18/spdx-schema.json`에 저장하고 `jsonschema==4.26.0`과 `spdx-tools==0.8.5`를 설치한 별도 환경에서 다음과 같이 실행한다. 변환·대조 도구 자체에는 추가 설치가 필요 없다.

```sh
python3 - <<'PY'
import hashlib, json
from pathlib import Path
from jsonschema import Draft7Validator
from spdx_tools.spdx.parser.parse_anything import parse_file
from spdx_tools.spdx.validation.document_validator import validate_full_spdx_document
from tools.spdx import FILES

root = Path('build/phase9/18')
raw = (root / 'spdx-schema.json').read_bytes()
if hashlib.sha256(raw).hexdigest() != '239208b7ac287b3cf5d9a9af23f9d69863971102a5e1587a27a398b43490b89b':
    raise SystemExit('스키마 해시 불일치')
validator = Draft7Validator(json.loads(raw))
for name in FILES.values():
    path = root / 'spdx' / name
    validator.validate(json.loads(path.read_bytes()))
    errors = validate_full_spdx_document(parse_file(str(path)))
    if errors:
        raise SystemExit(errors)
    print(name, '형식 검사 통과')
PY
```
