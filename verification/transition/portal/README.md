# 모아 업무포털 · 두 공개 Boot 판의 통합 대조

같은 업무 신청을 두 합성 계정으로 작성하고 승인한다. [Beta-2 스타터](../starters/README.md)의 기준 JAR 네 개를 담은 Boot **3.5.16**과 이행 사본 네 개를 담은 **4.1.4**에서 같은 포털 소스와 시험을 사용한다. 센터 BOM·실행환경 전체나 운영 애플리케이션이 아니다. **두 계열 모두 HOLD**다.

[실제 데스크톱·모바일 화면](screens/README.md) · [WAR별 의존성](../../../sbom/portal-dependencies.md) · [포장 명세](../../../sbom/portal.md) · [출처 관측서](../../../artifacts/portal-observation.md)

## 영속 DB에서 업무 전환과 복귀

[Phase 14](../../../contribution/phase14.md)의 두 WAR는 같은 신청·첨부·감사 이력을 읽는다. 미리보기는 외부 DB 없이 H2를 사용한다. [외부 Tomcat과 세 DB에서 복귀 확인](persistent/war.md)은 준비한 두 WAR와 일회용 시험 DB로 따로 실행한다. 전환 전에 받은 백업을 다른 DB에 복원하므로, 이행판에서 승인한 내용은 복귀한 기준판에 나타나지 않아야 한다. 해당 시점 이후의 운영 데이터를 자동 병합하는 절차가 아니다.

- 최초 기동 시 신청 다섯 건과 합성 계정만 등록한다. [스키마 이행](src/main/java/org/egovframe/backport/portal/PortalSchema.java)은 버전이 기록된 1판을 2판으로 올린다. 이미 이행한 DB를 다시 초기화하거나, 버전이 없는 기존 DB를 임의로 갱신하지 않는다.
- 신청자가 `requestKey`를 보내면 같은 계정에서 같은 키로 두 번째 신청을 할 수 없다(HTTP 409). 제목은 중복 가능하다. 두 승인자가 한 건을 동시에 처리해도 먼저 승인한 한 건만 기록한다.
- 업무 신청함에서 신청 제목을 눌러 이력을 확인한다. 신청자는 대기 중인 본인 신청에만 파일 한 개를 올릴 수 있다. Excel 첫 열의 제목으로 일괄 신청하면 모든 행이 같은 트랜잭션에 들어간다. 신청·파일·승인 변경과 해당 감사 기록도 함께 확정하거나 취소한다.
- 승인자는 오늘 집계를 다시 실행할 수 있다. 같은 날에는 기존 집계가 갱신된다. 기본 예약 시각은 한국 시간 자정이며 `portal.summary.cron`으로 변경한다. [화면별 사용법](screens/README.md)에서 제한과 권한을 확인한다.

### 공유 DB에서 이행판만 멈춘 경우

