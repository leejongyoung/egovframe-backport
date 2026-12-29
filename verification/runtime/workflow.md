# 원본 전체 빌드 전용 GitHub Actions

[Original runtime builds](../../.github/workflows/runtime.yml)는 실행환경 두 태그를 별도 Ubuntu 24.04 러너에서 빌드한다. **4.3.2의 알려진 실패를 재현해도 해당 작업과 전체 실행은 실패로 남는다.** 대조군의 성공이나 판독기의 종료 코드 0을 원본 빌드 성공으로 바꾸지 않는다. 한쪽 실패로 다른 쪽을 취소하지 않으므로 두 작업을 따로 확인한다.

## 실행과 기준

기본 브랜치에 워크플로가 등록된 뒤 비공개 저장소의 **Actions → Original runtime builds → Run workflow**에서 검토한 브랜치를 선택한다. `workflow_dispatch` 전용이며 push·PR·예약 실행은 없다. 아래는 판독 기준이지 이 워크플로의 원격 실행 실적이 아니다.

| 작업 | 명령과 범위 | 판독 기준 |
| --- | --- | --- |
| `v4.3.2-Final / Temurin 8` | [원본과 대조군](line43.md) 모두 `-fae -Dmaven.test.skip=true clean package`. 대조군만 `-pl '!Presentation/spring-modules-validation'` 추가 | 원본 종료 1, 30/31 성공. validation 0.9의 클래스 0개, MVC의 `RteFieldChecks.java` 21·43행에서 `FieldChecks` 누락. 대조군 종료 0, MVC 포함 30/30 성공. 시험 컴파일·실행 생략 |
| `v5.1.0-Beta-2 / Temurin 17` | [원본 기본 시험](line51.md#전체-프로젝트의-기본-시험) 포함 `-fae clean verify`. 명령행에서 제외 없음 | 종료 0, 34/34 성공, Surefire XML 374개, 시험 3,104건 중 3,099건 통과·Windows 전용 5건 건너뜀, 실패·오류 0건 |

- 두 태그는 [릴리스 원장](../../artifacts/releases.csv)의 커밋과 루트 POM SHA-256을 기준으로 한다. 태그가 가리키는 커밋이 워크플로에 고정된 전체 ID와 같은지 확인한다. [Git 아카이브 검사](../../tools/repeat_build.py)로 소스 파일별 blob ID와 실행 비트도 대조한다. 4.3.2 대조군은 같은 아카이브를 다시 풀며 원본에 클래스를 보충하는 [별도 실험](recovery/README.md)이 아니다.
- Maven 3.9.16은 압축 파일의 SHA-512를 확인한다. Temurin은 주 버전을 지정하고 실제 버전은 Maven 출력에서 읽는다. 각 빌드는 다른 홈·임시 경로·빈 Maven 저장소로 시작한다. [사용자·전역 설정](../web-sample/settings.xml)은 Central·센터 저장소를 지정한다. 태그와 별도로 네트워크와 의존성 공급 상태의 영향을 받는다.
- [4.3.2 판독기](../../tools/reactor43.py)는 전체 계획·실행·요약과 MVC 오류가 모두 맞아야 한다. 원본 캐시에 validation 0.9가 있으면 거부한다. 대조군에서만 센터 POM·JAR의 저장소 ID, 크기·SHA-256과 JAR의 `FieldChecks.class`를 확인한다. 다른 컴파일 오류·의존성 다운로드 실패·예상 밖의 원본 성공도 같은 관측으로 인정하지 않는다.
- [Beta-2 판독기](../../tools/reactor51.py)는 Maven 기록과 Java 17 XML을 대조한다. 시험을 생략한 원본 POM 네 곳과 시험이 없는 모듈을 통과 건수로 세지 않는다. 건너뛴 메서드 목록은 [고정 소스에서 뽑은 목록](../../tools/windows_cases.py)과 일치해야 한다. [Windows 전용 다섯 건](windows/README.md)은 [별도 수동 워크플로](../../.github/workflows/windows-tests.yml)에서 실행하며 Linux 집계에 더하지 않는다.

## 실패와 보관 자료 읽기

1. 각 작업의 요약에서 `source`와 해당하는 경우 `control`의 Maven 종료 코드를 읽는다. 로그 판독이나 입력·시험 범위 확인에서 중단됐다면 알려진 실패의 재현으로 보지 않는다. 위 계열별 로컬 절차로 같은 태그를 새로 풀고 원시 로그를 확인한다.
2. 대조를 마친 작업만 `runtime-시도번호-line43` 또는 `runtime-시도번호-line51`에 `runtime.json`을 14일 보관한다. `workflow_commit`은 이 저장소의 실행 기준, `revision.commit`은 실행환경 원본이다. 같은 실행·시도인지 `run_id`와 `attempt`를 대조한 뒤 `exit`와 `reactor`를 함께 본다. `line43`의 `reactor.source.build`는 `FAILURE`, `reactor.control.build`는 `SUCCESS`로 구분된다. 마지막 단계에서 원본 Maven 종료 코드를 그대로 반환한다.
3. 권한은 `contents: read`이고 checkout 자격 증명을 남기지 않는다. 소스·캐시·JAR·원시 로그·XML·시험 예외 상세는 업로드하지 않는다. JSON은 빌드와 시험 범위를 판독한 요약이지 센터 배포본의 출처 증명, 바이너리 일치 확인 또는 배포 승인이 아니다.
