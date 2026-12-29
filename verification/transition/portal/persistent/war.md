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

## 근거 재대조

첫 줄에 출력된 `build/phase14/persistent/run-…` 폴더를 `RESULT`로 지정한다. 아래 명령은 서버를 다시 띄우지 않고 같은 빌드의 WAR, DB별 `observation.json`, 단계별 `server.log`, 전체 `receipt.json`을 대조한다.

```sh
python3 -B -m verification.transition.portal.persistent.run --run "$RUN" --verify "$RESULT"
```

세 DB 모두 통과하면 종료 0이다. `--engine postgres`, `--engine mysql`, `--engine mariadb`로 한 종류만 실행하면 성공해도 불완전하므로 종료 1이다. 입력·기동·업무·근거 오류는 종료 2다. 실패한 실행에 다른 실행의 기록을 보충하지 않는다.

합성 데이터와 일회성 계정만 사용한다. 원본 DB와 복원 DB는 시험 컨테이너를 제거할 때 함께 사라지며, 덤프는 실행 중에만 사용한다. 로컬 결과와 로그를 공개하지 않는다. 실제 장애 때 전환 이후의 쓰기를 어떻게 회수할지, 운영 DB의 복구 시점·시간을 보장하는지까지 입증하지 않는다. **두 계열과 `egov.3`의 배포는 계속 보류(HOLD)**한다.
