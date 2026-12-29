# 시험 JAR부터 SBOM·빌드 영수증까지 다시 대조하기

**Maven과 Gradle이 같은 버전으로 함께 바뀌면 두 도구의 비교는 통과해도 예전 SBOM과는 다를 수 있다.** [연계 도구](../tools/sbom_receipt.py)는 한 실행의 [공통 시험 7개 조합](../verification/jdks.csv)을 같은 계열끼리 대조하고, 기준 Maven의 전체 좌표·classifier·SHA-256이 [검증 CycloneDX](README.md)와 정확히 같은지 확인한다. 두 계열의 [빌드 영수증](../artifacts/integrity.md)도 현재 잠금 명세와 SBOM으로 다시 계산해 원본과 대조한다.

## 로컬 JAR을 다시 읽는 경우

저장소 루트에서 Python 3.12 이상으로 실행한다. `run`은 [로컬 검증](../verification/README.md) 한 번의 결과 디렉터리다. 각 조합의 `test-classpath.txt`가 가리키는 Maven·Gradle 캐시가 그대로 있어야 한다. **신뢰하는 로컬 경로 목록에만** `--input`을 쓴다. 도구는 누락된 JAR을 내려받거나 캐시를 고치지 않는다.

```sh
run=build/verification/run-yp_e9vyw
out=build/phase8/32/local.json
python3 -m tools.sbom_receipt --input "$run" --output "$out" &&
python3 -m tools.sbom_receipt --input "$run" --verify "$out"
```

- `--output`은 모든 대조를 통과한 뒤 입력 디렉터리 밖의 `build/` 아래에 JSON을 쓴다. 실행별로 새 경로를 쓴다. `--verify`는 같은 입력으로 다시 계산해 **명세 전체 바이트**가 다르면 실패한다. 차이가 나면 명세를 덮어쓰지 말고 먼저 해당 조합의 캐시·좌표와 영수증을 확인한다.
- `lines`의 계열별 `jobs`는 조합별 입력 파일의 크기·SHA-256이다. 클래스 경로의 순서나 절대 경로만 달라져도 이 값은 달라진다. `jars`는 해당 계열의 모든 조합에서 일치한 PURL별 SHA-256이다. [배포 JAR 관측값](../artifacts/checksums.csv)과 일치한 `matched`와 대조 대상이 아닌 `out_of_scope`를 구분한다. 후자도 검증 SBOM에서 빠지거나 해시가 바뀌면 실패한다.
- `verification_resolved`와 `build_receipt`는 각각 `sbom/verification-resolved-<계열>.cdx.json`과 `sbom/receipt-<계열>.json`의 크기·SHA-256이다. `sbom_snapshot`은 두 쌍의 [시점 ID](history.md)다. `runtime_pom.commit`은 관리 기준인 실행환경 커밋이지 이 검증 프로젝트나 개별 JAR의 빌드 커밋이 아니다.

## Actions에서 받은 기록만 있는 경우

[같은 실행·시도의 산출물](../verification/summary.md)을 조합별 `<조합>/parity.json`과 두 계열의 `sbom/`으로 배치한다. 아래 예시는 [52443739509 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509/attempts/1)의 기록이다.

```sh
hosted=build/phase8/31/hosted-52443739509
out=build/phase8/32/hosted.json
python3 -m tools.sbom_receipt --parity-input "$hosted" --output "$out" &&
python3 -m tools.sbom_receipt --parity-input "$hosted" --verify "$out"
```

`--parity-input`은 **작업에서 기록한 좌표와 해시**만 대조한다. 원격 JAR을 다시 읽는 검사가 아니다. `verification-reports/snapshot.md`가 있으면 시점 ID도 대조하고 보고서의 검증 커밋을 `reported_verification_commit`에 남긴다. 경로 목록과 `parity.json`을 섞거나 한쪽으로 대체할 수 없다. 같은 내용이 여러 실행에 나타날 수 있으므로 실행 번호·시도·ZIP 출처는 [Actions 기록](../verification/actions.md)에서 별도로 확인한다.

[Java 검증](../.github/workflows/verification.yml)의 새 `matrix-report` 단계가 성공하면 `verification-reports/sbom-receipt.json`도 14일간 보관한다. 같은 실행에서 받은 조합별 자료와 보고서를 위 구조로 풀고 다음처럼 대조한다. 위 예시의 과거 실행에는 이 파일이 없으므로 로컬에서 생성한 명세를 사용한다.

```sh
python3 -m tools.sbom_receipt --parity-input "$hosted" --verify "$hosted/verification-reports/sbom-receipt.json"
```
## 2026-12-29 대조 결과

위 로컬 실행과 Actions 기록에서 두 SBOM과 두 영수증의 시점 ID가 `27b3403016624fe2f33f8d0f2478b2cecf988c21a5a6351105f432e5bde83f00`으로 같았다. 아래 JAR 수는 조합별로 더하지 않은 계열별 좌표 수다. SHA-256은 앞 12자리만 표시했다.

| 계열 | 공통 조합 | JAR | 배포 일치 | 범위 밖 | 검증 SBOM | 빌드 영수증 |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 4.3.2 | 4 | 23 | 17 | 6 | `82ad3a4c70b5` | `1e9338f0c299` |
| 5.1.0-Beta-2 | 3 | 25 | 19 | 6 | `b58edb1fe47e` | `7eceba5a63b4` |

### 웹 예제 WAR도 함께 고정할 때

`war43`, `war51`에 [비교할 실제 WAR](trace.md)의 경로를 지정한다. 계열은 **비교 기준**이고, WAR가 해당 Maven 시험에서 생성됐다는 뜻이 아니다.

```sh
set -- --input "$run" --war 4.3.2 "${war43:?WAR 경로}" --war 5.1.0-Beta-2 "${war51:?WAR 경로}"
python3 -m tools.sbom_receipt "$@" --output build/phase8/32/web.json &&
python3 -m tools.sbom_receipt "$@" --verify build/phase8/32/web.json
```

`war.sha256`은 전체 WAR, `war.managed`는 관리 SBOM, `war.trace.sha256`은 [WAR 대조 영수증](../tools/artifact_trace.py)을 새로 계산한 해시다. 4.3.2 Servlet API 제외본(`a1161ecbb27b`, 59개)과 5.1 개발본(`a9754f0b8855`, 61개)을 대조했을 때 이전 영수증과 각각 `380d57bbec78`, `aefcb424f3f1`로 일치했다. 두 목록에서 모두 찾지 못한 JAR은 각각 47개, 44개였다. 미관측을 오류로 간주하지 않는다.

명세·캐시·WAR·JAR은 로컬에만 둔다. 이 검사는 파일 간 일관성을 확인한다. [JUnit 결과](../verification/summary.md), 파일 출처 인증, 패치 효과, 실제 배포 구성이나 재배포 권한은 판정하지 않는다.
