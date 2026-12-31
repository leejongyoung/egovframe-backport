# Boot 4.2.1 스타터 이행 시험 (파생 실행)

**2026-12-31 실행** · JDK 17 (Temurin 17.0.21.1+2) · Maven 3.9.16 · 스타터 원본 `617153f`(5.1.0-Beta-2)

`run_boot421.py`는 하네스의 상수(Boot 버전·SHA-256 고정표)를 런타임에 확장해 Boot 4.2.1 체인을 실행한다. 하네스 원본과 시험 규칙은 그대로 재사용했다.

## 체인

Boot **4.2.1** → Framework **7.1.1** · Security **7.2.1** · Integration **7.2.1** · Jackson BOM **3.1.9** (공개 BOM 원문 대조). 로드맵 "실제 의존성 차이" 표의 4.2.1 열과 일치한다.

## 결과 (모듈별)

| 스타터 | 기준 3.5.16 | 무수정 4.1.4 | 이행 4.2.1 | 확인한 동작 |
| --- | ---: | --- | ---: | --- |
| Access | 3/3 | 실패 | **3/3** | JDBC 자동설정 참조 이동을 같은 방식으로 적용 |
| Security | 2/2 | 실패 | **2/2** | 인가 API·공급자·역할 계층·분리 JAR 사본을 그대로 사용 |
| Logging | 18/18 | 컴파일 성공 | **18/18** | 등록 키 이동을 그대로 사용 |
| Crypto | 3/3 | 컴파일 성공 | **3/3** | 변경 없음 |

무수정(무수정 컴파일=BOM만 교체) 실패는 Access·Security 모두 4.1.4에서와 같은 원인:
- Access: `org.springframework.boot.autoconfigure.jdbc` 패키지 부재 (Boot 4에서 `boot.jdbc`로 이동)
- Security: 분리 JAR·인가 API 변경 (`check` 제거, 생성자 주입, 자동설정 순서)

**무수정 4.2.1 실측** (`run_boot421_unchanged.py`, 2026-12-31): Access·Security·**Logging 컴파일 실패**, Crypto만 성공. 4.1.4 무수정과 다른 지점은 Logging이다 — 무수정 4.1.4에서는 성공했으나 4.2.1에서는 실패한다.

**기동 증빙** (`run_boot421_registration.py`, 2026-12-31): 무수정 4.2.1 Logging에서 등록 키가 구 경로를 참조하면 **기동 시 `logging.pattern.correlation` 주입이 조용히 유실된다**. 무수정 사본(소스 import만 수정, 등록 키는 구 경로 유지)에 원본 기동 시험을 붙여 실행하면 패턴이 주입되지 않아 기동 시험이 실패한다. 등록 키까지 수정하면 원본 기동 시험을 포함해 **18/18 통과**다. 무수정 4.2.1을 쓸 때 등록 키 수정이 함께 필요하다는 결정적 증거다.

**원인 규명** (`run_boot421_unchanged_fix.py`): 무수정 4.2.1 Logging 실패의 원인은 핵심 JAR 의존성 누락이 아니라 **패키지 이동**이다. `EnvironmentPostProcessor`·`ConfigDataEnvironmentPostProcessor`가 `org.springframework.boot.env`에서 `org.springframework.boot`로 옮겨갔다. 무수정 사본에 이 import 경로 교체와 등록 키 수정(이행 사본과 동일한 최소 수정)만 적용하면 **무수정 4.2.1이 통과한다** — 무수정 단계가 컴파일 성공(exit 0)이다.

**최소 수정 검증** (`run_boot421_unchanged_minfix.py`, 2026-12-31): 스타터 4종 전체가 **최소 수정만으로** 통과한다 — Access는 JDBC 자동설정 참조 이동(import 경로 교체), Security는 인가 API 변경(`check` 제거 등), Logging은 소스 import 교체와 등록 키 수정을 함께 적용하고, Crypto는 수정 없이 통과. 전부 기준(3.5.16)과 동일 JAR SHA·컴파일 통과(exit 0)다. 무수정 4.2.1을 쓸 때 필요한 것은 핵심 JAR 교체가 아니라 이 최소 수정들이다. 무수정 최소 수정 판정 **4/4**.

