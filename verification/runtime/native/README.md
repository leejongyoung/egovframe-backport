# 원본과 시험 전용 대조군 · GitHub 호스팅 러너

[워크플로](../../../.github/workflows/native.yml)는 Ubuntu 24.04, Windows 2025, macOS 15 Intel에서 `line43`(4.3.2 / JDK 8)과 `line51`(5.1.0-Beta-2 / JDK 17)을 따로 실행한다. **원본의 실패도 그대로 남기는 진단**이다. 성공은 해당 OS에서 원본 기본 시험을 실행했다는 뜻이며, 서버 연동 검증이나 제출·배포 승인으로 해석하지 않는다. 기존 보류 판정은 유지한다.

[2026-12-29 원본 시험 결과](../../../contribution/phase10.md): 6개 모두 격리와 시험 집계를 완료했으나 Maven이 종료 코드 1을 반환했다. 4.3.2는 공통 MVC 컴파일 실패, Beta-2는 공통 파일 처리 시험 오류가 있었다. 프로젝트 생략과 시험 건너뜀을 구분한 OS별 수치는 보고서에 있다.

## 원본과 대조군의 경계

- `verify/phase11-runtime-controls`에서만 `Control` 작업을 실행한다. 원본 Git 트리에서 캐시를 준비한 **뒤** 새 시험 사본에만 수정안을 적용한다. 4.3.2는 [XSD](../controls/security-xsd.md)·[홈](../controls/file-home.md)·[스트림](../controls/offline-io.md), Beta-2는 [스트림](../controls/beta-offline-io.md) 하나다. 원본 POM과 제품 코드를 유지하고, validation 클래스나 DB는 추가하지 않는다. 이 대조군은 `tools.runtime43_tests --kind native`이며 기존 `control`(validation 프로젝트 제외)이나 `services`(클래스 보충·서버 연동)와 다르다.
- 다른 브랜치에서 수동 실행하거나 `verify/phase10-native-runners`에 푸시하면 `Original`이다. 기존 원본 시험에는 아래 명령을 그대로 쓰고, 대조군만 `--variant control`을 추가한다. 두 작업 모두 원본 준비 실패, 격리 실패, 시험 실패를 구분한다.
- 대조군의 `work/cases.json`에는 LF 기준 수정안 SHA-256과 실패·오류·건너뜀 식별자, Windows 조건부 4건의 상태를 별도로 남긴다. XML 원문·예외 메시지·스택·로컬 경로는 올리지 않는다. [OS별 전후 대조](comparison.md)는 동일한 태그·커밋끼리만 하며, 한 OS의 통과로 다른 실행의 건너뜀을 지우지 않는다.

## 실행 조건과 순서

로컬 PC·자체 호스팅 러너에서 실행하지 않는다. 워크플로에서 태그와 커밋, Git 아카이브의 파일별 바이트와 루트 POM을 확인한 일회용 소스, `JAVA_HOME`의 Temurin JDK, 검증한 Maven 3.9.16, Python 3.12가 필요하다. 저장소 루트에서 다음처럼 호출한다. `LINE`은 `line43` 또는 `line51`, `MVN`은 Windows에서 `mvn.cmd`, 나머지 OS에서 `mvn`이다. 세 경로는 절대 경로로 지정한다. 소스 밖의 `work`는 없거나 비어 있어야 한다. 원본 시험도 파일을 쓸 수 있으므로 소스는 매번 새로 추출한다.

```bash
python -m verification.runtime.native.run --line "$LINE" --source "$BASE/src" \
  --maven "$BASE/maven/bin/$MVN" --work "$BASE/work"
```

