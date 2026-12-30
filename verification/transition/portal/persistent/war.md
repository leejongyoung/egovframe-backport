# 실제 WAR 전환과 시험 DB 복귀

[포털 빌드](../README.md)의 **같은 실행**에서 나온 두 `portal/target/portal-1.war`를 쓴다. 복귀할 때는 다시 빌드하지 않고 처음 사용한 기준 WAR를 꺼낸다. [H2 기동 대조](../rollback.py)와 달리 외부 Tomcat과 시험 DB를 사용하며, 이행판이 쓴 DB를 기준판이 그대로 열어도 된다는 시험은 아니다.

## 준비와 실행

저장소 루트에서 Python 3.12, `JAVA_HOME`이 가리키는 JDK 17(`javac` 포함), 로컬 Unix 소켓의 Docker를 사용한다. `postgres:17.6-alpine`, `mysql:8.0.46`, `mariadb:11.4` 이미지를 미리 준비한다. 실행기는 이미지를 내려받지 않는다. `RUN`은 **현재 소스**로 두 판의 빌드와 시험을 통과한 새 포털 실행 폴더다. 원본 스타터 실행, 판별 Maven 저장소, 시험 보고서와 `target/classpath.txt`를 보존해야 한다. 예전 결과나 따로 복사한 WAR로 대체하지 않는다.

```sh
python3 -B -m verification.transition.portal.persistent.run --run "$RUN" --engine all
```

[실행기](run.py)는 WAR·시험·의존성 대조 후 각 배포 직전에 WAR의 SHA-256을 다시 확인한다. [기동 도구](WarServer.java)는 매번 새 JVM과 빈 배포 경로를 사용한다. 앱의 컴파일 출력이나 시험 클래스 경로를 붙이지 않는다. 컨테이너에는 Tomcat core·EL·WebSocket과 Jakarta Annotation만 제공한다. 포털과 Boot의 로딩 위치, Servlet API 공유, 컨테이너 버전, 루트 서블릿 등록을 확인한 다음 `127.0.0.1`의 임시 포트를 `PORTAL_READY`로 알린다. 포트가 열렸다는 사실만으로 업무 통과를 판정하지 않는다. 단계별 HTTP 대조가 끝나면 입력 파이프를 닫아 서버를 종료한다.

| 단계 | 실제 WAR / 외부 Tomcat | DB와 확인할 상태 |
| --- | --- | --- |
| `before` | 기준 Boot 3.5.16 / 10.1.55 | `portal`에 신청과 첨부를 남긴다. 서버 종료 후 승인 전 상태의 지문과 DB 백업을 확보한다. |
| `switch` | 이행 Boot 4.1.4 / 11.0.30 | 같은 `portal`에서 기존 신청과 첨부를 조회하고 승인한다. |
| `restore` | 최초 기준 WAR / 10.1.55 | 백업을 별도 `restored` DB에 복원한다. 기동 전 기준 지문과 일치해야 한다. 승인 전 신청·첨부·이력을 확인하고 재승인과 신규 신청까지 수행한다. |

## JDK 21·25의 쓰기 중지와 복귀

[쓰기 중지 실행기](freeze.py)는 위의 JDK 17 전환과 **별도**다. JDK 21·25와 현재 소스로 만든 두 WAR가 필요하다. `before`를 종료한 뒤 백업하고, `backup` 조건에서는 바로 별도 DB로 복원한다. `switch` 조건에서는 먼저 원본 DB를 조회 전용 계정 `portal_reader`와 `PORTAL_PAUSED=true`로 이행판에 연결한다. 이행판을 종료한 뒤 복원한다. 두 조건 모두 `resume`은 복원 DB에서 기준판을 일반 계정 `portal`과 `PORTAL_PAUSED=false`로 다시 기동한다. 비밀번호는 프로세스 환경으로만 전달한다.

```sh
mise exec python@3.12.16 -- python -B -m verification.transition.portal.persistent.freeze --run "$RUN" --exercise
# 위 실행이 출력한 새 폴더를 FREEZE로 지정한다.
mise exec python@3.12.16 -- python -B -m verification.transition.portal.persistent.freeze --run "$RUN" --verify "$FREEZE"
```

각 기동에서 선택한 JDK의 `release`와 실행 JVM의 주 버전·홈을 대조한다. 외부 Tomcat과 Servlet의 출처, WAR 안의 Boot 버전, 실제 쓰기 중지 설정과 데이터 소스의 계정·주소가 맞아야 `PORTAL_RUNTIME` 뒤에 `PORTAL_READY`를 기록한다. 기동 제한은 75초, 종료 제한은 15초다. 재대조에서는 단계별 로그의 해시와 두 기록의 순서·유일성·값을 확인한다. 준비 포트만 기록한 과거 실행은 쓰기 중지 근거로 쓸 수 없다. 두 JDK × 세 DB × 두 복귀 시점의 12개 조합이 모두 필요하다. 한 조합만 보려면 `--exercise`에 `--jdk 21 --engine postgres --cut switch`를 더한다. 부분 실행은 대조에 성공해도 종료 1이다.

## 근거 재대조

JDK 17 실행기가 첫 줄에 출력한 `build/phase14/persistent/run-…` 폴더를 `RESULT`로 지정한다. 아래 명령은 서버를 다시 띄우지 않고 같은 빌드의 WAR, DB별 `observation.json`, 단계별 `server.log`, 전체 `receipt.json`을 대조한다.

```sh
python3 -B -m verification.transition.portal.persistent.run --run "$RUN" --verify "$RESULT"
```

세 DB 모두 통과하면 종료 0이다. `--engine postgres`, `--engine mysql`, `--engine mariadb`로 한 종류만 실행하면 성공해도 불완전하므로 종료 1이다. 입력·기동·업무·근거 오류는 종료 2다. 실패한 실행에 다른 실행의 기록을 보충하지 않는다.

합성 데이터와 일회성 계정만 사용한다. 원본 DB와 복원 DB는 시험 컨테이너를 제거할 때 함께 사라지며, 덤프는 실행 중에만 사용한다. 로컬 결과와 로그를 공개하지 않는다. 실제 장애 때 전환 이후의 쓰기를 어떻게 회수할지, 운영 DB의 복구 시점·시간을 보장하는지까지 입증하지 않는다. **두 계열과 `egov.3`의 배포는 계속 보류(HOLD)**한다.

## 2026-12-30 미착수 그룹 재실행

네 스타터를 현재 소리로 다시 빌드하고(`build/phase12/starters/run-f6s2z0ho`) 포털 두 판을 다시 만들었다(`build/phase13/portal/run-k54h0p73`, 시험 68건씩 통과). 외부 Tomcat과 세 DB 시험을 다시 돌려 종료 0을 받았다: PostgreSQL 17.6·MySQL 8.0.46·MariaDB 11.4 각각 기준→이행→백업 복귀 3단계 모두 통과(`build/phase14/persistent/run-gx30pomd`). 근거 재대조도 종료 0이다. 판정(HOLD)은 그대로다.