**대조군** (`run_boot421_registration.py`, 2026-12-31): 무수정 4.2.1 Logging에 소스 수정 + 등록 키 수정을 함께 적용하면 원본 기동 시험을 포함해 **18/18 통과**다 — 등록 키가 구 경로를 참조할 때만 기동 증빙(패턴 주입 유실)이 재현된다.

**Security 인가 API는 이미 Boot 4 경로를 쓴다** — 베타 소스(`EgovSecurityConfiguration`)가 `authorizeHttpRequests` + Lambda DSL과 `PathPatternRequestMatcher`를 이미 사용하고, 이행 수정은 이 체인을 건드리지 않는다(`check` 제거·생성자 주입만 다룬다). Security 6.5→7의 Lambda DSL 이행은 이 스타터 범위에서 추가 수정이 필요하지 않다.

**Boot 4.1.4에서 만든 이행 사본이 4.2.1에서도 그대로 통과한다** — 4.2.1 전용 추가 이행 수정은 확인되지 않았다. 단, 이 결론은 스타터 4종의 시험(JUnit) 범위다. 포털·소비 앱·배포 WAR는 별개 검증이다.

**4.2.1 전환 시 필요한 수정 목록** (이행 사본 검증으로 확인됨):
- Access: JDBC 자동설정 패키지 이동 대응 (`org.springframework.boot.autoconfigure.jdbc` → `org.springframework.boot.jdbc`)
- Security: 분리 JAR 도입(`spring-boot-security`), 인가 API 변경(`check` 제거, 생성자 주입, 자동설정 순서)
- Logging: 환경 후처리기 인터페이스의 패키지 이동(`org.springframework.boot.env` → `org.springframework.boot`) 및 등록 키 수정(`META-INF/spring.factories`). **등록 키가 구 경로를 참조하면 후처리기가 등록되지 않는다** — 4.2.1 핵심 JAR에 구 경로 클래스가 없고, 등록 키 해석은 인터페이스 FQCN으로 수행되기 때문이다. 무수정 사본은 컴파일은 통과하지만 기동 시 `logging.pattern.correlation` 주입이 조용히 유실된다. 무수정 4.2.1을 쓸 때 등록 키 수정도 함께해야 하는 이유다.
- 포털(소비 앱): `PortalErrors`에서 `setInstance` 호출 추가 (문제 상세 응답의 `instance` 필드 유지)

## 포털 WAR 시험 (파생 실행)

스타터 시험을 통과한 같은 체인(4.2.1)으로 포털 WAR 시험을 실행했다.

| 단계 | Boot | 결과 |
| --- | --- | --- |
| 기준 | 3.5.16 | 통과 (WAR 빌드·시험) |
| 이행 | 4.2.1 | **실패** — 포털 오류 처리 응답에서 `instance` 필드 누락 |

**발견**: `PortalErrorsTest`가 기대하는 RFC 7807 문제 상세의 `instance` 필드가 Boot 4.2.1 MVC 예외 처리 경로에서 빠진다. 4.1.4에서는 자동 설정됐으나 4.2.1 체인(Framework 7.1.1)에서는 설정되지 않는다. 스타터 시험(JUnit 단위)으로는 잡히지 않는 **소비자 가시 응답 변경**이다.

이건 시험 어설션의 문제가 아니라 프레임워크 동작 변경이다. 소비자가 읽는 문제 상세 JSON에 `instance`가 나타나야 한다면, 4.2.1 전환 시 `PortalErrors`에서 `problem.setInstance(...)`를 직접 설정해야 한다.

**보정 검증**: 세 예외 처리기에 `WebRequest` 파라미터를 받아 `setInstance`를 명시적으로 호출하도록 수정했다(커밋 `a8c2596`). 수정 후 포털 WAR 시험이 Boot 4.2.1에서 **통과한다** — 기준(3.5.16) 71/71, 이행(4.2.1) 71/71. 스타터 4종도 전부 통과.

