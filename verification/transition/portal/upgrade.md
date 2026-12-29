# 공개 Boot 3.5.16 → 4.1.4 전환 자동화

[모아 업무포털](README.md)의 **같은 소스**를 두 공개 Boot BOM과 각각에 맞는 네 시험 스타터로 빌드한다. 두 WAR와 시험을 대조하고, 선택하면 PostgreSQL·MySQL·MariaDB에서 실제 WAR를 바꾸고 복귀한다. 운영 앱을 수정하거나 배포하는 명령이 아니다. 4.3.2·5.1.0-Beta-2와 `egov.3`은 모두 **HOLD**다.

## 새 실행

저장소 루트에서 Python 3.12, JDK 17(`JAVA_HOME`), Maven 3.9.16(`MAVEN_HOME`)을 쓴다. `STARTERS`는 [기준·무수정·이행 시험](../starters/README.md)을 보관한 `build/phase12/starters/run-…` 폴더다. 기준·이행의 패키징과 시험은 모두 통과해야 한다. 무수정 컴파일 실패가 이행 성공으로 바뀌는 것은 아니다.

```sh
python3 -B -m verification.transition.portal.upgrade \
  --maven "$MAVEN_HOME" --starters "$STARTERS" --persistent \
  --output build/phase14/37/upgrade.json
```

- 기본 Maven 실행은 오프라인이다. 의존성을 처음 준비할 때만 `--online`을 추가한다. `build/phase13/portal/{baseline,migrated}/repository` 두 캐시는 분리한 채 사용하고 동시에 갱신하지 않는다. 기존 실행을 덮어쓰지 않는다.
- [빌드](run.py)가 출력하는 `build/phase13/portal/run-…`가 `RUN`이다. [대조](parity.py)는 두 판의 시험 메서드, Maven·JUnit 기록, 실제 시험 JAR과 WAR의 일치, BOM 버전과 스타터를 확인한다. 빌드나 대조가 실패하면 DB 시험을 시작하지 않는다.
- `--persistent`는 [WAR와 DB 복귀](persistent/war.md)에 필요한 로컬 Docker와 준비된 이미지 세 개를 사용한다. 실행기가 출력하는 `build/phase14/persistent/run-…`가 `RESULT`다. 각 DB에서 기준판의 신청·첨부를 이행판이 읽고 승인한 뒤 **최초 WAR와 승인 전 백업**으로 돌아간다. 이행 이후의 쓰기를 보존하는 운영 복구 시험은 아니다.
- Docker 없이 두 판만 대조하려면 `--persistent`를 뺀다. 이 경우 `database_restore`는 `NOT_TESTED`다. 시험 통과를 영속 DB 복원 성공으로 간주하지 않는다.

## 보관본만 재대조

`RUN`과 `RESULT`를 위에서 출력된 경로로 지정한다. 새로 빌드하거나 JVM·Docker를 실행하지 않는다. 스타터, 두 전용 캐시, 빌드 사본과 시험 보고서, WAR, DB별 관측 기록·기동 로그와 영수증은 원래 경로에 보관한다. 현재 소스·POM도 검사하므로 변경 전 Phase 13 기록은 이번 실행을 대신할 수 없다.

```sh
python3 -B -m verification.transition.portal.upgrade \
  --run "$RUN" --persistent-run "$RESULT" --verify build/phase14/37/upgrade.json
```

따로 실행한 두 시험을 처음 결합할 때는 `--verify` 대신 `--output`과 새 파일명을 준다. DB를 시험하지 않은 기록은 `--persistent-run` 없이 대조한다. DB를 포함한 통합 파일에서 이 옵션을 빼거나 다른 WAR의 DB 기록을 붙이면 검증이 실패한다. `--verify`는 원자료로 계산한 JSON을 기존 파일과 바이트 단위로 비교한다. 로그와 통합 파일은 내부 대조용이며 출처 서명이 아니다.

## 쓰기를 중지한 복귀 기록

`FREEZE_RUN`은 [쓰기 중지 시험](persistent/freeze.py)이 출력한 `build/phase15/freeze/run-…` 폴더다. `RUN`은 그 시험에 사용한 포털 실행이어야 한다. `--freeze-run`은 `--run`에서만 쓰며 `--persistent`·`--persistent-run`과 섞지 않는다. 서로 다른 실행의 일부 결과를 합산하지 않는다.

```sh
mise exec python@3.12.16 -- python -B -m verification.transition.portal.upgrade \
  --run "$RUN" --freeze-run "$FREEZE_RUN" --output build/phase15/46/upgrade.json
mise exec python@3.12.16 -- python -B -m verification.transition.portal.upgrade \
  --run "$RUN" --freeze-run "$FREEZE_RUN" --verify build/phase15/46/upgrade.json
```

현재 포털과 두 WAR의 해시, 각 조합의 관측 기록·로그와 복귀 영수증을 다시 검사한다. 통합 JSON의 `persistent`는 `null`이고, `freeze.trials`에 JDK·DB·복귀 시점별 복구 시간과 쓰기 중지 시간(나노초), 손실·중복 건수가 남는다. JDK 21·25 × 세 DB × 백업 직후(`backup`)·조회 전용 전환 뒤(`switch`) **12개 조합**을 모두 검증해야 `database_restore`가 `SAMPLE_RECOVERED`다. 쓰기를 멈춘 표본의 복귀만 확인한다. 운영 중 발생한 쓰기의 재적용이나 운영 복구 목표 달성, 배포 승인을 뜻하지 않는다. `release`는 `HOLD`다.

| 종료 | 판정 |
| --- | --- |
| 0 | 요청한 범위가 통과했다. 일반 복귀는 세 DB 모두 `RESTORED`, 쓰기 중지 복귀는 12개 조합 모두 `SAMPLE_RECOVERED`다. |
| 1 | 새 빌드·시험이 미통과했거나, 일반 복귀의 DB 또는 쓰기 중지 복귀의 JDK·DB·시점 조합이 일부뿐인 유효한 기록이다(`INCOMPLETE`). |
| 2 | 옵션 오류, 기존 출력 경로, 누락·불일치, 기동·업무·복원 오류다. |
