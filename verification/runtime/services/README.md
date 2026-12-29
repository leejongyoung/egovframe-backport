# 실행환경 4.3.2 · 일회용 서비스 통합 시험

[run.sh](run.sh)는 **한 번의 Maven 실행**에만 쓰는 MySQL, MongoDB, Redis, Cassandra를 준비한다. 기존 서버나 호스트의 포트를 사용하지 않는다. [기존 원본 시험 결과](../tests43.md)를 대체하지 않으며 제출·배포 **HOLD**는 유지한다.

[두 독립 실행 대조](repeat.py)에서 조립 JAR과 소스 지문이 일치했고, 프로젝트와 사례별 결과 차이는 0건이었다. 두 번 모두 1,953/1,957 통과, 실패·오류·미실행 0, Windows 조건부 4건 건너뜀이었다. 같은 결과를 재현했지만 엄격 판정은 미통과다.

## 전체 대조군 실행

저장소 루트에서 root가 아닌 계정으로 실행한다. 로컬 Linux 컨테이너를 실행할 수 있는 Docker, Bash, Git, OpenSSL, rsync, Python 3.12가 필요하다. 원격 Docker 데몬을 지정하지 않는다. `build/phase5/runtime/objects.git`에 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`가 있어야 한다. [조립 JAR과 영수증](../recovery/README.md), `build/phase7/maven43` 및 `build/phase7/maven-control43`은 읽기 전용 입력이다.

시험 전에 Maven과 아래 표의 서버 이미지를 각 스크립트에 고정한 다이제스트로 확보한다. Maven 이미지는 네트워크 보유용으로도 사용한다. `run.sh`는 로컬 Unix 소켓만 사용하고 서버를 포함해 `--pull=never`로 실행하므로 누락된 이미지가 있으면 중단한다.

```bash
docker pull maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175
```

| 준비 순서 | 내부 포트 | 시험 대상 |
|---|---:|---|
| [MySQL](mysql.md) | 3306 | `fdl.access` 권한 조회 |
| [MongoDB](mongodb.md) | 27017 | `psl.data.mongodb`와 `psl.reactive.mongodb`의 익명·인증 연결 |
| [Redis](redis.md) | 6379 | `psl.reactive.redis`의 인증 및 목록 쓰기 |
| [Cassandra](cassandra.sh) | 9042 | `psl.reactive.cassandra`의 인증과 `com.sample` 조회·변경 |

### 새 실행과 기준 실행을 한 번에 대조

[자동 대조](automation.py)는 첫 번째 실험 폴더를 읽기 전용 기준으로 삼는다. 조립본 대조용 `build/phase7/center`도 필요하다. 아래 예시의 `build/phase9/03`에는 `spring-modules-validation-0.9.jar`와 `receipt.json`이 있다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.services.automation \
  build/phase14/15/services-op13w64r --assembly build/phase9/03 --case-ids
```

`build/phase15/28/services-*`에 새 사본을 준비하고 아래의 단독 실행과 같은 시험 수정안과 서버를 사용한다. 두 실행의 로그·XML·준비 기록을 [사례별로 다시 판정](repeat.py)한 뒤 모듈별 `target/classes`와 `target/test-classes`의 `.class` 경로와 SHA-256을 비교한다. `clean test` 출력이며 배포 JAR이나 센터판과의 비교가 아니다. 새 폴더의 `comparison.json`과 표준 출력에서 다음을 구분한다.