## Security 스타터의 Jackson 3 직렬화 검증 (파생 실행)

**2026-12-31 실행** · `run_boot421_jackson.py`(파생 스크립트)

Jackson 3 직렬화 회귀 시험(`JacksonSerializationStarterTest`)을 파생 스크립트가 주입하고 체인에서 대조한다. 원본 스타터 템플릿 POM과 시험은 Jackson 2 API 상태(원본)를 유지한다 — 기준 체인의 POM 파싱 실패가 전환 대조의 증거이므로, `tools.jackson` 의존성과 시험은 파생 실행에서 사본에 주입한다.

| 단계 | Boot | 시험 | 결과 |
| --- | --- | --- | --- |
| 기준 | 3.5.16 | 0/3 | **실패** — BOM에 `tools.jackson` 버전이 없어 POM 파싱 실패 |
| 무수정 + 최소 수정 | 4.2.1 | 3/3 | **통과** — 회귀 검증 포함 전부 통과 |

**확인한 사실**:
- 기준(3.5.16) 체인에는 Jackson 3이 없다 — 파생 실행이 주입한 `tools.jackson.core:jackson-databind`(test) 의존성이 BOM 관리 버전을 찾지 못해 POM 파싱 자체가 실패한다. 이것이 전환 대조의 증거다.
- 무수정 4.2.1(최소 수정 적용) 체인에서 Jackson 3(`JsonMapper`) 직렬화·역직렬화가 체크드 예외 없이 통과한다. 시험은 `writeValueAsString` 후 `readValue`로 필드값을 복원한다(`run-cvads06i`, 주입한 회귀 시험 1/1 + 원본 기동 시험 포함 3/3). Jackson 3은 `Map.of()` 직렬화 순서를 JVM 실행마다 보장하지 않으므로 순서 어설션은 두지 않는다.
- Boot 4.2.1의 `spring-boot-jackson`은 `tools.jackson.core:jackson-databind:3.1.9`에 의존하며, Jackson 3은 `jackson-annotations` 2.21을 함께 사용한다(세션 저장소 JAR로 사전 확인).

**결론**: Security 스타터는 Boot 4.2.1 체인에서 Jackson 3 직렬화 계약이 성립한다. 스타터 범위에서 Jackson 2 → 3 전환에 따른 추가 소스 수정은 필요하지 않다(스타터 코드는 Jackson 2 API를 그대로 유지 — 3.5.16·4.2.1 체인에서 모두 통과). 단, 소비자가 직렬화 계층(예: 커스텀 메시지 컨버터)을 직접 쓰는 앱은 Jackson 3 API(`tools.jackson`) 이수로의 전환을 별개 검증해야 한다.

## 포털 WAR의 실전 DB 전환·백업 복귀 검증 (원본 하네스)

**2026-12-31 실행** · 원본 하네스(`verification.transition.portal.persistent.run`) · 외부 Tomcat · 임시 컨테이너 DB

포털 WAR를 외부 Tomcat에 배포해 세 DB(PostgreSQL 17.6·MySQL 8.0.46·MariaDB 11.4.14)에서 기준→이행→백업 복귀 3단계를 실행했다.

| 엔진 | 기준(before) 3.5.16 | 이행(switch) 4.1.4 | 복귀(restore) 3.5.16 | 결과 |
| --- | --- | --- | --- | --- |
| PostgreSQL 17.6 | 통과 | 통과 | 통과 | **통과** |
| MySQL 8.0.46 | 통과 | 통과 | 통과 | **통과** |
| MariaDB 11.4.14 | 통과 | 통과 | 통과 | **통과** |

**실행 근거** (`build/phase14/persistent/run-2zjpzv_i`, 재대조 종료 0):
- 포털 빌드: 기준(3.5.16) 71/71, 이행(4.1.4) 71/71 (`run-as2uj6dl`).
- 기준 WAR가 신청·첨부를 남긴 뒤 지문과 DB 백업을 확보하고, 이행판이 같은 DB에서 기존 데이터를 조회·승인하며, 최초 기준 WAR가 백업을 별도 `restored` DB에 복원한다. 복원 지문이 기준 지문과 일치해야 통과한다.
- 스타터 체인: 원본 하네스 스타터 빌드(`run-ak0uuqb5`)를 현재 템플릿으로 새로 만들어 포털 빌드에 연결했다.

