# 내부 릴리스 후보 검토

**두 계열 모두 보류다.** `egov.3`은 검토 차수이지 배포 버전이 아니다. 공통 시험이 통과해도 실행환경 원본의 재현, 수정·재배포 권리, 패치와 후보 채택은 별도로 확인한다.

## 한 실행으로 검토서 만들기

저장소 루트에서 Python 3.12를 사용한다. `RUN`은 [연동 시험까지 마친 결과](../verification/README.md#전체-조합-검사) 한 곳, `--repository`는 [관리 모듈 캐시](../upstream/cache.md), `--rebuild`는 [두 원본 트리의 대조 JSON](../artifacts/rebuild-report.md)으로 바꾼다. 아래는 로컬 경로 예시다. 재빌드용 센터 캐시와 권리 대조용 캐시는 다르다.

```sh
RUN=build/verification/run-yp_e9vyw
python3 -m tools.candidate --input "$RUN" \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --output build/phase8/35/candidate.md --strict
```

- 권리 담당자가 [최신 비공개 검토표와 근거 문서](../upstream/permissions.md)를 제공한 경우에만 `--reviews "$REVIEWS"`를 추가한다. 이전 결과 CSV나 승인 건수는 입력이 아니다. 캐시와 재빌드 JSON은 각각 생략할 수 있지만 해당 항목은 **미대조·보류**다.
- 기본 종료 코드 `0`은 작성 성공이다. `--strict`는 어느 한 계열이라도 보류면 같은 검토서를 남기고 `1`로 끝난다. 명시한 파일 누락, 잠금·검토 이력 오류, 재빌드 범위·해시 기록 충돌 등은 `2`다. 이전 출력은 이번 결과가 아니다.
- 출력은 입력과 분리한 저장소 `build/` 아래의 `.md`로 한정한다. 검토표·원장을 변경하거나 패치·배포 파일을 만들지 않는다. 검토서와 비공개 입력은 외부에 올리지 않는다.
- 같은 근거로 [오프라인 후보 현황판](candidate-board.md)을 만들면 계열별 수치와 보류 이유를 구분해 검색할 수 있다.

## 자동 대조 범위

| 항목 | 통과에 필요한 근거 |
| --- | --- |
| 지정 실행 | [통합 검증](../verification/summary.md)에서 JUnit XML·시험 목록·검증 SBOM·영수증을 재집계한다. [시험 JAR](../verification/parity.md)은 로컬 클래스 경로 또는 조합별 영수증 한 종류로 대조한다. Maven과 Gradle이 같아도 기준 Maven 전체 목록의 좌표·분류자·버전·SHA-256이 같은 계열 SBOM과 다르면 보류한다. |
| 교차 OS | 지정 실행과 별도인 [Linux·Windows·macOS 보관본](../verification/platform.md)을 현재 시험 입력과 대조한다. 공통 근거가 누락되거나 다른 시도가 섞이면 양쪽을, 한 계열의 시험 실패는 해당 계열을 보류한다. |
| 공개 권고 | [담당자 결정과 이력](../reviews/README.md)을 대조한다. 행이 없으면 `pending`이다. 핵심 권고의 `(CVE, 계열)`마다 `reviewed`와 같은 근거·PR의 독립 승인이 필요하다. 누락·변경·철회된 이력으로 완료를 계산하지 않는다. [Boot](../reviews/boot.md)는 별도다. |
| 실행환경 | [릴리스](../artifacts/releases.csv)의 태그·커밋·루트 POM과 [센터 원장](../artifacts/build-inputs.json)의 계열별 JAR 좌표·크기·해시를 확인한다. 모듈별 `target`과 센터 대조 결과에서 전체 파일 일치를 다시 집계한다. 누락 JAR은 비교 분모에서 빠져도 보류 사유다. 클래스 일치나 대체 빌드로 보충하지 않는다. |
| 관리 모듈 | [잠금 원장](../artifacts/evidence-lock.json)을 확인한 뒤 [권리 관문](../upstream/permissions.md)을 다시 실행한다. 태그별로 POM 전용 BOM을 제외하고 캐시 일치와 소스 대응·라이선스·재배포 세 항목 충족을 구분한다. 파일 일치만으로 권리를 인정하지 않는다. |

**2026-12-29 대조 예시.** 로컬 실행과 [Actions 실행](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509)을 따로 집계했을 때 각각 13/13조합과 두 기준 SBOM 대조가 통과했다. [교차 OS](../verification/platform.md)도 두 계열 모두 통과했다. 별도 권리 기록을 넣지 않은 결과는 다음과 같다. 이 수치는 다음 실행의 판정값이 아니다.

| 계열 | 핵심 권고 독립 승인 | 관리 모듈 캐시 일치 | 권리 관문 충족 | 원본 재빌드 JAR 대조 / 대상 | 전체 해시 일치 / 대조 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 0/31 | 84/84 | 0/84 | 27/28 | 0/27 |
| 5.1.0-Beta-2 | 0/38 | 99/99 | 0/99 | 31/31 | 0/31 |

## 사람이 별도로 판단할 사항

1. [4.3.2 원본 A](../verification/runtime/line43.md)는 `FieldChecks` 누락으로 MVC JAR이 없다. 센터 validation 0.9를 쓴 대조군과 합산하지 않는다. [5.1.0-Beta-2](../verification/runtime/line51.md)도 Maven 버전만으로 출처를 단정하지 않는다. JSON은 작업 트리 전체·도구·실행 명령·시험 결과를 인증하지 않는다. 실제 후보 해시와 빌드 기록을 연결한다.
2. [기여 기준](../CONTRIBUTING.md#향후-패치와-배포-준비-조건)에 따라 수정 권한, 원본·수정 커밋과 이식 차이, 변경 전후 회귀 결과, 실제 후보의 SHA-256·SBOM을 독립 검토한다. 검증용 SBOM이나 README 패치로 대체하지 않는다.
3. 담당자 권한과 철회 여부를 확인하고, 대상·용도·해시별로 후보 채택·외부 전달·배포를 따로 결정한다. [문서 제출 동의](approval.md)나 도구 옵션으로 이 보류를 해제할 수 없다.