**DB가 정상이고 두 WAR가 같은 스키마를 읽고 쓸 수 있을 때**의 복귀 시험이다. `RUN`은 [실행 순서](#실행-순서)에서 만든 두 WAR의 디렉터리다. JDK 21·25와 [로컬 Docker의 DB 이미지](persistent/war.md)가 필요하다. 외부 DB 주소나 운영 계정은 받지 않는다.

```sh
python3 -m verification.transition.portal.persistent.live --run "$RUN" --exercise
# 첫 줄의 새 실행 폴더를 LIVE로 지정한다.
python3 -m verification.transition.portal.persistent.live --run "$RUN" --verify "$LIVE"
```

1. 기준판에서 합성 신청과 첨부를 확정한다. 잘린 백업을 거부하고 온전한 백업만 별도 DB에 복원한다. **그 복원본은 아래의 장애 복귀에 쓰지 않는다.**
2. 일회용 DB가 새 연결을 거부하는 동안 조회 실패를 확인한다. 연결을 복구한 뒤 같은 기준판에서 다시 읽는다. 조회까지 불가능한 DB 중단과 쓰기만 거부하는 조회 전용 전환은 다르다.
3. 조회 전용 이행판을 미리 띄운 뒤 첫 인증 조회까지 잰다. 이어 쓰기가 가능한 두 WAR 사이에서 요청을 전환하고 진행 중이던 조회가 끝나는지 확인한다. 분배기는 시험 클라이언트 안에서만 동작한다. 기준판에 직접 접속한 모든 사용자의 쓰기를 차단하는 운영 게이트웨이가 아니다.
4. 두 판에서 같은 키로 신청과 승인을 경합시켜 한 건만 반영되는지 본다. 최초 신청은 이행판에서 승인한다. 응답을 받은 뒤 원장과 DB 지문을 남기고 **시험용 이행판 JVM만** 강제 종료한다.
5. 실패한 조회만 기준판으로 넘겨 새로 로그인한다. 두 승인, 감사 이력, 첨부, 발급 번호와 스키마를 대조한 다음 새 키로 신청한다. 응답을 받지 못한 변경 요청이나 Excel 파일은 자동 재전송하지 않는다. 먼저 처리 내역을 확인한다.

`--jdk 21 --engine postgres`로 한 조합만 실행할 수 있다. 여섯 조합을 모두 대조하면 종료 0, 일부만 확인하면 1, 잘못된 입력이나 관측 불일치는 2다. `--verify`는 실행 시 사용한 소스·WAR, DB별 관측과 기동 로그가 필요하다. [검토서](../../../contribution/candidate.md)와 [현황판](../../../contribution/candidate-board.md)에 `--portal "$RUN" --live-run "$LIVE"`를 함께 지정한다. `--freeze-run`·`--persistence`는 별도의 시험으로, 하나가 다른 하나의 누락을 채우지 않는다.

장애 복귀 시간은 JVM 중단 요청부터 기준판 인증 조회까지다. DB 장애 복구 시간이나 원격 사용자 체감 시간은 아니다. 이 시험은 DB가 함께 손실된 경우, 커밋 직후 응답이 유실된 경우, 서로 호환되지 않는 운영 스키마의 무손실 전환을 증명하지 않는다.

### 전환 중 쓰기를 중지하고 원본으로 복귀하기

승인까지 되돌리는 위 대조군과 달리, **기준판을 내린 뒤부터 복원한 기준판이 열릴 때까지 신규 쓰기를 받지 않는다.** 이미 수락한 업무를 복원한 뒤 다시 실행하지 않는다. 중간에 조회를 제공할 때는 이행판을 `portal.paused=true`와 동일한 쓰기 계정으로 기동한다. 기존 스키마가 완전하지 않으면 쓰기로 고치는 대신 기동을 거부한다. 신청·승인·첨부·Excel 가져오기·수동 집계는 503으로 거절하며 예약 집계도 중지한다. 로그인, 신청·이력 조회, 첨부와 Excel 내려받기는 계속 제공한다. 거절된 요청은 `pending_request`에 기록하고, 쓰기 재개 뒤 승인 담당자가 `/api/resume`으로 기록 순서대로 다시 적용한다. 기록은 독립 커밋으로 남아 쓰기 롤백의 영향을 받지 않는다.

### 2026-12-30 미착수 그룹 재실행

쓰기 중지 요청을 `pending_request`에 기록한 뒤 `IllegalStateException`으로 503을 내는 정책과, 재기동 뒤 `/api/resume`(APPROVER 전용)이 기록 순서대로 APPLY·APPROVE·ATTACH·SUMMARY를 재적용하는 경로를 구현했다. 전환 중 기동도 읽기 전용 계정이 아닌 동일한 쓰기 계정을 사용한다 — 대기 기록은 INSERT가 필요하므로 읽기 전용 계정은 기록을 막기 때문이다. 스키마 체인은 `portal-replay.sql`(버전 3)로 한 단계를 더 올렸고, 버전 행 전체 집합 검사로 잘못된 버전 기록을 거부한다. 시험은 전환 전 정상 기동 → 전환 중 기동 → 재기동 기동이 한 H2 메모리 DB를 공유하는 `PendingReplayTest`로 대기 기록과 재적용 순서를 확인하며, Boot 3.5.16·4.1.4 시험 71건이 모두 통과했다(`build/phase13/portal/run-d6ad1wlv`).

미리보기 명령에 `--paused`를 붙이면 새 H2에서 중지 화면을 볼 수 있다. 실제 복귀에는 로컬 Docker 이미지 세 개와 JDK 21·25가 필요하다. `RUN`은 아래 JDK 17로 새로 빌드한 포털 실행 폴더다.

```sh
python3 -B -m verification.transition.portal.persistent.freeze --run "$RUN" --exercise
# 첫 줄에 나온 새 폴더를 FREEZE로 지정한 뒤, 다시 기동하지 않고 같은 기록을 검증한다.
python3 -B -m verification.transition.portal.persistent.freeze --run "$RUN" --verify "$FREEZE"
```

`--exercise`는 각 DB와 JDK마다 **백업 직후**와 **조회 전용 이행판 종료 직후**를 별개 복귀 시점으로 가정한다. 매번 빈 컨테이너에서 시작해 기준판을 내린 뒤 백업하고, 다른 DB로 복원해 동일한 기준 WAR로 연다. 전환 전후 업무 지문과 발급 번호, 복귀 직후 신청·첨부·이력, 쓰기 재개 후 중복 방지를 확인한다. 운영 중인 서비스를 강제 종료하거나 다른 작성자가 존재하는 환경을 모사하지 않는다.

- `--jdk 21 --engine postgres --cut switch`처럼 범위를 줄일 수 있다. 일부 조합만 성공하면 종료 1, 입력이나 증거가 잘못되면 2다. 전체 12개가 일치해야 종료 0이며 배포는 여전히 보류다.
- 복구 시간은 복원 시작부터 기준 WAR 준비까지, 중지 구간은 최초 기준판 종료부터 복원한 WAR 준비까지다. 이후 업무 확인은 별도다. 같은 호스트에서 DB별 시험이 겹칠 수 있다. 이 수치나 합성 신청의 무손실 결과는 운영 SLA가 아니다.

## Phase 15 실측 · 쓰기 중지 방식

Boot 3.5.16과 4.1.4가 JDK 17·21·25에서 각각 같은 업무 시험 **68건씩**을 통과했다. 세 DB의 외부 Tomcat에는 JDK 17에서 만든 동일한 WAR 두 개를 JDK 21과 25로 기동했다. 조회 전용 전환에서는 신청·승인·첨부·Excel 올리기·집계 요청을 거부하면서 두 역할 모두 신청·감사 이력·첨부와 Excel을 읽었다. [조회 전용 화면](screens/README.md#전환-중-조회-전용-화면)은 별도 H2 미리보기다.

| 복귀를 시작한 시점 | 시험 조합 | 복원 시작 → 기준 WAR 준비 | 기준판 종료 → 기준 WAR 준비 |
| --- | ---: | ---: | ---: |
| 백업 직후 | 6/6 | 5.943~7.037초 | 6.047~7.138초 |
| 조회 전용 이행판을 내린 뒤 | 6/6 | 5.414~7.120초 | 14.421~15.244초 |

모든 조합에서 **백업 전에 확정된 합성 업무의 손실·중복은 0건**이었다. 복원한 DB에서 중복 키·첨부·승인을 거절하고 한 번의 승인과 새 신청·첨부를 확인했다. 중지 구간에는 새로 확정한 쓰기가 없으므로, 이미 처리한 작업을 복구 DB에 병합할 수 있다는 증거는 아니다.

동일한 로컬 실행을 다시 읽으려면 위 `--verify`에 `RUN=build/phase13/portal/run-ibqgiqz7`, `FREEZE=build/phase15/freeze/run-seqfze2f`를 쓴다. 포털·스타터 사본, DB별 기록과 기동 로그, 전용 캐시가 필요하다. [검토서](../../../contribution/candidate.md)와 [현황판](../../../contribution/candidate-board.md)은 같은 두 해시의 12개 조합을 확인했지만 모두 엄격 모드 종료 1이다. [관측서](../../../artifacts/portal-observation.md)는 두 판 모두 서명 번들이 없어 **UNSIGNED · HOLD**다.

## Phase 16 실측 · 공유 DB 전환과 장애 복귀

동일한 스키마를 공유하는 두 WAR 사이에서 기준판 → 이행판 → 기준판으로 전환할 때, **이행판 JVM을 강제 종료**한 뒤 기준판이 확정 업무를 대조하는 방식이다. 2026-12-30 실행(`build/phase16/live/run-fvoum8g3`)에서 여섯 조합 모두 **공유 DB 복귀 6/6**, 배포는 보류다. 모든 조합에서 손실·중복 0건, 변경 1건(이행판이 승인한 최초 신청)이다.

| JDK | DB | 예열 조회판 첫 읽기 | 이행판 중단 → 기준판 조회 |
| --- | --- | ---: | ---: |
| 21 | PostgreSQL 17.6 | 0.078초 | 162.486ms |
| 21 | MySQL 8.0.46 | 0.092초 | 114.189ms |
| 21 | MariaDB 11.4 | 0.081초 | 118.938ms |
| 25 | PostgreSQL 17.6 | 0.090초 | 179.129ms |
| 25 | MySQL 8.0.46 | 0.146초 | 164.880ms |
| 25 | MariaDB 11.4 | 0.090초 | 148.329ms |

복귀 시간은 JVM 중단 요청부터 기준판 인증 조회까지다. DB 장애 복구 시간이나 원격 사용자 체감 시간이 아니다. 이 시험도 판정 자체는 **HOLD**를 바꾸지 않는다. [검토서](../../../contribution/candidate.md)와 [현황판](../../../contribution/candidate-board.md)에 `--live-run`을 지정하면 이 관측이 반영된다.

## Phase 14 실측

| 공개 Boot | 외부 Tomcat | 공통 시험 | WAR 내장 JAR | 시험 경로에만 있는 JAR | 로그인한 JDK |
| --- | --- | ---: | ---: | ---: | --- |
| 3.5.16 | 10.1.55 | 54/54 | 63 | 33 | 17, 21, 25 |
| 4.1.4 | 11.0.30 | 54/54 | 74 | 36 | 17, 21, 25 |

두 판의 [JDK별 기동·로그인](jdks.md)은 6/6이다. 전체 시험은 JDK 17에서 실행했다. [Jakarta 대조](jakarta.md)에서는 각 판의 94개 클래스가 같은 Jakarta API 13종을 참조했다. [기동·메모리·응답 측정](measure.md)은 같은 장비에서 재는 방법이며 성능 보증이 아니다.

[전환 자동화](upgrade.md)로 **PostgreSQL 17.6, MySQL 8.0.46, MariaDB 11.4.14 모두 복귀**를 확인했다. Linux의 MySQL 계열에서 대소문자를 구분하므로 두 스타터 모두 스키마와 같은 소문자 테이블 이름을 사용한다. 각 DB에서 기준판 신청과 첨부가 이행판에 보였고 승인 후에는 별도로 복원한 DB를 최초 WAR로 열어 승인 전 상태·재승인·신규 신청을 확인했다. 아래 `rollback` 명령은 H2에서 버전만 되돌리는 시험이다. 세 DB 복구 판정에는 `persistent.run`의 결과가 필요하다.

## Phase 13 최초 실행 기록

| 공개 Boot | 외부 Tomcat | 같은 시험 메서드 | WAR 내장 JAR | 시험 경로에만 있는 JAR |
| --- | --- | ---: | ---: | ---: |
| 3.5.16 | 10.1.55 | 22/22 | 50 | 33 |
| 4.1.4 | 11.0.30 | 22/22 | 60 | 36 |

두 판에서 외부 컨테이너에 WAR를 배치하고 로그인한 뒤 배포를 해제하면 404가 나오고, 재배포 후에는 이전 세션을 거부했다. 별도 JVM에서 기준 → 이행 → 기준으로 돌아와 로그인과 기준 클래스·설정·의존성 해시 복귀를 확인했다. WAR에 포함된 라이브러리의 추가·제거·버전 변경은 합쳐서 57건이다. 두 WAR의 명세와 관측서를 각각 재계산해 대조했으나 별도 서명이 없어 서명 검증은 모두 거부됐다.

## 실행 순서

Python 3.12, [Maven 3.9.16](../../maven/README.md), JDK 17을 사용한다. 아래 명령은 저장소 루트 기준이다. `JAVA_HOME`·`MAVEN_HOME`은 설치 폴더, `STARTERS`는 [네 스타터를 모두 실행](../starters/README.md)한 `build/phase12/starters/run-…` 디렉터리다. 무수정 컴파일 미통과 기록은 그대로 두고, 기준·이행 패키징과 시험이 통과한 입력만 받는다.

```sh
python3 -m verification.transition.portal.run --maven "$MAVEN_HOME" --starters "$STARTERS" --online
```

- 최초 공개 Maven 의존성 준비에만 `--online`을 사용한다. 캐시가 있으면 이를 빼고 오프라인으로 실행한다. 초기화한 `build/phase13/portal/{baseline,migrated}/repository` 두 곳은 같은 시험용 좌표의 다른 바이트를 분리한다. 캐시를 동시에 갱신하거나 다른 실행의 스타터로 덮어쓰지 않는다.
- 첫 줄에 출력된 새 실행 폴더를 `RUN`으로 지정한다. 각 `portal/` 사본의 `maven.log`, `exit.txt`, `target/surefire-reports`, `target/portal-1.war`, `target/classpath.txt`는 내부용이다. 빌드·시험 미통과는 종료 1, 입력·근거 불일치는 2다. 미완성 실행은 기존 성공 기록으로 채우지 않는다.
- `--verify`는 원본 스타터 기록과 두 판의 소스·POM, Maven 및 JUnit 기록, WAR에 든 네 스타터의 바이트와 실제 앱 클래스·리소스를 다시 대조한다. 신뢰하는 로컬 실행만 사용한다. 출처 서명이나 임의 코드의 안전성 검사가 아니다.

```sh
python3 -m verification.transition.portal.run --verify "$RUN"
python3 -m verification.transition.portal.preview --run "$RUN" --phase migrated --port 8080
```

터미널에서 이번 실행에만 사용할 **시험용 비밀번호**를 입력한다. `http://127.0.0.1:8080/`에서 **신청 담당자**로 로그인해 업무 신청 → 제목 작성 → 신청하기를 선택한다. 로그아웃한 뒤 같은 비밀번호로 **승인 담당자**를 선택하고 신청함에서 해당 항목을 승인한다. 다시 신청자로 들어가 승인 완료 상태와 사용자 관리 메뉴가 없음을 확인한다. 공지 제목을 누르면 본문을 읽을 수 있다. `Ctrl+C`로 종료한다. 기준판은 `--phase baseline`으로 별도 기동한다.

미리보기는 검증한 실행의 컴파일 출력과 시험 클래스 경로로 시작한다. 두 판을 같이 열려면 서로 다른 포트를 지정한다. 브라우저 쿠키는 포트로 격리되지 않아 미리보기는 세션 쿠키 이름도 포트별로 나눈다. H2는 각 기동에만 존재한다. 두 판 사이에서 데이터를 이관하거나 실제 개인정보를 입력하지 않는다. 외부 WAR 시험은 이 미리보기와 달리 별도 서블릿 컨테이너에 최종 WAR를 배치한다. 시험 서버와 결과물을 외부에 공개하지 않는다.

다음 명령은 새 출력 파일을 지정해 실행한다. `parity`는 Maven·XML의 메서드와 의존성을, `rollback`은 실제 세 번의 JVM 기동과 계정 응답을 확인한다.

```sh
python3 -m verification.transition.portal.parity --run "$RUN" --output build/phase14/parity.json
python3 -m verification.transition.portal.rollback --run "$RUN" --output build/phase14/rollback.json
python3 -m verification.transition.portal.persistent.run --run "$RUN" --engine all
```

## 네 모듈을 함께 쓸 때

`Globals.Auth`에는 한 값만 넣는다. `session`은 Access 자동설정, `security`는 Security 자동설정을 선택한다. 이 예제에서는 Security가 로그인·세션·CSRF와 DB의 URL 정책을 맡는다. [애플리케이션 구성](src/main/java/org/egovframe/backport/portal/StarterBindings.java)이 실제 Access DAO와 조회 서비스를 같은 DB에 연결하고, 메뉴와 저장 요청은 로그인 때 받은 역할을 현재 DB 권한과 대조한다. 두 인증기를 동시에 켜거나 빈 덮어쓰기를 허용하지 않는다.

Logging은 요청별 추적 정보와 예외 처리 후 정리를, Crypto는 일회성 시험 설정과 기존 서비스의 한글 왕복을 확인한다. 신청 데이터의 암호화나 운영 키 관리 검증을 의미하지 않는다. [후보 판정](../../../contribution/candidate.md)은 무수정 컴파일 결과를 별도로 유지한다.