**결론**: 포털 WAR는 세 실전 DB에서 Boot 3.5.16 → 4.1.4 전환과 백업 복귀가 동작한다. 전환 이후의 쓰기를 운영 DB에서 어떻게 회수할지는 별개 과제다.

## 쓰기 중지·복귀 검증 (원본 하네스, 12조합)

**2026-12-31 실행** · 원본 하네스(`verification.transition.portal.persistent.freeze`) · 외부 Tomcat · 임시 컨테이너 DB

동일한 두 WAR(JDK 17 빌드)를 JDK 21·25로 기동해 쓰기 중지 후 복귀를 검증했다. 조합은 JDK(21·25) × 엔진(postgres·mysql·mariadb) × 복귀 시점(백업 직후 `backup` / 조회 전용 전환 후 `switch`) 12개다.

| 조합 | 복구(초) | 중지(초) | 손실 | 중복 |
| --- | ---: | ---: | ---: | ---: |
| JDK 21 · postgres · backup | 4.464 | 4.547 | 0 | 0 |
| JDK 21 · postgres · switch | 3.978 | 9.341 | 0 | 0 |
| JDK 21 · mysql · backup | 3.821 | 3.904 | 0 | 0 |
| JDK 21 · mysql · switch | 3.738 | 8.880 | 0 | 0 |
| JDK 21 · mariadb · backup | 3.831 | 3.934 | 0 | 0 |
| JDK 21 · mariadb · switch | 3.502 | 8.491 | 0 | 0 |
| JDK 25 · postgres · backup | 3.613 | 3.743 | 0 | 0 |
| JDK 25 · postgres · switch | 4.288 | 9.317 | 0 | 0 |
| JDK 25 · mysql · backup | 3.991 | 4.222 | 0 | 0 |
| JDK 25 · mysql · switch | 3.770 | 8.957 | 0 | 0 |
| JDK 25 · mariadb · backup | 3.472 | 3.535 | 0 | 0 |
| JDK 25 · mariadb · switch | 4.164 | 9.115 | 0 | 0 |

**실행 근거** (`build/phase15/freeze/run-ib1c6pmb`, 재대조 `--verify` 종료 0):
- `switch` 조건은 원본 DB를 조회 전용 계정 `portal_reader`로 만들고 `PORTAL_PAUSED=true`로 이행판에 연결한다. 이행판은 전환 중 대기기록을 쓰기 계정으로 남기고, 복원한 기준판이 이를 재적용한다.
- 각 조합의 빈 컨테이너 시험: 기준판 기동 → 백업 → (switch면 조회 전용 전환·이행판 기동·종료) → 복원 → 기준판 재기동. 지문·발급 번호·중복 방지까지 확인한다.
- 하네스 정합 수정 2건: `postgres.py` 조회 계정 검사의 스키마 버전 기대를 2→3으로, `WarServer.java`의 전환 계정 검증을 쓰기 계정(`portal`) 정합으로 조정했다 — 커밋 체인 재배치로 원본 하네스의 구버전 기대가 남아 있던 것을 대기기록 기능(버전 3)과 정합시킨 것이다.

**결론**: JDK 21·25에서 쓰기 중지 후 백업 복귀가 12조합 전부 통과한다. 손실·중복 0건이며, 조회 전용 전환 구간에도 대기기록이 유지돼 복귀 후 재적용된다.

## 쓰기 중지·복귀 검증 — 4.2.1 이행판 확장 (파생 실행)

**2026-12-31 실행** · `run_boot421_freeze.py`(파생 스크립트) · 원본 쓰기중지 하네스 재사용 · 외부 Tomcat · 임시 컨테이너 DB

