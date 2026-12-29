# 실행환경별 공개 권고 검토 대기열

[Spring 공개 자료를 정규화](sync.md)한 JSON을 저장소의 [관리 버전](../compatibility/runtime.csv), [세 제품군의 BOM 좌표](../compatibility/bom.csv), [공식 조치 이력](../history/official.csv), [기존 검토표](README.md)와 대조한다. **검토 순서를 정하는 자료**다. 시스템을 조회하지 않으며, 설치 여부·영향·조치 완료를 판정하지 않는다.

저장소 루트에서 Python 3.12 이상으로 실행한다. 아래 예시는 이미 저장한 Spring 목록을 사용하므로 두 명령 모두 오프라인이다.

```sh
python3 -m tools.sync --input build/spring-index.json --output build/advisories.json
python3 -m tools.triage --input build/advisories.json --since 2026-11-17 --output build/review.csv
```

`--since`는 공개일 **당일 포함** 하한(`YYYY-MM-DD`)이다. 생략하면 이전 공개분도 모두 대조한다. 같은 CVE의 동일한 입력은 한 번만 처리하고 내용이 충돌하면 중단한다. 출력은 `build/` 아래의 CSV로 제한한다. 성공할 때만 기존 생성물을 교체하며, `egov.3.csv`와 `prior.csv`를 수정하지 않는다.

## 읽는 순서

한 행의 키는 `cve`와 `line`이다. **`queue`와 `action`을 먼저 보고**, 같은 행의 근거를 확인한다. 제외한 행도 남기므로 출력 행 수는 후보 수가 아니다.

| 열 | 의미 |
| --- | --- |
| `cve`, `published`, `project`, `severity`, `advisory` | Spring 식별자, 공개일, 제품군, 등급, 원문 링크 |
| `line`, `version` | 실행환경과 해당 제품의 관리 버전 원문. 다른 계열이나 수동 검토표의 버전으로 빈칸을 채우지 않는다. |
| `ranges`, `modules`, `bom_modules` | 관리 버전이 들어가는 구간들(`; ` 구분), 해당 구간의 전체 좌표, 그중 같은 계열·제품 BOM에 있는 좌표. 좌표는 `groupId:artifactId` 단위로 비교한다. |
| `match` | 관리 버전과 모듈만으로 얻은 아래의 기계적 대조 결과 |
| `official_project`, `reviewed` | 같은 계열·CVE의 공식 이력 제품명과 수동 검토표의 기존 판정. 빈칸은 해당 표에 행이 없다는 뜻이다. |
| `comparison` | `new` 수동 검토 없음, `limited` 기준 버전 또는 경계 근거 부족, `same` 비교한 근거 일치, `changed` 근거 차이로 재대조 필요 |
| `queue`, `action` | 이력과 기존 검토를 반영한 최종 분류와 사람이 이어서 확인할 일 |

`match`는 다음처럼 읽는다.

- `core`: 구간에 해당하며 Framework·Security·Integration BOM의 같은 제품에서 좌표가 하나 이상 일치한다. `modules`에는 있지만 `bom_modules`에는 없는 모듈은 따로 확인한다.
- `optional`: 구간에 해당하지만 세 BOM 밖의 별도 제품이다. Boot 빌드 도구, LDAP, AI 등은 제품 버전으로 모든 모듈 버전이나 사용 여부를 확정하지 않는다.
- `unmapped`: 해당 제품의 관리 버전이 없거나, 구간은 맞지만 좌표가 없거나 핵심 제품 BOM과 연결되지 않는다. 예를 들어 Spring Cloud의 버전을 Spring Cloud Gateway의 버전으로 대신 쓰지 않는다.
- `unknown`: 버전이나 경계를 해석할 수 없다. 빈 구간 목록, 상한 누락, 역전된 경계도 포함한다. `unmapped`와 마찬가지로 추가 근거가 필요하다.
- `outside`: 해석 가능한 모든 구간에서 이 관리 버전이 벗어난다. 사용자가 재정의한 버전에는 이 결론을 적용할 수 없다.

숫자 3~4자리 묶음을 정수 단위로 비교한다. `-egov.N`, `.RELEASE`는 숫자 비교에서만 떼고, 네 번째 숫자가 없으면 0으로 본다. `introduced`와 `last-affected`는 양 끝을 포함하고 `introduced`가 **생략**된 경우만 하한 없이 `이전`으로 표시한다. `fixes`로 경계를 추정하지 않는다. 구간별 `artifacts`가 있으면 그 구간에서는 대표 좌표 대신 사용한다. 여러 구간에 걸치면 해당 구간의 좌표만 합친다.

## 공식 이력과 기존 판정이 우선하는 경우

1. 해당 계열의 공식 이력이 있으면 `queue=listed`로 남기고 핵심 후보에서 제외한다. 예를 들어 `CVE-2026-59270`은 5.1.0-Beta-2에서만 `listed`이고, 4.3.2에서는 `prior`다. 양쪽 모두 수치상 `match=core`여도 결과가 다르다.
2. 기존의 ‘이전 권고: 반영 여부 확인’은 `prior`로 유지한다. 이력이나 기존 판정이 있어도 근거가 달라졌다면 `comparison=changed`와 `action`을 보고 원문부터 다시 대조한다.
3. 그 밖의 근거 차이는 `queue=changed`로 분리한다. 공개일·제품·등급과 대조 가능한 버전·해당 구간·좌표·기존 후보/범위 밖 판정을 비교한다. `same`도 사용 조건이나 수정판까지 검증했다는 뜻이 아니다. 공지일(2026-11-17) 이전 또는 당일의 `core`·`optional`은 신규 후보가 아닌 `prior`로 보낸다. 나머지는 `match`를 따른다.

표준 출력은 건수만 요약한다. **2026-11-19의 90건과 12-17의 58건**을 대조하면 고유 권고 148건, 두 계열 296행이다. `queue=core`만 세면 4.3.2는 31건, 5.1.0-Beta-2는 38건으로, 공통 31건과 후자만 7건을 합쳐 고유 38건이다. `listed`·`prior`와 근거 차이(`comparison=changed`)는 계열별 행 수이며 서로 겹칠 수 있다. 이후 새 권고가 추가되면 같은 하한이라도 집계가 달라진다. 수동 검토를 갱신할 때는 [원문 대조 절차](README.md#갱신-절차)를 따른다.
