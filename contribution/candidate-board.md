# 릴리스 후보 현황판

**두 계열 모두 보류다.** [내부 후보 검토서](candidate.md)와 같은 근거에서 먼저 할 일을 찾고, 원본·파생 시험과 사람의 결정을 구분한다. `egov.3`은 검토 차수다. 현황판은 배포판이나 승인서가 아니다.

## 오프라인 HTML 만들기

저장소 루트에서 Python 3.12로 실행한다. 아래는 [Actions 한 실행의 보관본](../verification/actions.md)에 [관리 모듈 캐시](../upstream/cache.md)와 [대체 없는 두 원본의 재빌드 대조표](../artifacts/rebuild-report.md)를 지정한 예다.

```sh
python3 -m tools.candidate_board \
  --input build/phase8/31/hosted-52443739509 \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --original build/phase9/05/original --derived build/phase9/05/derived \
  --output build/phase10/43/candidate.html --strict
```

- `--input`에는 [연동 시험까지 마친 실행](../verification/summary.md) 한 곳만 지정한다. 기존 요약문이 아니라 JUnit XML·검증 SBOM·빌드 영수증과 시험 JAR을 다시 대조한다. 다른 실행으로 누락을 채우지 않는다. 디렉터리 이름만으로 출처를 판정하지 않는다.
- `--repository`와 `--rebuild`는 각각 생략할 수 있다. 생략한 항목은 **미대조·보류**다. [권리 검토표와 근거 문서](../upstream/permissions.md)가 있을 때만 캐시와 함께 `--reviews "$REVIEWS"`를 추가한다. 권고·권리는 시험 당시가 아니라 현황판을 만들 때의 기록으로 본다.
- `--original`, `--derived`, `--services`는 아래의 **별도 시험**이다. 각각 생략하면 그 카드만 **미대조**다. [서비스 대조군](../verification/runtime/tests43.md)의 실험 폴더를 보존했다면 그 경로를 `SERVICE_RUN`으로 지정하고 위 명령에 `--services "$SERVICE_RUN"`을 추가한다. 현황판 생성은 Maven이나 서버를 실행하지 않는다.
- `--native-original`과 `--native-control`은 **함께** 지정한다. 둘 다 생략하면 OS별 시험은 **미대조**다. 하나만 지정하거나 대조할 수 없는 자료를 주면 생성 오류다.
- `--transition "$TRANSITION_RUN"`은 선택 사항이다. `verification.transition.recompile`의 실행 폴더 한 곳을 지정하면 [후보 검토서](candidate.md)와 같은 근거로 **먼저 할 일**에서 기존 시험의 변경 필요 여부와 승인 보류를 확인할 수 있다. 변경 후 시험을 변경 전의 통과로 보거나 지정 실행·OS별 대조군과 합산하지 않는다.
- `--starters`는 기존 소비자의 `--transition`과 별개다. 아래 [Beta-2 스타터 전환](#beta-2-스타터-전환)에 네 모듈의 세 단계를 나란히 표시한다. 생략하면 **미대조**다.
- `--portal`은 [업무 포털 비교](#업무-포털-비교)에 한 애플리케이션의 두 시험 결과를 표시한다. `--starters`만으로는 포털 결과를 추정하지 않는다. 생략하면 **미대조**다.
- `--persistence`는 [영속 DB 전환·복원](#영속-db-전환복원)에 같은 `--portal`의 두 WAR로 실행한 결과를 표시한다. 생략하면 DB 조건은 **미대조**다. `--portal` 없이 단독으로 지정할 수 없다.
- `--freeze-run`은 [쓰기 중지·복귀](#쓰기-중지복귀)에 같은 `--portal`의 장애 시점별 시험을 표시한다. 기존 `--persistence` 결과로 빈칸을 채우지 않는다.
- 입력과 분리한 저장소 `build/` 아래의 `.html`을 브라우저로 연다. 서버나 인터넷 연결 없이 파일 하나로 읽는다. 입력 절대 경로·로그·비공개 검토표 내용은 싣지 않는다. **HTML도 내부 전용이며 외부에 올리지 않는다.**
- 기본 종료 코드 `0`은 작성 성공이다. `--strict`에서는 한 계열이라도 보류면 현황판을 남기고 `1`로 끝난다. 인수·입출력·원장·검토 이력 오류 등으로 생성하지 못하면 `2`다. 기존 파일을 새 결과로 쓰지 않는다.

## 보류 사유 찾기

1. **먼저 할 일**은 한 계열에만 남은 근거, 공통 근거, 별도 결정 순이다. 상단 **근거 확인**과 **별도 결정**으로 목록을 좁힌다. 같은 사유는 두 계열에 걸쳐도 한 번만 센다.
2. 좁은 화면에서는 **필터**를 펼친다. **계열**과 **적용 범위 → 한 계열만**을 조합하면 공통 사유를 제외할 수 있다. `MVC` 같은 모듈명이나 `라이선스`도 검색할 수 있다. **초기화**하면 전체 목록으로 돌아간다. 필터는 시험·근거 집계에 영향을 주지 않는다. 자바스크립트를 꺼도 전체 내역과 펼침 항목을 읽을 수 있다.
3. **계열별 후보 근거**에서 **제품별 검토 상태와 기준 커밋**을 펼쳐 태그를 확인한다. 카드 아래의 **보류 내역**을 누르면 해당 계열의 공통·개별 사유로 돌아간다.
4. **원본 JAR 배포 차단**을 펼치면 모듈 좌표별로 target 누락, 센터 JAR 미대조, 전체 SHA-256 불일치를 구분할 수 있다. 클래스나 정규화한 ZIP의 일치로는 차단을 해제하지 않는다.

## Beta-2 스타터 전환

[실제 스타터 시험](../verification/transition/starters/README.md)의 네 모듈을 함께 실행한 폴더를 지정한다. `results.json`만 복사하거나 일부 모듈만 지정할 수 없다. 실행 당시의 소스·POM·로그·XML·시험 JAR과 전용 캐시를 유지한다. 다음은 2026-12-29의 로컬 입력 예시다. 다시 실행할 때는 새 경로를 사용한다.

```sh
python3 -m tools.candidate_board \
  --input build/verification/run-hp_h1jd7 \
  --starters build/phase12/starters/run-8f2mgjx7 \
  --output build/phase12/50/candidate.html --strict
```

상단 **Beta-2 스타터 전환**에서 기준 커밋과 단계를 확인한다. 배지는 **모듈 수**, 시험 행은 **통과 / XML 기록 수**다. 건너뜀도 기록에 포함한다. 좁은 화면에서는 위에서 아래로 읽는다.

- **기준 시험** · 공개 Boot 3.5.16에서 4/4 모듈, 26/26건이 통과했다.
- **무수정 컴파일** · BOM만 4.1.4로 바꿔 `test-compile`까지만 실행했다. Access·Security는 실패하고 Logging·Crypto는 성공했다. **2/4는 컴파일 성공 수이며 동작 시험은 실행하지 않았다.**
- **이행 후 시험** · 4.1.4에서 필요한 변경을 적용한 사본은 4/4 모듈, 26/26건이 통과했다. 기준 시험과 합산하지 않는다.

두 시험 카드의 **상세**를 펼치면 모듈별 Maven 종료 코드, 실패·오류·건너뜀과 시험 JAR SHA-256을 볼 수 있다. 센터 배포 파일의 해시가 아니다. 이행 후 성공으로 무수정 실패나 4.3.2의 누락을 상쇄하지 않으며 두 계열 모두 **보류**다.

## 업무 포털 비교

2026-12-29 로컬 실행 예시다. `--portal`에는 두 버전을 함께 시험한 실행 폴더를 지정한다. `results.json`만으로는 대조할 수 없다. 실행 당시의 소스·POM·로그·시험 XML·WAR, 영수증이 참조하는 스타터 실행과 전용 캐시를 보존한다. `--starters`도 지정할 때는 포털 빌드에 사용한 실행과 같아야 한다.

```sh
python3 -m tools.candidate_board \
  --input build/verification/run-jqi83ps3 \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --transition build/phase11/transition/recompile-jufx2mam \
  --starters build/phase12/starters/run-8f2mgjx7 \
  --portal build/phase13/portal/run-_u0j84ct \
  --services build/phase13/13/services-90v6_vsd \
  --output build/phase13/54/candidate.html --strict
```

상단 **업무 포털 비교**에서 기준(Boot 3.5.16)과 이행 후(Boot 4.1.4)를 비교한다. 좁은 화면에서는 기준부터 아래로 읽는다. 각 카드의 **포털 WAR SHA-256**을 펼치면 해당 시험 파일의 해시를 확인할 수 있다(`Tab`으로 이동, `Enter` 또는 `Space`로 펼치기).

같은 포털 소스에 각 버전용 스타터 네 개를 함께 적용한 결과는 **각각 22/22건 통과**다. 분모는 건너뜀을 포함한 XML 기록 수다. 위의 모듈별 26/26건과 합산하지 않는다. 이행 후 결과는 무수정 호환의 근거가 아니며, 로컬 WAR 시험은 배포 승인이 아니다. 두 계열과 `egov.3`은 **보류**다.

같이 지정한 4.3.2 서비스 대조군은 **1,953/1,957건 통과, 4건 건너뜀**으로 전체 미통과다. 포털과 별개로 **4.3.2 원본·파생 시험**에서 확인한다.

## 영속 DB 전환·복원

[업무 포털 실행 가이드](../verification/transition/portal/README.md)에 따라 두 WAR를 빌드한 폴더를 `--portal`에, 그 두 파일로 DB 시험을 수행한 폴더를 `--persistence`에 지정한다. 다음은 Phase 14 로컬 입력 예시다. 새로 실행했다면 두 경로를 함께 바꾸고, 현황판도 새 파일에 저장한다.

```sh
python3 -m tools.candidate_board \
  --input build/verification/run-xitezqam \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --transition build/phase11/transition/recompile-jufx2mam \
  --starters build/phase12/starters/run-8f2mgjx7 \
  --portal build/phase13/portal/run-8y3z6062 \
  --persistence build/phase14/persistent/run-i9r3ee_o \
  --services build/phase14/15/services-op13w64r \
  --output build/phase14/59/candidate.html --strict
```

**업무 포털 비교**의 기준·이행 후 시험은 각각 **54/54건**이다. **영속 DB 전환·복원**의 단위는 시험 사례가 아니라 **DB 종류**다. 이 실행에서는 PostgreSQL 17.6, MySQL 8.0.46, MariaDB 11.4.14 세 종류 모두 다음 순서를 통과했다.

1. **기준 WAR · Boot 3.5.16**에서 대기 신청과 첨부를 저장하고 백업한다.
2. 같은 DB에 **이행 후 WAR · Boot 4.1.4**로 접속해 신청·첨부와 감사 기록을 확인한 뒤 승인하고 집계한다.
3. 전환 전 백업을 **별도 DB**에 복원한다. **기준 WAR**로 승인 전 상태와 첨부·감사 기록을 확인하고 다시 승인한 뒤 새 신청도 저장한다.

화면이 좁으면 DB별 카드를 위에서 아래로 읽는다. **DB 시험에 사용한 두 WAR SHA-256**을 펼쳐 위의 **업무 포털 비교**와 파일별로 대조할 수 있다. `Tab`으로 이동하고 `Enter`나 `Space`로 펼친다. 결과를 읽는 데 서버나 자바스크립트가 필요하지 않다.

- **입력 없음**: 포털 시험이 통과해도 DB는 미대조다. **일부만 대조**: 한두 종류만 실행했다면 빠진 DB를 미대조로 표시한다. 두 경우 모두 Beta-2의 **먼저 할 일**에 남는다. 여러 실행을 합쳐 채우지 않는다.
- **DB 조건 충족**: 한 실행에서 세 종류를 모두 확인한 경우다. 이 조건만 충족하며 4.3.2에는 적용하지 않는다. 원본 JAR 재현·권리·독립 검토 등 다른 조건이 남아 두 계열과 `egov.3`은 **보류**다. 위 예시의 `--strict` 기대 종료 코드는 `1`이다.
- **생성 오류**: 실행 영수증(`receipt.json`)만 복사하지 않는다. DB별 관측 기록과 단계별 서버 로그를 원래 폴더에 보존한다. 필수 근거가 없거나 영수증·로그·포털 실행·WAR 해시가 서로 맞지 않으면 `2`로 종료하며 기존 현황판을 바꾸지 않는다.

## 쓰기 중지·복귀

[포털 실행 가이드](../verification/transition/portal/README.md)에 따라 `RUN`에는 두 WAR를 빌드한 포털 실행 폴더를, `FREEZE_RUN`에는 그 실행으로 쓰기 중지·복귀를 시험한 폴더 한 곳을 지정한다. `--input`은 위와 같은 공통 시험 보관본 예시다. 출력은 모든 입력 밖에 둔다.

```sh
mise exec python@3.12.16 -- python -B -m tools.candidate_board \
  --input build/verification/run-xitezqam \
  --portal "$RUN" --freeze-run "$FREEZE_RUN" --live-run "$LIVE" \
  --output build/phase16/candidate.html --strict
```

`LIVE`는 [공유 DB 전환 시험](../verification/transition/portal/README.md#공유-db에서-이행판만-멈춘-경우)으로 같은 두 WAR를 시험한 실행 폴더다. `--portal`과 같은 실행의 WAR 해시여야 하며 `--live-run`을 생략하면 공유 DB 전환·장애 복귀는 **미대조**다.

- **기존 영속 DB 전환·복원**은 전환한 DB에서 승인·집계 후 전환 전 상태로 되돌리는 시험이다. **쓰기 중지·복귀**는 백업 전부터 쓰기를 막고 별도 DB에 복원한 뒤 기준 WAR로 쓰기를 재개하는 시험이다. 중지 중 들어온 작업을 기록해 재적용한 결과가 아니다.
- JDK 21·25 카드에서 PostgreSQL·MySQL·MariaDB별로 **백업 직후**와 **조회 전용 전환 후**를 따로 읽는다. 전자는 이행 후 WAR를 기동하지 않는다. 좁은 화면에서는 JDK 21부터 아래로 읽는다. 한 실행의 12개 조합만 전체 대조로 표시한다. 미대조는 실패도 성공도 아니다.
- 각 행의 **복구 시간**은 복원 시작부터 기준 WAR 준비까지다. **쓰기 중지 시간**은 백업 전 중지부터 같은 준비 시점까지로, 복구 시간을 포함한다. 위쪽 범위는 대조한 조합의 최솟값과 최댓값이다. 손실·중복은 복원 직후의 신청·첨부·감사 기록을 중지 전과 대조한 합계다. 운영 환경의 복구 목표나 무손실 보장이 아니다.
- 입력을 생략하면 **미대조**다. `--portal` 누락, 다른 실행의 WAR, 영수증·관측 기록·로그 불일치는 생성 오류다. 전체 대조해도 OS별 실패나 4.3.2의 건너뜀, 독립 승인 등은 **먼저 할 일**과 각 시험에서 별도로 확인한다. 두 계열과 `egov.3`은 **보류**이며 `--strict` 기대 종료 코드는 `1`이다.

## OS별 원본·대조군 읽기

[호스팅 실행의 전후 대조](../verification/runtime/native/comparison.md)에 쓴 원본과 시험 전용 대조군의 실행 폴더를 각각 `NATIVE_ORIGINAL`, `NATIVE_CONTROL`로 지정한다. 개별 작업 폴더나 별도 진단 실행을 섞지 않는다.

```sh
python3 -m tools.candidate_board \
  --input build/phase8/31/hosted-52443739509 \
  --native-original "$NATIVE_ORIGINAL" --native-control "$NATIVE_CONTROL" \
  --output build/phase11/46/candidate.html --strict
```

상단 **OS별 원본·대조군**에서 실행 번호와 시도를 확인한다. 같은 OS·계열 안에서만 왼쪽 원본과 오른쪽 대조군을 비교한다. **프로젝트 상세**는 키보드로도 열 수 있다(`Tab`으로 이동, `Enter` 또는 `Space`로 펼치기·접기). Maven 상태가 바뀐 프로젝트를 먼저, 상태가 같아도 실패·생략이나 시험 건너뜀이 남은 프로젝트를 다음에 표시한다.

- **프로젝트** 분모에는 Maven이 생략한 프로젝트도 들어간다. **시험** 분모는 XML에 기록된 사례 수이며 건너뜀도 포함한다. 시험을 실행하지 못해 기록이 없는 프로젝트는 통과로 세지 않는다.
- **기록 증감**은 대조군의 기록 수에서 원본의 기록 수를 뺀 값이다. 늘어난 기록 수만큼 실패를 고쳤다는 뜻이 아니다. 예를 들어 원본에서 생략한 프로젝트가 대조군에서 실행되면 실패해도 기록은 늘 수 있다.
- 대조군은 [시험 입력만 바꾼 별도 실행](../verification/runtime/native/README.md)이다. Maven이 성공해도 건너뛴 시험이 있을 수 있다. 이 대조는 공통 시험이나 아래 4.3.2 파생 시험에 더하지 않으며 후보 근거·승인·`--strict` 판정을 바꾸지 않는다.

## 4.3.2 원본·파생 시험 읽기

[기본 시험 검사기](../verification/runtime/tests43.md)로 각 실행의 Maven 종료 코드·로그, 시험 입력과 Surefire XML을 원래 실행 위치에서 다시 대조한다. `results.json`이나 Excel 별도 요약만으로는 표시하지 않는다. 지정한 자료가 없거나 서로 맞지 않으면 생성 오류다.

| 입력 | 실험 폴더 안의 자료 | 구분 |
| --- | --- | --- |
| `--original` | `source43/`, `maven.log`, `maven.status` | 태그의 validation 그대로 |
| `--derived` | 원본과 같은 구조의 별도 폴더 | validation 클래스 보충. 클래스 출처는 [조립 기록](../verification/runtime/recovery/README.md)으로 별도 확인 |
| `--services` | `input/source43/`, `input/prepared.json`, `run/maven.log`, `run/maven.status` | 재컴파일한 validation과 시험 수정안을 적용한 서비스 대조군 |

**확인할 모듈**을 펼치면 Maven 상태와 실패·오류·건너뜀·미실행 메서드를 볼 수 있다. 미실행 메서드는 사례 수에 더하지 않는다. MVC·Excel은 같은 실행의 부분집합이다. **Maven 종료 코드가 0이어도 건너뜀이 있으면 전체 시험은 미통과다.** 서로 다른 실행의 성공을 합산하거나 파생본으로 원본의 누락을 채우지 않는다. 별도 시험은 지정 실행이나 후보 판정, `--strict`의 보류 기준을 바꾸지 않는다.

## Phase 11 · 전환과 원본·대조군을 함께 보는 경우

2026-12-29에 다음 입력으로 `--strict` 종료 1(보류)을 확인했다. `--transition`은 [원본 Java의 컴파일 결과와 API 변경 후 시험](../verification/transition/README.md)을 분리한다. 계열 공통 보류 8건과 한 계열에만 해당하는 3건이 있다. `ptl.mvc`를 검색하면 4.3.2의 미생성 JAR만 남는다. 모바일은 **필터**를 펼쳐야 검색할 수 있다.

```sh
python3 -m tools.candidate_board \
  --input build/phase8/31/hosted-52443739509 \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --transition build/phase11/transition/recompile-jufx2mam \
  --original build/phase9/05/original --derived build/phase9/05/derived \
  --services build/phase10/services-ZxZABzWI \
  --native-original build/phase10/hosted-M3p5dBem/52468091367 \
  --native-control build/phase11/hosted-NO5kPZz7/52474598740 \
  --output build/phase11/46/candidate.html --strict
```

경로는 보관한 실행의 예다. 재실행할 때는 각 도구가 출력한 새 경로를 사용한다. [전용 추가 진단 3개](../verification/actions.md)는 여섯 대조군을 대체하지 않는다.

## 후보 근거 대조 예시

**2026-12-29 Phase 10 대조 예시.** 공개판 전환 검토를 추가하기 전 첫 번째 명령으로 생성한 기록이다. 지정 실행과 두 계열의 [Linux·Windows·macOS 공통 시험](../verification/platform.md) 대조가 통과했다. 두 시험 범위는 별개다. Windows 전용 원본 시험과 서버 시험은 여기에 합산하지 않는다. 별도 권리 검토표 없이 생성한 현황판의 엄격 검사는 `1`이었다.

| 계열 | 센터 대조 / 대상 JAR | 전체 SHA-256 일치 / 대조 | 핵심 권고 독립 승인 | 권리 세 항목 충족 | 근거 확인 | 별도 결정 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 27/28 | 0/27 | 0/31 | 0/84 | 4건 | 3건 |
| 5.1.0-Beta-2 | 31/31 | 0/31 | 0/38 | 0/99 | 3건 | 3건 |

서로 다른 사유는 7건이다. 이 중 [MVC JAR 누락](../verification/runtime/line43.md)은 4.3.2만 해당한다. 누락 파일은 해시 대조 분모에 넣지 않지만 보류에서 제외하지 않는다. 관리 모듈 캐시가 일치해도 소스 대응·라이선스·재배포 권리가 확인된 것은 아니다. [핵심 권고 검토](../reviews/README.md)는 CVE와 계열별로 세며 Boot는 별도다. 시험 통과나 권고 독립 승인으로 빌드 출처 확인, 패치 검토, 후보 채택·외부 전달·배포 결정을 대신할 수 없다.

### 2026-12-30 미착수 그룹 재실행

새 실행 쌍으로 현황판을 다시 만들었다: 포털 `build/phase13/portal/run-k54h0p73`, 쓰기 중지 `build/phase15/freeze/run-67dtcb72`(복귀 12/12), 공유 DB `build/phase16/live/run-ux526v95`(복귀 6/6). 현황판 생성은 `--strict` 기대대로 종료 1(HOLD)이며 두 계열 보류는 그대로다. 현황판은 `build/phase16/candidate-board-recheck-1798625364.html`에 남겼다.