- `runs[].full_inventory`와 `windows_only_skips`: [같은 실행의 기본 사례 1,957개와 조건부 건너뜀](../tests43.md#1957건을-한-실행-안에서-다시-판정하기--phase-13-13)을 각각 확인한다. 두 값이 참이어도 전체 통과가 아니다. XML의 OS·아키텍처·Java 버전은 두 실행에서 모두 같아야 한다.
- 새 실행과 `--verify`는 `case_groups`에 한쪽 이상에서 보고한 모든 ID를 기준(`before`)과 비교 대상(`after`)의 결과별로 묶는다. 보관 자료만 대조할 때에는 `--case-ids`로 같은 목록을 출력한다. `passed`, `failure`, `error`, `skipped`는 XML에 기록된 결과이고 `absent`는 해당 실행에 보고되지 않았다는 뜻이다. 두 실행의 합집합으로 `full_inventory`를 판정하지 않는다.
- `runs[].skip_reasons`의 `windows-required`는 Linux에서 [Windows 전용 사례](../windows/line43.md)의 JUnit 조건 미충족을 확인한 경우다. 근거가 부족하면 `unverified`로 남긴다. `skip_reason_changes`가 있으면 결과 건수가 같아도 재현으로 인정하지 않는다.
- `runs[].lifecycle`: Maven 전후 서버와 네트워크 보유 컨테이너의 ID·격리 점검 및 종료 후 정리 확인. Phase 10의 기록은 `null`, Phase 12의 `removal_order`는 `null`이다. Phase 13과 새 실행 모두 ID별 역순 제거까지 확인하고 접두사와 컨테이너 ID를 공유하지 않아야 `isolated_repeat=true`다. 이 값만으로 시험 통과나 결과 일치를 뜻하지 않는다.
- `class_changes`: 경로별 이전/이후 해시(`null`은 해당 경로 없음). `paired_match`는 기존 `reproducible`과 클래스 일치가 모두 참일 때만 참이다.
- `paired_match`와 `both_complete`가 모두 참이면 종료 0, 차이가 있거나 건너뜀 등 미통과가 있으면 1, 준비·격리·정리 또는 근거 오류는 2다. Maven 자체의 종료 코드와 다르다.

Docker를 실행하지 않고 보관된 두 실험만 대조하려면 `--assembly build/phase9/03` 대신 `--against build/phase10/services-GTnJkDkc`처럼 다른 실험 폴더를 지정한다. 기존 파일에 쓰지 않고 결과를 표준 출력으로만 보낸다.

새 실행의 실험 폴더를 `NEW`로 지정하면 아래 명령으로 두 사본에서 대조표 전체를 다시 계산한다. `--verify`에는 원래 출력 그대로의 JSON이 필요하다. 로그의 모듈별 JaCoCo 출력 경로와 Surefire 클래스 시작·종료 및 건수를 사본별 XML과 대조한다. 사례명은 로그 합계에서 추정하지 않고 XML에서 읽는다. `runs` 순서, `log_sha256`, `xml_tree_sha256`, 리액터 상태(`reactor`), 사례 ID 또는 판정 등을 바꾸면 종료 2다. 서명이나 외부 인증을 제공하지 않는다.

```bash
mise exec python@3.12.16 -- python -B -m verification.runtime.services.automation \
  build/phase14/15/services-op13w64r --against "$NEW" --verify "$NEW/comparison.json"
```

**[Phase 12 → 13 보관분 대조 결과](../tests43.md#phase-14-15--직전-서비스-대조군과-비교)**: 제품·시험 클래스 1,411개와 사례 1,957개의 결과가 같았다. `paired_match=true`지만 두 실행 모두 4건을 건너뛰어 `both_complete=false`, 종료 1이었다. Phase 12에는 제거 순서가 없어 `isolated_repeat=false`다. 새 서버의 준비·격리·정리 관측값이 아니다.

### 기준 실행을 별도로 만들 때

단독 실행에는 [회귀 시험 스크립트](../controls/regression.sh)를 사용한다.

```bash
export PATH="$(mise where python@3.12.16)/bin:$PATH"
bash verification/runtime/controls/regression.sh build/phase9/03
```

이 명령은 새 작업 폴더에 validation 복원본과 전용 Maven 캐시를 준비하고, 세 시험 수정안 적용과 입력 대조를 마친 뒤 `run.sh`를 호출한다. Maven 실패가 있어도 [전체 로그·Surefire XML 대조](../tests43.md) 결과를 확인한다. 서버 준비나 Maven 종료 코드 0만으로 전체 시험 통과를 선언하지 않는다.

## 두 실행의 재현성

`regression.sh`로 각각 새로 만든 두 **실험 폴더**를 원래 위치에서 지정한다. `run/`만 복사하거나 같은 사본을 다시 판정한 결과는 독립 실행이 아니다.

```bash
python3 -m verification.runtime.services.repeat build/phase10/services-GTnJkDkc "$SECOND"
```

[비교기](repeat.py)는 두 사본의 모듈 POM·소스·시험 수정안과 조립 클래스, 준비 기록, 실행 전 목록을 확인하고 Maven 로그·종료 코드·XML로 `results.json`을 각각 재판정한다. 같은 소스 폴더, 같은 로그 또는 같은 Maven 종료 시각이면 독립성을 확인할 수 없어 거부한다. 서로 다른 시각과 로그가 서버의 독립 생성까지 증명하지는 않는다.

`case_changes`는 모듈·클래스·매개변수를 포함한 사례별 이전/이후 상태다. `null`은 해당 실행 XML에 없는 사례다. `runs`에는 실행별 미실행 메서드(`missing`)와 건너뛴 사례(`skipped`)를 따로 둔다. `reproducible`은 입력과 결과 일치, `both_complete`는 두 실행 모두 전체 통과를 뜻한다. 같은 네 사례를 건너뛰어도 전체 통과가 아니다. 둘 다 참이면 종료 0, 차이 또는 미통과는 1, 근거 오류는 2다. 원본 판정과 제출·배포 **HOLD**는 바뀌지 않는다.

## 준비된 사본으로 직접 실행

```bash
bash verification/runtime/services/run.sh SOURCE REPO OUTPUTDIR [artifactId ...]
```

- 세 경로 모두 **절대 경로**로 지정하고 서로 겹치지 않게 한다. 저장소 안에서는 `build/phase15/28/` 또는 이전의 `build/phase10/`, `build/phase12/13/`, `build/phase13/13/`, `build/phase14/15/` 아래에서만 실행한다. 쉼표·큰따옴표·줄바꿈은 사용할 수 없다.
- `SOURCE`는 `target`이 없는 새 4.3.2 시험 사본, `REPO`는 오프라인 의존성과 Surefire JUnit 4 제공자를 갖춘 별도의 쓰기 가능한 캐시 사본이다. 둘 다 변경되므로 원본·공용 캐시·사용자 홈을 지정하지 않는다. `run.sh`는 조립이나 시험 수정안을 적용하지 않는다.
- `OUTPUTDIR`의 상위 폴더만 미리 만든다. 출력 폴더가 이미 있으면 중단한다. 소스와 결과를 옮기기 전에 판정한다. `SOURCE`의 실제 절대 경로를 컨테이너에서도 그대로 사용해 모듈별 `target/surefire-reports/TEST-*.xml`의 `basedir`를 대조할 수 있다.
- 모듈을 생략하면 전체를 실행한다. 선별 실행은 예를 들어 위 세 경로 뒤에 `org.egovframe.rte.fdl.access org.egovframe.rte.psl.reactive.redis`를 붙인다. `-pl`과 `-am`으로 의존 모듈도 포함하고 네 서버 모두 준비한다. 선별 결과는 전체 판정에 합산하지 않는다.

## 격리와 결과 보존

`--network none`으로 시작한 보유 컨테이너에서 `sleep`으로 네트워크 공간을 유지한다. 서버별 준비 스크립트에 이번 실행의 컨테이너 이름과 보유 컨테이너 ID를 차례로 전달한다. 준비 확인을 모두 마친 뒤 Maven도 같은 `--network container:ID`로 실행한다. 루프백만 공유하며 호스트에 포트를 게시하지 않는다. 익명 쓰기와 데이터 삭제가 있는 시험이므로 이 구성을 외부에 노출하지 않는다.

Maven 3.9.16·Temurin 8은 읽기 전용 루트 파일시스템에서 임시 홈과 전용 캐시를 사용한다. [설정 파일](../../web-sample/settings.xml)을 읽기 전용으로 연결하고 사용자·전역 설정에 모두 지정한다. `-V -B -ntp -o -fae -Dstyle.color=never clean test`로 실행하며 시험을 생략하지 않는다.

- 각 서버의 인증·조회 등 준비 확인 뒤 `network.before`, Maven 종료 직후 `network.after`에 보유 컨테이너와 네 서버의 이름·ID·실행 여부·네트워크 모드·포트 게시 상태를 기록한다. 두 시점에 같은 ID, 보유 컨테이너의 `none`, 네 서버의 `container:ID`, 포트 미게시를 요구한다. 전 구간을 감시하거나 Maven 컨테이너를 별도 관찰한 기록은 아니다.
- 정상적인 Maven 종료 시 Maven 컨테이너는 `--rm`으로 사라진다. `cleanup.removed`에는 Cassandra → Redis → MongoDB → MySQL → 보유 컨테이너 순으로 제거에 성공한 이름과 ID가 한 번씩 있어야 한다. 제거 대상 ID와 해당 실행 접두사의 잔여 컨테이너가 모두 없을 때만 `cleaned`에 접두사를 남긴다.
- `OUTPUTDIR/maven.log`는 버전 배너를 포함한 Maven 표준 출력·오류 원문이다. `maven.status`에는 종료 코드 한 줄을 쓴다. 원시 로그, XML, 캐시와 시험용 데이터는 로컬에만 보관한다.
- 준비 실패나 Maven 시작 실패로 `maven.status`가 없거나 실행기 종료 코드와 다르면 정상적인 시험 결과로 판정하지 않는다. 준비 메시지는 Maven 로그와 별도로 터미널에 출력된다.
- 정상 종료·실패·HUP/INT/TERM에서 이번 실행의 Maven, 서버, 보유 컨테이너 순으로 정리한다. 강제 종료나 Docker 장애로 정리가 중단되면 시작 시 출력한 **해당 실행의 접두사**로 `docker container ls -a`에서 잔여물을 확인하고 그 컨테이너만 같은 순서로 제거한다. 호스트의 작업 사본과 결과는 남긴다.