1. **온라인 준비:** 소스 사본에서 `-DskipTests -Dmaven.javadoc.skip=true -fae clean package`로 시험 소스까지 컴파일하되 시험은 실행하지 않는다. [사용자·전역 설정](../../web-sample/settings.xml)과 빈 전용 Maven 저장소를 쓴다. 4.3.2는 validation 성공 후 MVC의 `RteFieldChecks.java` 21·43행에서 `FieldChecks`가 없어 그 프로젝트만 실패해야 진행한다. 5.1은 Boot 포함 전체 패키징 성공이 필요하다. BOM·의존성 다운로드 실패를 원본 시험 실패로 세지 않는다.
2. **제공자 준비:** 프로젝트 밖에서 `maven-dependency-plugin:3.8.1:get`으로 Surefire 제공자와 전이 의존성을 받는다. 4.3.2는 JUnit 4 제공자 3.5.2, 5.1은 JUnit Platform 제공자 3.6.0을 쓴다. 5.1은 프로젝트와 제공자에 필요한 launcher 1.12.2·1.14.4가 모두 있는지도 확인한다.
3. **시험:** 준비 단계의 `target`, 홈, 임시 폴더는 재사용하지 않는다. Maven 저장소만 공유하고 원본 루트에서 `-o -fae clean test`를 **한 번** 실행한다. 모듈 제외, 선별 시험, 생략 옵션, 복원 클래스나 서비스는 추가하지 않는다. UTF-8, 영어 JVM 메시지, `Asia/Seoul` 시간대를 사용한다.

`-o`만으로는 시험 코드의 통신을 막지 못한다. [Linux](linux.py)는 전용 네트워크 이름공간의 루프백만 사용하고, [macOS](macos.py)는 `sandbox-exec`으로 통신과 쓰기 경로를 제한하며, [Windows](windows.py)는 일회용 WFP 필터로 해당 JVM의 IPv4·IPv6 소켓을 차단한다. OS별 제약이 달라 연결 오류·조건부 시험 결과가 같을 필요는 없다. 격리에 실패하면 격리 없이 재시도하지 않는다.

## 판독

| CLI 종료 | `status` | 의미 |
| --- | --- | --- |
| 0 | `success` | Maven 시험 종료 0, 전체 reactor 성공, 실제 실행 근거 확인 |
| 1 | `maven-failure` | Maven 시험 종료 1, 실패한 프로젝트와 실제 시험 근거 확인. 원본 4.3.2의 알려진 실패도 성공으로 바꾸지 않음 |
| 2 | `runner-failure` | 준비·격리 오류, 캐시 누락, 판독 불일치, 실행 사례 없음 등. 제품 실패나 통과로 판정하지 않음 |

작업 경로를 준비한 뒤에는 실패해도 `work/result.json`을 남긴다. `line`, `status`, `stage`(`setup`, `package`, `provider`, 대조군만 `controls`, `test`, `report`), `diagnostics`와 함께 준비 단계의 `package_exit`, `provider_exit`, 실제 시험의 `exit_code`를 구분한다. 종료 코드를 받지 못한 단계는 `null`이다. `build`는 전체 Maven 결과, `projects`는 프로젝트명별 `reactor`와 시험 근거 `classification`, `totals`는 전체 집계다. 판독 전에는 `build`가 `null`, 집계와 프로젝트가 빈 객체다.

- 프로젝트와 전체의 `tests`는 XML 사례 수다. `passed`는 여기에서 `failures`, `errors`, `skipped`를 뺀 값이고 `xml`은 보고서 수다. [4.3.2 판독기](../../../tools/runtime43_tests.py)와 [5.1 판독기](../../../tools/reactor51.py)가 Maven 로그와 실제 XML을 대조한다.
- `reactor=SKIPPED`는 선행 실패 등으로 빌드하지 못한 프로젝트다. [5.1 원본 POM](../line51.md)의 서비스 모듈 네 곳은 `tests-skipped`, Boot starter 세 곳은 `no-tests`다. 모두 XML 사례의 `skipped`와 구분한다. [4.3.2 기존 기록](../tests43.md)의 `fieldchecks-compile`과 `test-issues`도 각각 컴파일 실패와 시험 실패·오류로 구분한다.
- `stage=package`의 `import-pom`, `timeout`, `gav:그룹:아티팩트:버전` 등은 저장소 조회를 점검할 단서다. `offline-cache-miss`는 준비한 캐시를 점검한다. 원문 예외·환경 변수·경로를 담을 수 있는 로그, XML, 소스 및 캐시는 업로드하지 않는다. 결과 JSON과 워크플로의 별도 입력 기록만 보관한다.