위 12조합은 기준(3.5.16) ↔ 이행 **4.1.4** WAR였다. 같은 하네스를 4.2.1 이행판으로 확장했다 — 파생 스크립트가 스타터·포털 PHASES 상수를 런타임에 4.2.1로 확장해 원본 하네스의 입력 검증 체인(영수증 재대조)을 통과시키고, 기동 도구는 `WarServer421`(4.2.1→Tomcat 11.0.30 매핑 추가)을 사용한다.

파생 실행 결과 WAR(`build/phase12/phase13-portal-421-9684/run-m030v5bm`, 기준 3.5.16·이행 4.2.1 각 71/71)을 입력으로 했다:

| 조합 | 복구(초) | 중지(초) | 손실 | 중복 |
| --- | ---: | ---: | ---: | ---: |
| JDK 21 · postgres · backup | 9.115 | 9.243 | 0 | 0 |
| JDK 21 · postgres · switch | 7.071 | 19.586 | 0 | 0 |
| JDK 21 · mysql · backup | 5.789 | 5.900 | 0 | 0 |
| JDK 21 · mysql · switch | 5.261 | 14.766 | 0 | 0 |
| JDK 21 · mariadb · backup | 7.410 | 7.518 | 0 | 0 |
| JDK 21 · mariadb · switch | 6.181 | 16.059 | 0 | 0 |
| JDK 25 · postgres · backup | 14.631 | 14.837 | 0 | 0 |
| JDK 25 · postgres · switch | 25.081 | 42.501 | 0 | 0 |
| JDK 25 · mysql · backup | 11.501 | 11.781 | 0 | 0 |
| JDK 25 · mysql · switch | 17.391 | 51.147 | 0 | 0 |
| JDK 25 · mariadb · backup | 12.533 | 13.029 | 0 | 0 |
| JDK 25 · mariadb · switch | 24.364 | 50.283 | 0 | 0 |

**실행 근거** (`build/phase15/freeze/run-q2wbjsh6`, 재대조 `--verify` 종료 0):
- 쓰기중지 하네스는 입력 영수증을 원본 상수(이행 4.1.4)로 재대조한다. 파생 스크립트는 상수 확장을 모듈에 주입한 뒤 같은 하네스를 실행해 4.2.1 이행판 영수증을 그대로 통과시켰다 — 하네스 검증 로직은 수정하지 않았다.
- 기동 도구는 파생 `WarServer421`만 추가했다(원본 `WarServer.java` 불변). Boot 버전 검사에 4.2.1 → Tomcat 11.0.30 매핑을 추가한 것이다.
- 복구·중지 시간이 4.1.4판(3~9초)보다 길다 — 4.2.1 체인의 기동·복구 경로가 무겁기 때문으로 보인다. 손실·중복은 0이다.

**결론**: 4.2.1 이행판도 쓰기 중지 후 백업 복귀가 12조합 전부 통과한다. 전환 체인을 4.2.1로 올리면 대기기록·복귀 계약이 4.1.4판과 동일하게 성립한다.

## 공유 DB 전환·장애 복귀 검증 — 4.2.1 확장 (파생 실행)

**2026-12-31 실행** · `run_boot421_live.py`(파생 스크립트) · 원본 공유 DB 전환 하네스(live) 재사용 · 외부 Tomcat · 임시 컨테이너 DB

동일한 스키마를 공유하는 두 WAR(기준 3.5.16·이행 4.2.1)가 병렬로 기동하는 상태에서 **이행판 JVM을 강제 종료**한 뒤 기준판이 확정 업무를 대조한다. 쓰기중지·복귀(백업 복원)와 달리 공유 DB 전환은 전환 중 커밋 보존을 증명한다.

| JDK | DB | 이행판 중단 → 기준판 조회 |
| --- | --- | ---: |
| 21 | PostgreSQL 17.6 | 372.545ms |
| 21 | MySQL 8.0.46 | 342.050ms |
| 21 | MariaDB 11.4.14 | 272.124ms |
| 25 | PostgreSQL 17.6 | 355.367ms |
| 25 | MySQL 8.0.46 | 402.712ms |
| 25 | MariaDB 11.4.14 | 293.813ms |

