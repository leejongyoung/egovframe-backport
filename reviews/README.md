# 공개 권고의 사용 조건과 검토 상태

[검토 대기열](../advisories/triage.md)에서 버전과 BOM이 일치한 **후보**만 대상으로 한다. 원문에서 확인할 조건과 유지보수자가 볼 자료를 계열별로 분리한다. 서비스 환경을 조회하지 않으며 이 표로 실제 노출이나 패치 적용을 판정하지 않는다.

| 제품 | 공개 권고 | 4.3.2 | 5.1.0-Beta-2 | 검토 단위 | 배정할 때 찾을 역할과 확인 자료 |
| --- | ---: | ---: | ---: | ---: | --- |
| [Framework](framework.md) | 19 | 16 | 19 | 35 | 애플리케이션 구성 담당자 · [바인딩·웹 처리·메시징 등 기능별 설정](framework.csv) |
| [Security](security.md) | 4 | 4 | 4 | 8 | 인증·인가 설정 담당자 · [인증 방식·접근 정책·클라이언트 등록 정보 처리](security.csv) |
| [Integration](integration.md) | 15 | 11 | 15 | 26 | 메시지 연계 담당자 · [어댑터·메시지 흐름·저장소 구성](integration.csv) |
| 합계 | **38** | **31** | **38** | **69** | |

두 계열에 공통인 31건은 각각 검토한다. 나머지 7건은 `5.1.0-Beta-2`만 대상이다. [Boot 지원 경로](boot.md)와 [Boot 대조표](boot.csv)는 별도다. 이전 조치 대조는 [기존 이력](../history/README.md)을 사용한다.

## 담당자별로 나눠 보기

저장소 루트에서 Python 3.12 이상으로 실행한다. 네트워크 연결은 필요 없다.

```sh
python3 -m tools.reviews check
python3 -m tools.review_queue --output build/phase4/review-queue.csv --scope-output build/phase6/review-scope.csv
```

**먼저 `review-scope.csv`에서 제품과 역할을 고른다.** [공개 권고 원장](../advisories/egov.3.csv)의 핵심 후보를 제품 → 공개 등급(높은 순) → CVE 순으로 한 권고당 한 행씩 모은다. `role`은 필요한 업무 지식에 따른 추천 역할이지 실제 배정이나 승인이 아니다. `--scope-output`을 생략하면 기존 대기열만 만든다.

