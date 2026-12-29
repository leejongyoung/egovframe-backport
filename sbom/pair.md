# 공통 시험 입력에서 CycloneDX와 SPDX를 함께 만들기

[공통 시험 조합](../verification/jdks.csv)의 Maven 기준과 Gradle 탐색 결과를 먼저 대조하고, **계열별 Maven 시험 클래스 경로**를 [CycloneDX 1.6](README.md)과 [SPDX 2.3](spdx.md)으로 기록한다. 기존 SBOM 없이도 생성할 수 있다. 관리 버전 전체, 운영 설치 목록, 공식 배포 명세가 아니다. 시험 통과나 재배포 권한을 판정하지 않으며 **HOLD 유지**다.

## 한 실행을 생성하고 재대조하기

저장소 루트에서 Python 3.12 이상으로 실행한다. `created`는 최초 생성 때 정한 UTC 시각이다. 재대조할 때 새 시각을 쓰지 않는다. 아래는 2026-12-29에 사용한 입력과 시각이다. 새 실행에서는 `created=$(date -u +%Y-%m-%dT%H:%M:%SZ)`로 정해 별도 기록하고 출력도 새 경로로 바꾼다.

```sh
created=2026-12-29T06:36:56Z
run=build/verification/run-yp_e9vyw
out=build/phase10/31/local
python3 -m tools.sbom_pair --input "$run" --created "$created" --output "$out" &&
python3 -m tools.sbom_pair --input "$run" --created "$created" --verify "$out"
```

`--input`은 **신뢰하는 로컬 실행**에만 쓴다. 각 조합의 `test-classpath.txt`가 가리키는 캐시 JAR을 읽어 Maven 좌표·classifier와 SHA-256을 다시 구한다. 캐시가 없으면 다시 내려받거나 다른 자료로 대체하지 않는다.

외부에서 받은 자료는 [같은 실행·시도의 조합별 `parity.json`](receipts.md)만 사용한다. 아래는 [실행 52443739509 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509/attempts/1)의 기록으로 **로컬에서** 생성한 예다(2026-12-29 확인). 원격 JAR을 다시 읽거나 해당 실행에서 이 도구를 실행했다는 뜻이 아니다.

```sh
created=2026-12-29T06:36:56Z
run=build/phase8/31/hosted-52443739509
out=build/phase10/31/hosted
python3 -m tools.sbom_pair --parity-input "$run" --created "$created" --output "$out" &&
python3 -m tools.sbom_pair --parity-input "$run" --created "$created" --verify "$out"
```

## 대조 기준

- 조합별 입력 누락·혼용, 계열별 Servlet API 오류, Maven과 Gradle 사이의 버전·해시 차이는 실패다. [잠금 명세](../artifacts/integrity.md)와 대조할 수 있는 배포 JAR의 해시가 다르면 모든 조합이 같더라도 거부한다. 범위 밖 JAR도 두 형식 모두에 남긴다. 이 JAR들의 배포 출처는 확인하지 못한다.
- 두 계열의 `verification-resolved-<계열>.cdx.json`, `receipt-<계열>.json`, `verification-resolved-<계열>.spdx.json`을 만든다. CycloneDX의 `scope: excluded`는 운영 필수 항목으로 해석하지 말라는 뜻이다. SPDX 패키지의 `comment`에 이 범위를 남기며 PURL과 JAR 해시를 옮긴다. 원본에 `sbom/`이 있으면 두 CycloneDX와 두 영수증의 [시점 ID](history.md)가 재생성 결과와 같아야 한다. 외부 기록에 `verification-reports/snapshot.md`가 있으면 보고한 시점도 검사한다.
- `pair.json`은 생성 시각·입력 종류·시점 ID, 조합별 입력과 결과 여섯 파일의 바이트 수·SHA-256, 보고서가 있을 때의 검증 커밋을 담는다. 절대 경로는 싣지 않는다. 경로 목록의 순서나 `parity.json` 공백만 달라져도 입력 해시는 달라진다.
- 입력 밖의 `build/` 아래 새 디렉터리에 일곱 파일을 한꺼번에 저장한다. `--verify`는 기존 명세를 신뢰하지 않고 입력부터 다시 계산해 파일 집합과 전체 바이트를 비교한다. 누락·추가·링크·메타데이터·범위·해시 차이는 실패다. 기존 결과는 고치지 않는다. 입력과 결과는 로컬에만 두고 실행 출처와 별도 보관한 해시를 함께 확인한다.

## 2026-12-29 결과

위 두 입력 모두 생성·재대조가 일치했다. 공통 시험 7개 조합에서 얻은 시점 ID는 `27b3403016624fe2f33f8d0f2478b2cecf988c21a5a6351105f432e5bde83f00`이다. 여섯 파일은 양쪽이 같고 `pair.json`은 입력 기록이 달라 서로 다르다. 파일 해시는 앞 12자리다.

| 계열 | JAR | CycloneDX SHA-256 | SPDX SHA-256 | 영수증 SHA-256 |
| --- | ---: | --- | --- | --- |
| 4.3.2 | 23 | `82ad3a4c70b5` | `3f41da7e1e0f` | `1e9338f0c299` |
| 5.1.0-Beta-2 | 25 | `b58edb1fe47e` | `7cbd5789d43f` | `7eceba5a63b4` |

오프라인 단위 시험: `python3 -m unittest discover -s tests -p 'test_sbom_pair.py'`.
