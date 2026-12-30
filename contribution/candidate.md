# 내부 릴리스 후보 검토

**Phase 15 · 두 계열 모두 후보 진입 보류(HOLD).** `egov.3`은 검토 차수이지 배포 버전이 아니다. 검토서는 미충족 조건을 찾기 위한 비공개 자료다. 작성 성공이나 공통 시험 통과는 패치 승인·후보 채택·외부 전달·배포 허가가 아니다.

## 한 실행으로 검토서 만들기

저장소 루트에서 Python 3.12를 사용한다. `RUN`은 [연동 시험까지 마친 결과](../verification/README.md#전체-조합-검사) 한 곳, `--repository`는 [관리 모듈 캐시](../upstream/cache.md), `--rebuild`는 [두 원본 트리의 대조 JSON](../artifacts/rebuild-report.md)으로 바꾼다. 아래는 로컬 경로 예시다. 재빌드용 센터 캐시와 권리 대조용 캐시는 다르다.

```sh
RUN=build/verification/run-xitezqam
TRANSITION=build/phase11/transition/recompile-jufx2mam
STARTERS=build/phase12/starters/run-8f2mgjx7
: "${PORTAL:?현재 소스의 포털 실행 경로}" "${FREEZE_RUN:?같은 포털의 쓰기 중지 후 복귀 실행 경로}" "${LIVE:?공유 DB 전환·장애 복귀 실행 경로}"
mise exec python@3.12.16 -- python -B -m tools.candidate --input "$RUN" \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --transition "$TRANSITION" --starters "$STARTERS" --portal "$PORTAL" \
  --freeze-run "$FREEZE_RUN" --live-run "$LIVE" --output build/phase16/candidate.md --strict
```

- 권리 담당자가 [최신 비공개 검토표와 근거 문서](../upstream/permissions.md)를 제공한 경우에만 `--reviews "$REVIEWS"`를 추가한다. 이전 결과 CSV나 승인 건수는 입력이 아니다. 캐시와 재빌드 JSON은 각각 생략할 수 있지만 해당 항목은 **미대조·보류**다.
- 기본 종료 코드 `0`은 작성 성공이다. `--strict`는 어느 한 계열이라도 보류면 같은 검토서를 남기고 `1`로 끝난다. 명시한 파일 누락, 잠금·검토 이력 오류, 재빌드 범위·해시 기록 충돌 등은 `2`다. 이전 출력은 이번 결과가 아니다.
- 출력은 입력과 분리한 저장소 `build/` 아래의 `.md`로 한정한다. 검토표·원장을 변경하거나 패치·배포 파일을 만들지 않는다. 검토서와 비공개 입력은 외부에 올리지 않는다.
- `--transition`에는 [기존 소비자 재컴파일](../verification/transition/README.md)의 `recompile-*` 한 곳을 지정한다. 같은 상위 폴더의 `public/repository`가 필요하다. 생략하면 공개 전환은 **미대조·보류**다. 새 소비자 시험의 `run-*`이나 요약 파일만으로 대신하지 않는다.
- `--starters`는 [Beta-2 스타터](../verification/transition/starters/) 네 모듈을 함께 실행한 `run-*` 디렉터리다. `build/phase12/starters/public/repository`도 그대로 둔다. 생략하면 **Beta-2만 스타터 미대조·보류**다. 부분 실행이나 `results.json`만 지정하면 입력 오류(`2`)다. `--transition`과 서로 대체하지 않는다.
- `--portal`에는 [포털](../verification/transition/portal/)의 기준·이행 후 결과가 함께 있는 `run-*` 한 곳을 지정한다. 단계별 `repository`와 영수증에 기록된 스타터 실행도 필요하다. 생략하면 **Beta-2만 포털 미대조·보류**다. 포털을 지정해도 `--starters`를 생략하면 스타터 항목은 보류다. 둘 다 지정할 때 다른 스타터 실행을 고르거나 포털 근거 일부만 제공하면 입력 오류(`2`)다.
- `--persistence`에는 같은 `--portal`의 두 WAR로 [영속 DB 전환·복원](../verification/transition/portal/)을 실행한 `receipt.json`의 **상위 폴더**를 지정한다. 생략하거나 일부 DB만 검증한 경우 Beta-2의 이 항목은 보류다. `--portal` 누락, 다른 포털 실행·WAR 해시, 실행 기록과 영수증의 불일치는 입력 오류(`2`)다.
- `--freeze-run "$FREEZE_RUN"`에는 [복귀 시험](../verification/transition/portal/persistent/freeze.py) 한 실행의 `receipt.json` 상위 폴더를 지정한다. 해당 시험에 사용한 `--portal`을 지정하고 `--starters`·`--persistence`도 같은 포털에 맞추거나 생략한다. 포털 누락, 실행 또는 기준·이행 후 WAR 해시 불일치, 기록과 영수증의 불일치는 입력 오류(`2`)다. `--freeze-run`을 생략하면 **Beta-2 쓰기 중지 후 복귀 미대조**다.
- `--live-run "$LIVE"`에는 같은 두 WAR로 [공유 DB 전환 시험](../verification/transition/portal/README.md#공유-db에서-이행판만-멈춘-경우)을 실행한 `run-*` 한 곳을 지정한다. 생략하거나 두 JDK와 세 DB를 모두 확인하지 않으면 **Beta-2 포털 공유 DB 전환·장애 복귀 미대조·부분 대조**다. 다른 포털 실행과 WAR 해시가 다르면 입력 오류(`2`)다.
- [오프라인 후보 현황판](candidate-board.md)도 같은 후보 판정을 사용한다. 전환 입력을 주지 않은 검토의 전환 상태는 미대조다.

## 자동 대조 범위

| 항목 | 통과에 필요한 근거 |
| --- | --- |
| 지정 실행 | [통합 검증](../verification/summary.md)에서 JUnit XML·시험 목록·검증 SBOM·영수증을 재집계한다. [시험 JAR](../verification/parity.md)은 로컬 클래스 경로 또는 조합별 영수증 한 종류로 대조한다. Maven과 Gradle이 같아도 기준 Maven 전체 목록의 좌표·분류자·버전·SHA-256이 같은 계열 SBOM과 다르면 보류한다. |
| 교차 OS | 지정 실행과 별도인 [Linux·Windows·macOS 보관본](../verification/platform.md)을 현재 시험 입력과 대조한다. 공통 근거가 누락되거나 다른 시도가 섞이면 양쪽을, 한 계열의 시험 실패는 해당 계열을 보류한다. |
| 공개 전환 | 두 Boot 버전의 BOM과 Framework·Security·Integration BOM을 [고정 해시](../tools/upgrade_compatibility.py)와 대조한다. 버전별 POM·Maven 종료 기록과 로그, 변경 후 JDK 17 XML의 버전·사례·건수를 현재 시험 목록과 비교한다. 원본 컴파일과 API 변경 후 시험은 별개다. 후자가 통과해도 전자의 실패는 남는다. |
| Beta-2 스타터 | 릴리스 원장의 기준 커밋을 확인하고 [실행 자료를 재집계](../verification/transition/starters/run.py)한다. Boot 3.5.16 기준 패키징·시험, 4.1.4 무수정 컴파일, 4.1.4 이행 후 패키징·시험을 분리한다. 어느 단계든 미통과 모듈이나 건너뛴 시험이 있으면 보류한다. |
| Beta-2 포털 | 릴리스 기준 커밋과 [두 WAR의 실행 근거](../verification/transition/portal/run.py)를 대조한다. 같은 소스의 Boot 3.5.16 기준과 4.1.4 이행 후 양쪽 모두 스타터 JAR·WAR 해시와 업무 시험 XML이 영수증에 맞아야 한다. 시험 실패·오류·건너뜀이 있으면 보류한다. |
| Beta-2 영속 DB | PostgreSQL·MySQL·MariaDB 세 엔진 모두에서 기준 WAR의 신청, 이행 후 WAR의 조회·승인, 별도 DB에 백업 복원 후 기준 WAR의 재처리까지 [실행 근거](../verification/transition/portal/persistent/run.py)를 대조한다. H2 시험이나 다른 실행과 합산하지 않는다. |
| Beta-2 쓰기 중지 후 복귀 | JDK 21·25 × 세 DB × 백업 직후(`backup`)·조회 전용 전환 후(`switch`) 12조합을 한 실행에서 대조한다. 일부만 있으면 관측한 조합만 표시하고 보류한다. 영속 DB 결과와 서로 보충하지 않는다. 조합별 손실·중복과 복구 시작부터 서비스 준비까지의 시간, 쓰기 중지부터 준비까지의 시간을 표시한다. 두 시간은 나노초 단위 관측값이며 운영 복구 목표 충족을 보장하지 않는다. |
| 공개 권고 | [담당자 결정과 이력](../reviews/README.md)을 대조한다. 행이 없으면 `pending`이다. 핵심 권고의 `(CVE, 계열)`마다 `reviewed`와 같은 근거·PR의 독립 승인이 필요하다. 누락·변경·철회된 이력으로 완료를 계산하지 않는다. [Boot](../reviews/boot.md)는 별도다. |
| 실행환경 | [릴리스](../artifacts/releases.csv)의 태그·커밋·루트 POM과 [센터 원장](../artifacts/build-inputs.json)의 계열별 JAR 좌표·크기·해시를 확인한다. 모듈별 `target`과 센터 대조 결과에서 전체 파일 일치를 다시 집계한다. 누락 JAR은 비교 분모에서 빠져도 보류 사유다. 클래스 일치나 대체 빌드로 보충하지 않는다. |
| 관리 모듈 | [잠금 원장](../artifacts/evidence-lock.json)을 확인한 뒤 [권리 관문](../upstream/permissions.md)을 다시 실행한다. 태그별로 POM 전용 BOM을 제외하고 캐시 일치와 소스 대응·라이선스·재배포 세 항목 충족을 구분한다. 파일 일치만으로 권리를 인정하지 않는다. |

**2026-12-29 대조 예시.** 로컬 실행과 [Actions 실행](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509)을 따로 집계했을 때 각각 13/13조합과 두 기준 SBOM 대조가 통과했다. [교차 OS](../verification/platform.md)도 두 계열 모두 통과했다. 별도 권리 기록을 넣지 않은 결과는 다음과 같다. 이 수치는 다음 실행의 판정값이 아니다.

| 계열 | 핵심 권고 독립 승인 | 관리 모듈 캐시 일치 | 권리 관문 충족 | 원본 재빌드 JAR 대조 / 대상 | 전체 해시 일치 / 대조 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 0/31 | 84/84 | 0/84 | 27/28 | 0/27 |
| 5.1.0-Beta-2 | 0/38 | 99/99 | 0/99 | 31/31 | 0/31 |

## Phase 14 · 배포 차단과 보류 사유를 읽는 순서

- **원본 JAR은 좌표별로 판정한다.** `target`이 없으면 누락, 있어도 센터 원본을 대조할 수 없으면 미대조, 대조한 파일 해시가 다르면 불일치다. 한 좌표라도 해당하면 그 계열의 후보 진입을 막는다. 명령은 계열별 차단 수를, 검토서는 좌표와 사유를 표시한다. `--rebuild` 자체를 생략해도 차단한다.
- 위 원본 대조 JSON 기준 4.3.2는 MVC 누락 1개와 전체 해시 불일치 27개로 **28/28개 차단**, Beta-2는 불일치 **31/31개 차단**이다. 클래스나 정규화한 ZIP, 별도 환경에서 반복 빌드한 결과끼리 같아도 센터 게시 파일과의 일치를 대신하지 않는다. 차단 수가 0이어도 출처·권리·독립 검토 등은 별도 조건이다.

**2026-12-29 로컬 포털 대조.** [Phase 14 포털 실행](phase14.md)에서 Boot 3.5.16 기준과 4.1.4 이행 후 각각 업무 시험 54/54건을 통과했고, 같은 두 WAR로 영속 DB 세 종류의 전환·복원을 확인했다. 변경된 포털의 복귀 근거로 재사용하지 않는다. 이 결과는 기존 소비자나 스타터의 무수정 컴파일 실패, 권리·배포 근거 누락을 해소하지 않는다. 아래 스타터 시험 수와 합산하지 않는다.

**2026-12-29 로컬 스타터 대조.** Beta-2의 `access`·`security`·`logging`·`crypto`를 공개 Boot 3.5.16으로 패키징했을 때 네 모듈 모두 통과했다(행동 시험 26건). 4.1.4로 버전만 바꾸면 `logging`·`crypto`만 컴파일되고 `access`·`security`는 실패했다. 이 단계는 시험을 실행하지 않는다. 4.1.4 이행 사본은 네 모듈과 행동 시험 26건이 통과했지만 **무수정 컴파일 실패는 보류 사유로 남는다.** 4.3.2 판정이나 센터 원본 JAR 재현·배포 승인 근거로 쓰지 않는다.

- **근거 대조**는 지정 자료에서 다시 계산한다. 센터 계열 유지와 공개판 전환은 다른 경로다. 공개판의 원본 컴파일 실패는 버전만 바꾸는 안의 장애물이지 센터 유지안이 컴파일되지 않는다는 뜻이 아니다. 전환 대조는 두 계열에서 공통으로 쓰는 소비자 표본이며 개별 앱의 무수정 이전이나 전체 의존성 출처를 입증하지 않는다.
- **별도 확인**은 이 검토서의 입력으로 입증할 수 없어 후보 진입을 보류하는 항목이다. [공급자](supplier.md)의 수정 이력과 실제 명령을 게시 파일에 연결한다. 4.3.2는 validation 조립 입력과 MVC의 관계를, Beta-2는 동일 버전의 게시 시점별 커밋을 확인한다. 구독판은 적법한 접근·사용 권한을 확인하기 전에는 사용하지 않는다.
- 유지안 또는 전환안 한 조합에 대해 실제 의존성, 기동·JDBC·인증·메시지·롤백과 OS별 전체 회귀를 변경 전후로 확인한다. 새 소비자나 다른 OS의 통과 수로 원본의 실패·건너뜀·미실행을 채우지 않는다.

## 실제 후보와 최종 결정

1. [4.3.2 원본 A](../verification/runtime/line43.md)는 `FieldChecks` 누락으로 MVC JAR이 없다. 센터 validation 0.9를 쓴 대조군과 합산하지 않는다. [5.1.0-Beta-2](../verification/runtime/line51.md)도 Maven 버전만으로 출처를 단정하지 않는다. JSON은 작업 트리 전체·도구·실행 명령·시험 결과를 인증하지 않는다. 실제 후보 해시와 빌드 기록을 연결한다.
2. [기여 기준](../CONTRIBUTING.md#향후-패치와-배포-준비-조건)에 따라 수정 권한, 원본·수정 커밋과 이식 차이, 변경 전후 회귀 결과, 실제 후보의 SHA-256·배포 SBOM·[서명된 출처](../artifacts/attestation.md)를 독립 검토한다. 검증용 SBOM, 미서명 관측서나 README 패치로 대체하지 않는다.
3. 담당자 권한과 철회 여부를 확인하고, 대상·용도·해시별로 후보 채택·외부 전달·배포를 따로 결정한다. [문서 제출 동의](approval.md)나 도구 옵션으로 이 보류를 해제할 수 없다.

## 2026-12-30 미착수 그룹 재실행

새 실행 쌍으로 검토서를 다시 만들었다: 통합 시험까지 마친 `build/verification/run-sa2awa1o`, 스타터 `build/phase12/starters/run-f6s2z0ho`, 포털 `build/phase13/portal/run-k54h0p73`, 영속 DB `build/phase14/persistent/run-gx30pomd`. `--strict`는 기대대로 종료 1(HOLD)이며 4.3.2 차단 28/28(전체 해시 불일치 27)·Beta-2 차단 31/31(불일치 31)로 기존 결론과 같다. 검토서는 `build/phase16/`에 남겼다.