- `units`는 `lines`에 나열한 대상 계열 수다. `advisory`는 Spring 공개 원문, `evidence`는 `(cve, line)`으로 찾을 제품별 조건표다.
- `_43`은 `4.3.2`, `_51`은 `5.1.0-Beta-2`다. 각 계열의 상태(`state`), 관리 버전(`version`), 모듈(`modules`), 버전 근거(`version_source`), 확인할 질문(`check`)을 따로 읽는다. **빈 계열은 대상이 아니며 `pending`은 대상이지만 상태 기록이 없는 경우**다.
- 예를 들어 [CVE-2026-59394](https://spring.io/security/cve-2026-59394/)는 `5.1.0-Beta-2` 한 건만 대기열에서 찾는다. [CVE-2026-59331](https://spring.io/security/cve-2026-59331/)은 같은 인증 설정을 묻더라도 두 계열의 버전과 근거를 각각 대조한다.

`review-queue.csv`는 **완료·보류를 포함한 전체 검토 단위**를 실행환경 → 제품 → 공개 등급(높은 순) → CVE 순으로 보여 준다. `line`과 `project`로 담당 범위를 좁히고 `state`로 다음 작업을 고른다. 새 권고를 수집하는 [주간 대조표](../advisories/triage.md)와는 다르다. 출력은 `build/` 아래의 UTF-8 CSV로만 만든다. 표 계산기에서는 모든 열을 텍스트로 가져온다.

- `version`, `modules`, `range`, `fixes`, `version_source`는 [권고 원장](../advisories/egov.3.csv)에서 해당 계열의 값만 가져온다. `version_source`는 버전 근거이지 담당자의 검토 기록이 아니다.
- `condition`, `check`, `advisory`는 위 제품별 근거에서 가져온다. `state`, `reason`, `source`는 [decisions.csv](decisions.csv)에서 같은 `(cve, line)`으로만 연결한다. 기록이 없으면 `pending`과 빈 근거 두 칸으로 표시한다.
- 두 출력 파일은 같은 원장에서 만든 조회용 자료다. 수정·커밋하거나 원장으로 다시 가져오지 않는다. 같은 입력으로 다시 만들면 같은 결과가 나온다. 검사가 실패하면 이전 출력은 최신 자료가 아니므로 원장부터 바로잡고 다시 실행한다.

## 한 건을 맡고 승인하기

1. **배정:** 유지보수자는 같은 `(cve, line)`의 진행 중인 변경이 없는지 확인한다. 비공개 검토 PR에 제품·계열·CVE를 적고 담당자 한 명과 작성자가 아닌 검토자를 지정한다. 인계할 때는 그 PR의 담당자를 바꾸고 남은 질문과 다음 확인 자료를 남긴다. 별도 담당자 원장을 만들지 않는다.
2. **대조:** 담당자는 `advisory`의 사용 조건·버전 범위·수정판과 `version_source`의 태그·관리 버전, [BOM 좌표](../compatibility/bom.csv)를 직접 대조한다. `check`에서 확인한 사실과 확인하지 못한 사항을 구분해 PR에 계열별로 적고 공개 원문과 해당 절 또는 좌표를 첨부한다. 같은 CVE라도 다른 계열의 결론을 옮기지 않는다.
3. **승인:** 검토자는 원문에서 해당 계열의 근거를 독립적으로 확인하고 변경 전후 행과 위 두 명령의 결과를 대조한다. 근거가 부족하면 보완을 요청한다. `reviewed` 변경은 별도 검토자가 해당 변경본을 명시적으로 승인한 뒤에만 병합한다. 승인 기록은 PR에 남긴다. 자동 검사나 정상 기능 시험은 이 승인을 대신하지 않는다.

## 근거를 추가할 때

1. [공개 권고 원장](../advisories/egov.3.csv)에서 새로 검토할 `(cve, line)`을 확인한다. `기존 BOM 백포팅 후보`인 계열만 해당 제품 CSV에 한 번씩 적는다. 원문 URL `advisory`는 원장의 값과 같아야 한다.
2. `condition`에는 공개된 정상 사용 조건, `check`에는 유지보수자가 확인할 설정 문서·배포 명세·공급자 자료를 쓴다. 새 근거나 재분류로 판단이 바뀌면 상태도 같은 PR에서 검토한다.
3. `python3 -m tools.reviews check`로 누락, 중복, 계열·제품·근거 불일치를 확인한다. `python3 -m tools.report --output build/reports/index.html`로 [검토 화면](../reports/README.md)을 다시 만든다.

## 사람이 상태를 기록할 때

[decisions.csv](decisions.csv)는 확인한 사항이 있을 때만 추가한다. `(cve, line)`당 현재 상태 한 행만 두며, 변경 전 근거는 커밋 이력에 남긴다. **행이 없으면 대기**다. 배정만으로 행을 만들거나 표시용 `pending`을 저장하지 않는다.

| `state` | 기록 기준 |
| --- | --- |
| `reviewing` | 담당자가 문서 대조를 시작했다. |
| `needs-confirmation` | 출처나 적용 범위에 관해 공급자 확인이 필요하다. |
| `reviewed` | 해당 계열의 문서 검토를 마쳤다. 공급자 조치 완료를 뜻하지 않는다. |
| `deferred` | 보류 사유와 재검토 조건을 남겼다. |

`reason`에는 확인 근거·남은 질문을 한 줄로, `source`에는 Spring, 표준프레임워크, Maven Central 또는 GitHub에서 다른 사람이 확인할 수 있는 HTTPS 원문 링크를 적는다. 외부에 공개되지 않은 설정·개인정보·인증 정보는 기록하지 않는다. 공급자의 공식 조치 여부는 이 상태와 무관하게 [공식 공지](../history/official.csv)로만 갱신한다.

## 다시 검토할 때

Spring 원문 정정, 실행환경 태그·POM·BOM 변경, 제품별 `condition`·`check` 수정, 센터 공지나 공급자 답변, 기존 링크의 소실·내용 변경, 보류 조건 충족이 계기다. 대기열 생성기는 외부 원문의 변경을 감지하거나 상태를 자동으로 바꾸지 않는다.

- 유지보수자는 영향을 받는 `(cve, line)`을 다시 배정한다. 기존 결론의 근거가 달라졌다면 해당 PR에서 `reviewed`를 그대로 두지 않는다. 대조를 시작했으면 `reviewing`, 공급자 답변이 필요하면 `needs-confirmation`으로 근거와 함께 갱신한다. 유효한 근거가 전혀 없으면 기존 행을 제거해 대기로 돌린다.
- 후보에서 빠진 계열은 제품별 근거와 해당 상태 행을 같은 변경에서 제거한다. 새 후보는 검토 근거부터 추가하고 사람의 확인 전까지 대기로 둔다. 두 명령을 다시 실행하고 변경된 근거로 재승인을 받는다.
