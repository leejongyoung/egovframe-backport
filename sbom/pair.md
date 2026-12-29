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

## 여러 실행에서 같은 계열의 두 형식 비교

`--record`마다 **실행 식별자, 입력 종류, 원래 실행 루트, 쌍 보관본, 최초 생성 시각**을 지정한다. 앞에서 만든 두 보관본을 대조하는 예다. 세 번째 이후도 같은 방식으로 이어 붙인다. 비교 순서는 지정 순서이지 빌드 시각의 추정이 아니다.

```sh
created=2026-12-29T06:36:56Z
python3 -m tools.sbom_compare --strict \
  --record local-yp_e9vyw local build/verification/run-yp_e9vyw build/phase10/31/local "$created" \
  --record actions-52443739509-1 parity build/phase8/31/hosted-52443739509 build/phase10/31/hosted "$created" \
  --output build/phase11/37/comparison.json
```

- `local`은 신뢰하는 로컬 캐시 JAR을 다시 읽고 `parity`는 조합별 기록만 읽는다. 실행별로 [현재 잠금](../artifacts/integrity.md)과 원래 입력에서 일곱 파일을 다시 만들어 보관본과 바이트 단위로 대조한다. 두 형식의 PURL·버전·SHA-256과 영수증의 대조 일치·범위 밖 JAR을 모두 확인한다. 입력이나 영수증이 없으면 다른 실행의 것으로 대신하지 않는다.
- `records`에는 실행별 `pair.json` 해시·시점 ID와 계열별 JAR 수, 잠금·런타임 POM·두 명세·영수증의 SHA-256을 기록한다. 같은 시점도 별개 실행으로 남긴다. 식별자는 서로 다른 ASCII 영숫자·점·밑줄·붙임표 1~80자로 영숫자부터 시작한다. 식별자나 파일 해시 자체는 실행 출처 증명이 아니다.
- `transitions`는 직전 실행과 **같은 계열**의 `group:artifact[:classifier]`별 추가·제거·버전 변경을 구분한다. 같은 PURL의 SHA-256은 마지막 관측과 비교하므로 중간에 빠지거나 버전이 바뀌었다가 돌아왔을 때도 충돌을 남긴다. 생성 시각이나 입력 표현만 달라진 것은 구성 변경으로 세지 않는다.
- SHA-256 충돌은 보고서를 쓴 뒤 `1`, `--strict`는 추가·제거·버전 변경만 있어도 `1`이다. 나머지 정상 비교는 `0`이다. 입력·잠금·보관본 불일치나 출력 오류는 `2`이며 이전 보고서를 새 결과로 쓰지 않는다. 이 비교는 **시험 클래스 경로**에 한정한다. 실제 배포 후보 JAR의 동일성·출처나 배포 승인을 뜻하지 않는다. **HOLD 유지**.

2026-12-29 위 두 실행의 `pair.json` 해시 앞 12자리는 `2bce72042fcf`·`4bea3c668a3e`로 달랐다. 두 실행 모두 4.3.2는 23개 중 배포 JAR 일치 17개·범위 밖 6개, Beta-2는 25개 중 일치 19개·범위 밖 6개였다. 두 계열 각각 추가·제거·버전 변경·같은 PURL의 SHA-256 충돌은 모두 0건이었다.

### 시험 JAR과 실제 포장 파일 구분

`--war 계열 파일`을 붙이면 [웹 예제 WAR](trace.md)의 `WEB-INF/lib` 바로 아래 JAR을 읽어 **같은 WAR를 각 실행의 시험 목록 및 해당 계열의 잠금 원장과 별도로 대조**한다. 이 옵션은 WAR가 그 시험 실행에서 만들어졌거나 배포 후보로 채택됐다는 뜻이 아니다. 계열은 직접 지정한다. 아래는 두 계열의 보관본을 읽는 예다.

```sh
mkdir -p build/phase15/59
out=$(mktemp -d build/phase15/59/run-XXXXXXXX) || exit 1
created=2026-12-29T06:36:56Z
mise exec python@3.12.16 -- python -B -m tools.sbom_compare --strict \
  --record local-yp_e9vyw local build/verification/run-yp_e9vyw build/phase10/31/local "$created" \
  --record actions-52443739509-1 parity build/phase8/31/hosted-52443739509 build/phase10/31/hosted "$created" \
  --war 4.3.2 build/phase6/15/run-k2anwq2d/v4.3.0/target/web-example-1.0.0.war \
  --war 5.1.0-Beta-2 build/phase5/web/run-nny7_fmv/dev-5.1.0/target/egovframe-web-sample-5.1.0.war \
  --output "$out/comparison.json"
```

- `locked_jars.lines`는 잠금 검사를 통과한 계열별 배포 JAR의 PURL·URL·크기·SHA-256이다. `records[].lines`의 `packages`는 시험 모듈별 PURL·버전·해시·`excluded` 범위와 원장 대조 결과(`matched` 또는 `out_of_scope`)를 담는다. `described_package`는 SPDX 문서에서 정확히 한 번 `DESCRIBES`로 연결한 패키지다. 누락·중복·다른 대상은 거부한다. 실제 의존 관계를 추정해 `DEPENDS_ON`으로 바꾸지 않는다.
- `war_comparison`은 미지정 계열에서 `null`이다. 지정하면 WAR의 해시·크기와 `libraries`의 경로별 해시·크기를 기록한다. `managed`와 `verification_resolved`에는 각각 같은 바이트로 확인한 PURL만 남기고, 양쪽에서 찾지 못하면 둘 다 빈 배열로 둔다. 이름만 같은 경우는 `filename_conflicts`에서 확인한다. 원장이나 시험 목록에서만 관측한 좌표는 각각 `not_observed`에 남는다.

| 계열 | 잠금 JAR | 시험 패키지 | WAR 경로 | 양쪽 일치 | 잠금만 | 시험만 | 양쪽 미관측 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 84 | 23 | 61 | 10 | 2 | 0 | 49 |
| 5.1.0-Beta-2 | 99 | 25 | 61 | 13 | 3 | 1 | 44 |

위 두 실행에서 같은 결과를 얻었다. `--strict` 종료 0은 **시험 구성의 변화가 없었다**는 뜻이다. WAR의 원장 미일치·미관측 파일을 승인하거나, 서명된 배포 명세가 확보됐다는 의미가 아니다. **HOLD 유지**.

오프라인 단위 시험: `python3 -m unittest discover -s tests -p 'test_sbom_compare.py'`.
