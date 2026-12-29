# 계열별 검토 근거와 미확인 사항

**2026-12-29 기준** [제품별 사용 조건과 확인 질문](README.md)은 핵심 후보 38건의 대상 계열 69개에 모두 있다. 그러나 [사람의 상태 기록](decisions.csv)은 0행이다. **69건 모두 계열별 대조 결과와 그 공개 출처가 원장에 없다.** 문서의 질문이 곧 확인 결과는 아니다. 원장 밖에서 검토나 배정이 있었는지는 알 수 없다.

| 실행환경 | 조건·질문 있음 | 대기 | 검토 중 | 공급자 확인 필요 | 보류 | 문서 검토 완료 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 31 | 31 | 0 | 0 | 0 | 0 |
| 5.1.0-Beta-2 | 38 | 38 | 0 | 0 | 0 | 0 |
| 합계 | **69** | **69** | **0** | **0** | **0** | **0** |

같은 권고라도 두 계열의 근거를 합치지 않는다. 공통 31건은 두 번, 두 번째 계열만 대상인 7건은 한 번 센다. [Boot](boot.md), [이전 권고](../advisories/prior.csv), [공식 조치 이력](../history/official.csv)은 이 집계에 포함하지 않는다.

## 한 건의 근거를 따라가기

저장소 루트에서 Python 3.12 이상으로 실행한다. 네트워크 연결은 필요 없다.

```sh
python3 -m tools.review_coverage --output build/phase7/coverage.csv
```

[검토 대기열](README.md)은 담당 범위·등급·버전 범위·수정판을 찾을 때 쓴다. `coverage.csv`는 **같은 `(cve, line)`에서 어떤 문서까지 연결되고 무엇이 더 필요한지** 보여 준다. 화면에는 계열별·전체 상태 수를 표시한다. 미완료는 전체에서 `reviewed`만 뺀 수로, 보류를 포함하되 대기와 따로 센다.

1. `advisory`에서 공개 원문을, `runtime_source`에서 [해당 태그의 관리 버전](../compatibility/runtime.csv)을 찾는다. `coordinates`는 모듈마다 버전을 붙인 Maven 좌표다. [권고 원장](../advisories/egov.3.csv)의 계열별 버전 출처가 각 좌표의 [BOM 원문](../compatibility/bom.csv)과 일치해야 `bom_source`로 표시한다. 이는 저장소 안의 값 비교이며 원격 문서의 최신성 검사가 아니다.
2. `check`는 [Framework](framework.csv)·[Security](security.csv)·[Integration](integration.csv) 조건표의 해당 계열 질문이다. 담당자는 필요한 설정 문서·배포 명세에서 확인한 사실과 미확인 사항을 나눈다. `reason`과 `decision_source`는 같은 계열의 상태 기록에서만 가져온다. 빈 출처를 권고나 BOM 주소로 채우지 않는다.
3. `source_relation`으로 담당자가 인용한 문서를 구별한다. `absent`는 기록 없음, `advisory`·`runtime`·`bom`은 위 세 문서 중 하나, `other`는 다른 주소다. `#` 뒤의 절 위치만 빼고 비교하며 원래 링크는 유지한다. **다른 주소가 독립 검토를 증명하지도, 같은 주소가 근거 부족을 뜻하지도 않는다.** 별도 검토자는 원문에서 결론을 직접 대조하고 [해당 변경의 PR](README.md#한-건을-맡고-승인하기)에서 승인 기록을 확인한다.

예를 들어 [CVE-2026-59331](https://spring.io/security/cve-2026-59331/)의 `spring-security-rsocket`은 [4.3.2 태그](https://github.com/eGovFramework/egovframe-runtime/blob/v4.3.2-Final/pom.xml#L82)의 [5.8.16-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom)과 [5.1.0-Beta-2 태그](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L74)의 [6.5.11-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom)을 각각 본다. 두 BOM에 좌표가 있어도 RSocket 접속 정책과 기본 인증 변환기 교체 여부는 알 수 없다. 한쪽의 확인 결과를 다른 쪽에 옮기지 않는다.

## `state`와 `remaining`으로 다음 자료 고르기

| 상태 | 확인할 내용 |
| --- | --- |
| `pending` | 상태 행 없음. 해당 계열의 `check`에 대한 대조 결과와 공개 출처를 확보하고 별도 검토자에게 원문 대조를 요청한다. |
| `reviewing` | 기록된 근거로 어디까지 대조했는지 확인하고 남은 질문과 결론을 별도 검토자가 재확인한다. |
| `needs-confirmation` | `reason`에 남은 질문에 대한 공급자의 답변과 적용 계열을 확인할 공개 원문이 필요하다. 기존 인용만으로 종결하지 않는다. |
| `deferred` | 보류 사유와 재검토 조건을 `reason`에서 확인한다. 조건 충족 시 다시 대조한다. 미배정 대기로 돌리거나 완료로 세지 않는다. |
| `reviewed` | 원장상 문서 대조 완료다. 도구는 PR의 독립 승인 여부를 검사하지 않는다. |

출력은 `build/` 아래의 조회용 UTF-8 CSV다. 표 계산기에서는 모든 열을 텍스트로 가져온다. 검증 실패 시 이전 파일을 최신 결과로 쓰지 않는다. 도구는 상태를 추가하거나 승인하지 않으며, 실제 사용·노출·패치 반영이나 공급자의 조치 여부를 판정하지 않는다.
