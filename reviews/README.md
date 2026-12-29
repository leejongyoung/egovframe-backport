# 공개 권고의 사용 조건과 검토 상태

[검토 대기열](../advisories/triage.md)에서 버전과 BOM이 일치한 **후보**만 대상으로 한다. 원문에서 확인할 조건과 유지보수자가 볼 자료를 계열별로 분리한다. 서비스 환경을 조회하지 않으며 이 표로 실제 노출이나 패치 적용을 판정하지 않는다.

| 제품 | 공개 권고 | 4.3.2 | 5.1.0-Beta-2 | 사용 조건·확인 사항 |
| --- | ---: | ---: | ---: | --- |
| [Framework](framework.md) | 19 | 16 | 19 | [근거](framework.csv) |
| [Security](security.md) | 4 | 4 | 4 | [근거](security.csv) |
| [Integration](integration.md) | 15 | 11 | 15 | [근거](integration.csv) |

두 계열에 공통인 31건은 각각 검토한다. 따라서 38개 권고에 69개 검토 단위가 있다. [Boot 지원 경로](boot.md)와 [Boot 대조표](boot.csv)는 별도다. 이전 조치 대조는 [기존 이력](../history/README.md)을 사용한다.

## 근거를 추가할 때

1. [공개 권고 원장](../advisories/egov.3.csv)에서 새로 검토할 `(cve, line)`을 확인한다. `기존 BOM 백포팅 후보`인 계열만 해당 제품 CSV에 한 번씩 적는다. 원문 URL `advisory`는 원장의 값과 같아야 한다.
2. `condition`에는 공개된 정상 사용 조건, `check`에는 유지보수자가 확인할 설정 문서·배포 명세·공급자 자료를 쓴다. 새 근거나 재분류로 판단이 바뀌면 상태도 같은 PR에서 검토한다.
3. `python3 -m tools.reviews check`로 누락, 중복, 계열·제품·근거 불일치를 확인한다. `python3 -m tools.report --output build/reports/index.html`로 [검토 화면](../reports/README.md)을 다시 만든다.

## 사람이 상태를 기록할 때

[decisions.csv](decisions.csv)는 확인한 사항이 있을 때만 추가한다. `(cve, line)`당 현재 상태 한 행만 두며, 변경 전 근거는 커밋 이력에 남긴다. **행이 없으면 대기**다. 조건표를 작성했거나 자동 검사가 통과한 것만으로 완료 처리하지 않는다.

| `state` | 기록 기준 |
| --- | --- |
| `reviewing` | 담당자가 문서 대조를 시작했다. |
| `needs-confirmation` | 출처나 적용 범위에 관해 공급자 확인이 필요하다. |
| `reviewed` | 해당 계열의 문서 검토를 마쳤다. 공급자 조치 완료를 뜻하지 않는다. |
| `deferred` | 보류 사유와 재검토 조건을 남겼다. |

`reason`에는 확인 근거·남은 질문을 한 줄로, `source`에는 Spring, 표준프레임워크, Maven Central 또는 GitHub에서 다른 사람이 확인할 수 있는 HTTPS 원문 링크를 적는다. 외부에 공개되지 않은 설정·개인정보·인증 정보는 기록하지 않는다. 공급자의 공식 조치 여부는 이 상태와 무관하게 [공식 공지](../history/official.csv)로만 갱신한다.