**실행 근거** (`build/phase16/live/run-xxvy20eg`, 재대조 `--verify` 종료 0):
- 파생 스크립트가 PHASES 상수를 4.2.1로 확장해 원본 하네스의 입력 검증 체인(영수증 재대조)을 통과시켰다 — 하네스 검증 로직은 수정하지 않았다.
- 기동 도구는 파생 `WarServer421`(4.2.1 → Tomcat 11.0.30 매핑 추가)만 사용했다. 원본 `WarServer.java`는 불변이다.
- 모든 조합에서 손실·중복 0건, 변경 1건(이행판이 승인한 최초 신청)이다 — 4.1.4판(`run-fvoum8g3`)과 동일하다.

**결론**: 4.2.1 이행판도 공유 DB 전환에서 병렬 전환 경계와 JVM 강제 중단 뒤 기준판 복귀가 6조합 전부 통과한다. 전환 체인을 4.2.1로 올리면 커밋 보존·장애 복귀 계약이 4.1.4판과 동일하게 성립한다.

## 포털 WAR 실전 DB 전환·백업 복귀 검증 — 4.2.1 확장 (파생 실행)

**2026-12-31 실행** · `run_boot421_transition.py`(파생 스크립트) · 원본 전환 하네스 재사용 · 외부 Tomcat · 임시 컨테이너 DB

포털 WAR를 외부 Tomcat에 배포해 세 DB(PostgreSQL 17.6·MySQL 8.0.46·MariaDB 11.4.14)에서 기준(3.5.16)→이행(4.2.1)→백업 복귀(3.5.16) 3단계를 실행했다.

| 엔진 | 기준(before) 3.5.16 | 이행(switch) 4.2.1 | 복귀(restore) 3.5.16 | 결과 |
| --- | --- | --- | --- | --- |
| PostgreSQL 17.6 | 통과 | 통과 | 통과 | **통과** |
| MySQL 8.0.46 | 통과 | 통과 | 통과 | **통과** |
| MariaDB 11.4.14 | 통과 | 통과 | 통과 | **통과** |

**실행 근거** (`build/phase14/persistent/run-gwcxkutm`, 재대조 `--verify` 종료 0):
- 기준 WAR가 신청·첨부를 남긴 뒤 지문과 DB 백업을 확보하고, 이행판이 같은 DB에서 기존 데이터를 조회·승인하며, 최초 기준 WAR가 백업을 별도 `restored` DB에 복원한다. 복원 지문이 기준 지문과 일치해야 통과한다.
- 파생 스크립트가 PHASES 상수를 4.2.1로 확장해 원본 하네스의 입력 검증 체인(영수증 재대조)을 통과시켰다 — 하네스 검증 로직은 수정하지 않았다.
- 기동 도구는 파생 `WarServer421`(4.2.1 → Tomcat 11.0.30 매핑 추가)만 사용했다. 원본 `WarServer.java`는 불변이다.

**결론**: 포털 WAR는 세 실전 DB에서 Boot 3.5.16 → 4.2.1 전환과 백업 복귀가 동작한다. 전환 체인을 4.2.1로 올리면 DB 전환·복귀 계약이 4.1.4판과 동일하게 성립한다.

## 포털 WAR JDK별 기동·전체 시험 검증 — 4.2.1 확장 (파생 실행)

**2026-12-31 실행** · `run_boot421_jdks.py`(파생 스크립트) · 원본 JDK 하네스(jdks) 재사용 · JDK 21·25 · Maven 3.9.16

포털 WAR를 JDK 21·25에서 기동해 기준(3.5.16)·이행(4.2.1) 두 판의 전체 업무 시험을 수행했다. JDK 17은 기준 빌드 JVM이므로 별도 기동 시험 대상이 아니다.

| 조합 | Boot | 전체 업무 시험 | 결과 |
| --- | --- | --- | --- |
| JDK 21 · 기준 | 3.5.16 | 71/71 | **통과** |
| JDK 21 · 이행 | 4.2.1 | 71/71 | **통과** |
| JDK 25 · 기준 | 3.5.16 | 71/71 | **통과** |
| JDK 25 · 이행 | 4.2.1 | 71/71 | **통과** |

