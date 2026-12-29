# 핵심 권고 38건의 Spring 수정판 근거

**2026-12-29 13:06 KST 재대조:** [Spring 공개 목록](https://spring.io/security/)의 [구조화 자료](https://spring.io/page-data/security/page-data.json)를 다시 정규화해 [검토 원장](egov.3.csv)의 기존 핵심 후보만 대조했다. 38건 모두 일치했고 차이·근거 제한·누락은 각각 0건이었다. 공개일·제품·등급·대표 좌표와 두 계열의 대조 구간·좌표, 수정판 버전·지원 형태, 공개 수정판 목록을 확인했다.

- 공개일별로 2026-11-19 **29건**, 2026-12-17 **9건**이다. Framework 19건, Integration 15건, Security 4건이다.
- `4.3.2`의 후보 31건과 `5.1.0-Beta-2`의 후보 38건, 총 **69개 검토 단위**에 대해 해당 관리 버전 구간의 수정판 표기는 모두 `enterprise`였다. 나머지 7개 대조 행은 `4.3.2`의 기존 범위 밖 기록이다.
- `enterprise`는 Spring의 지원 형태다. 해당 버전의 공개 다운로드·재배포 권리나 [표준프레임워크 조치 이력](../history/official.csv)을 뜻하지 않는다. `oss`도 다른 계열을 포함한 참고값이며 호환 교체판으로 판정하지 않는다.

## 공개일과 수정판별 원문 찾기

각 번호는 `CVE-2026-` 뒤의 번호이며 링크는 Spring 개별 권고다. 두 실행환경 열은 [관리 버전](../compatibility/runtime.csv)이 속한 구간의 **Spring 상용 지원 수정판**이다. `—`는 해당 관리 버전이 구간 밖이라는 기존 기록이다. 개별 페이지 본문을 수집한 것이 아니라 목록의 식별자와 원장·[제품별 근거](../reviews/README.md)의 원문 주소를 대조했다.

| 제품 | 공개일 | 4.3.2 | 5.1.0-Beta-2 | Spring 공개 수정판 (`oss`) | 건수 | Spring 원문 번호 |
| --- | --- | --- | --- | --- | ---: | --- |
| Framework | 2026-11-19 | 5.3.51 | 6.2.21 | 7.0.11 | 10 | [59374](https://spring.io/security/cve-2026-59374/), [59389](https://spring.io/security/cve-2026-59389/), [59390](https://spring.io/security/cve-2026-59390/), [59391](https://spring.io/security/cve-2026-59391/), [59392](https://spring.io/security/cve-2026-59392/), [59393](https://spring.io/security/cve-2026-59393/), [59398](https://spring.io/security/cve-2026-59398/), [59429](https://spring.io/security/cve-2026-59429/), [59430](https://spring.io/security/cve-2026-59430/), [59431](https://spring.io/security/cve-2026-59431/) |
| Framework | 2026-11-19 | — | 6.2.21 | 7.0.11 | 3 | [59394](https://spring.io/security/cve-2026-59394/), [59418](https://spring.io/security/cve-2026-59418/), [59419](https://spring.io/security/cve-2026-59419/) |
| Framework | 2026-12-17 | 5.3.52 | 6.2.22 | 7.0.11 | 1 | [123897](https://spring.io/security/cve-2026-123897/) |
| Framework | 2026-12-17 | 5.3.52 | 6.2.22 | 7.1.1 / 7.0.12 | 5 | [123889](https://spring.io/security/cve-2026-123889/), [123896](https://spring.io/security/cve-2026-123896/), [59451](https://spring.io/security/cve-2026-59451/), [59495](https://spring.io/security/cve-2026-59495/), [59496](https://spring.io/security/cve-2026-59496/) |
| Integration | 2026-11-19 | 5.5.23 | 6.5.12 | 7.1.3 / 7.0.8 | 9 | [59363](https://spring.io/security/cve-2026-59363/), [59364](https://spring.io/security/cve-2026-59364/), [59365](https://spring.io/security/cve-2026-59365/), [59381](https://spring.io/security/cve-2026-59381/), [59405](https://spring.io/security/cve-2026-59405/), [59416](https://spring.io/security/cve-2026-59416/), [59438](https://spring.io/security/cve-2026-59438/), [59443](https://spring.io/security/cve-2026-59443/), [59444](https://spring.io/security/cve-2026-59444/) |
| Integration | 2026-11-19 | — | 6.5.12 | 7.1.3 / 7.0.8 | 3 | [59362](https://spring.io/security/cve-2026-59362/), [59382](https://spring.io/security/cve-2026-59382/), [59383](https://spring.io/security/cve-2026-59383/) |
| Integration | 2026-12-17 | 5.5.24 | 6.5.13 | 7.2.1 / 7.1.4 / 7.0.9 | 2 | [123882](https://spring.io/security/cve-2026-123882/), [59494](https://spring.io/security/cve-2026-59494/) |
| Integration | 2026-12-17 | — | 6.5.13 | 7.2.1 / 7.1.4 / 7.0.9 | 1 | [59497](https://spring.io/security/cve-2026-59497/) |
| Security | 2026-11-19 | 5.8.29 | 6.5.13 | 7.1.3 / 7.0.9 | 4 | [59273](https://spring.io/security/cve-2026-59273/), [59329](https://spring.io/security/cve-2026-59329/), [59331](https://spring.io/security/cve-2026-59331/), [59400](https://spring.io/security/cve-2026-59400/) |

같은 제품·공개일에도 공개 수정판이 다를 수 있다. 예를 들어 12월 Framework의 `123897`에는 그날의 다른 5건과 달리 `7.0.11`이 기재됐다. 날짜나 제품 대표값으로 채우지 않는다.

## 오프라인에서 다시 대조하기

저장소 루트에서 Python 3.12 이상으로 실행한다. 입력은 [동기화](sync.md)한 **전체 정규화 JSON**이다. 이전 입력과 이번 입력의 SHA-256은 모두 `d8ff425f24fe1aaa97c5513f6a947dc54a4cbbf7a43e736f8be3eea01d239d6c`였으며, 핵심 38건 중 `revisions`에 변경이 기록된 건은 없었다. 해시는 정규화 파일의 식별값이지 공급자 서명이나 개별 권고 본문이 같다는 증거는 아니다.

```sh
python3 -m tools.advisory_evidence --previous build/phase7/public-spring.json \
  --input build/phase8/13/public-spring.json --output build/phase8/13/evidence.json
```

[대기열](triage.md)의 `comparison`만으로는 수정판 차이를 알 수 없다. 날짜 하한으로 정정된 행을 놓치지 않도록 `review.csv`가 아닌 JSON에서 원장에 이미 있는 핵심 ID만 찾아 대조한다. 미등록 ID는 결과에 넣지 않는다. 기존 `decision`과 버전 출처는 `lines`에 그대로 남긴다. 양 끝을 포함해 해당 버전 구간의 `artifacts`가 있으면 대표 좌표 대신 쓰며, 공개 수정판은 모든 구간의 `availability=oss`에서 모은다.

| `records[].comparison` | 확인할 내용 |
| --- | --- |
| `same` | 대조 가능한 필드가 일치했다. 제목·개별 본문·변경 일시·사용 조건·실제 반영 여부는 이 입력으로 확인할 수 없다. |
| `changed` | `differences`에서 필드별 `ledger`와 `spring` 값을 확인한다. 다른 필드가 `limited`에 함께 남을 수도 있다. |
| `limited` | 비교할 수 없는 항목이 있다. `limited`의 경계·수정판·지원 형태를 원문에서 확인한다. `?`는 지원 형태 미기재다. |
| `missing` | 입력에 해당 ID가 없다. 입력 범위와 원문부터 확인하며 철회나 해결로 해석하지 않는다. |

다음 수집분은 **다른 파일**로 보관한다. 이전 정규화 JSON이 있을 때만 `--previous`를 지정하면 `revisions`에 두 입력의 공개일·제품·등급·대표 좌표 및 전체 구간별 경계·좌표·수정판·지원 형태 차이(`before`, `after`)가 추가된다. 배열 순서만 바뀐 경우는 제외한다. 한쪽에만 있는 ID는 `present`로 표시한다. 원장에 없는 다른 버전 구간의 변경 때문에 `same`에도 `revisions`가 있을 수 있다. 최초 대조에서 이 필드가 없는 것은 변경 이력이 없다는 뜻이 아니다.

```sh
python3 -m tools.advisory_evidence --previous build/phase8/13/public-spring.json \
  --input build/phase8/13/public-spring-next.json --output build/phase8/13/evidence-next.json
```

출력은 `build/` 아래 별도 JSON으로 제한한다. 충돌하는 중복·원문 주소 불일치·잘못된 입력으로 명령이 실패하면 이전 결과를 최신으로 사용하지 않는다. 차이·누락·근거 제한은 명령 오류가 아니라 사람이 [원문과 기존 근거를 다시 확인할 항목](../reviews/README.md#다시-검토할-때)이다. 원장과 승인 상태를 자동으로 바꾸지 않는다.