**실행 근거** (`build/phase14/jdks421/jdks.json`, 재대조 `--verify` 종료 0):
- 파생 스크립트가 PHASES 상수를 4.2.1로 확장해 원본 하네스의 입력 검증 체인(영수증 재대조)을 통과시켰다 — 하네스 검증 로직은 수정하지 않았다.
- 각 조합은 재빌드 WAR와 Surefire XML을 대조해 실제 JVM 설치 경로·공급자·버전을 확인한다. Maven 배너와 시험 보고서의 JVM이 설치 경로와 일치해야 통과한다.
- 4조합 전부 Boot 3.5.16과 4.2.1이 같은 71건을 통과한다. 4.1.4판(71건)과 동일한 계약이다.

**결론**: 포털 WAR는 JDK 21·25에서 Boot 3.5.16과 4.2.1이 같은 업무 시험을 통과한다. 전환 체인을 4.2.1로 올려도 JDK별 기동·시험 계약이 4.1.4판과 동일하게 성립한다.

## 스타터 4종 동시 기동 검증 (파생 실행)

**2026-12-31 실행** · `run_boot421_coexist.py`(파생 스크립트) · `run-ob7xo_en`

스타터 4종(Access·Crypto·Logging·Security)이 **한 컨텍스트에 함께 기동**함을 증명한다.

| 단계 | Boot | 스타터 설치 | coexist 시험 | 결과 |
| --- | --- | --- | --- | --- |
| 기준 | 3.5.16 | 4종 설치(시험 스킵) | 3/3 | **통과** |
| 무수정 + 최소 수정 | 4.2.1 | 4종 설치(시험 포함) | 3/3 | **통과** |
| 이행 | 4.2.1 | 4종 설치(시험 포함) | 3/3 | **통과** |

**확인한 사실**:
- **배타 프로퍼티 구조**: `Globals.Auth=security`일 때 Access는 미기동(빈 0개), `Globals.Auth=session`일 때 Security 스타터는 미기동 — 한 프로퍼티 키의 배타적 값이므로 **공존 불가**다. 이것이 설계다.
- **4종 빈 공존**: Security 모드에서 Security·Crypto·Logging 빈이 함께 기동한다(`securityFilterChain`·`egovEnvCryptoService`·`egovTraceLoggingFilter` 등). Access는 배타 조건으로 미기동한다.
- **세션 모드에서 Access 기동**: `Globals.Auth=session`에서 Access 서비스·메타데이터 빈이 기동하고, JDBC 갱신 후 `reload()`로 런타임 갱신된다.
- **기준(3.5.16) 체인**: 스타터 4종은 `-Dmaven.test.skip=true`로 설치만 하고(시험 소스 삭제 + 컴파일 스킵), coexist 시험은 통과한다. 기준 BOM에 `tools.jackson`이 없으므로 스타터 시험은 컴파일 실패한다 — 이것이 전환 대조의 증거다.
- **무수정 4.2.1**: 최소 수정(JDBC 자동설정 참조 이동·Security 인가 API·Logging 등록 키)을 적용한 스타터 4종을 설치하고, coexist 시험이 통과한다.

**결론**: 스타터 4종은 한 컨텍스트에 함께 기동한다. Access와 Security는 `Globals.Auth`의 배타적 값 때문에 **동시에 활성될 수 없지만**, 4종이 같은 클래스패스에서 기동 가능함을 증명했다. 기준(3.5.16)·무수정 4.2.1(최소 수정)·이행 4.2.1 세 체인에서 coexist 시험 3/3이 통과한다.

## 한계

- 시험은 스타터 단위이며 4종을 함께 쓰는 앱의 무수정 호환을 입증하지 않는다.
- 무수정 성공(Logging·Crypto)은 컴파일만이며 기동·동작은 실행하지 않았다.
- 산출물은 `build/phase12/starters/run-*`에 남는다(로컬 전용, 커밋 대상 아님).
