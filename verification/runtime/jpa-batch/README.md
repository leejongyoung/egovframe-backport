# 4.3.2 · JPA와 Batch의 미실행 판별

**2026-12-29 KST · HOLD.** [이전 호스팅 Windows 실행](../controls/windows-data.md)에서 Data Access가 128/130으로 실패해 두 프로젝트 모두 `SKIPPED`였다. JPA·Batch의 Windows XML은 **0개**다. Windows의 32건이 실패·건너뜀·통과한 것이 아니다. 새 Windows 실행은 없으며, 아래 결과는 **보관된 Linux arm64 XML의 재판독**이다.

| 기본 시험 · JDK 8u504 | Data Access | JPA | Batch | 전체 Maven 종료 |
| --- | ---: | ---: | ---: | ---: |
| [Git 원본](../tests43.md) | 130/130 | 10/10 | 22/22 | 1 |
| validation 보충본 | 130/130 | 10/10 | 22/22 | 1 |
| [서비스 대조군 두 실행](../services/README.md) · 각각 | 130/130 | 10/10 | 22/22 | 0 |

네 실행 모두 JPA **5개 XML**, Batch **13개 XML**에서 같은 클래스·메서드가 한 번씩 통과했다. `클래스 전체명#메서드`를 모듈별로 정렬하고 LF로 연결한 UTF-8의 SHA-256은 JPA `3f0b23d68a57854f5b8213947d7dcf7f07c61a8eece0b63166cd72639390d21e`, Batch `17fcf6c094e1a97bb980cc224d6858ca4837735fb9adb8ebc7c3a17a43975562`다. 전체 실행의 실패나 다른 OS의 빈칸은 이 수치로 바꾸지 않는다.

## 같은 작업 폴더에서 다시 읽기

저장소 루트에서 [판독기](replay.py)에 한 실행의 소스·로그·실제 종료 코드를 지정한다. Maven이나 시험은 실행하지 않는다. `basedir`와 클래스 경로가 필요하므로 XML을 다른 곳으로 옮기거나 요약 JSON만 쓰면 안 된다.

```bash
run=build/phase9/05/original
mise exec python@3.12.16 -- python -B -m verification.runtime.jpa-batch.replay \
  --scope default --kind original --source "$run/source43" \
  --log "$run/maven.log" --exit-code "$(<"$run/maven.status")"
```

보충본은 `run=build/phase9/05/derived`와 `--kind derived`를 쓴다. 서비스 대조군은 `--kind services --source "$work/input/source43" --log "$work/run/maven.log" --exit-code "$(<"$work/run/maven.status")"`로 각 작업을 따로 읽는다. 서비스 대조군은 전체 실행만 허용한다.

Windows에서는 [기존 격리 작업](../native/windows.md)의 **동일 VM에서 정리하기 전** 원본 `line43` 작업을 다음처럼 읽는다. 시험 세 곳을 바꾼 [1차 대조군](../native/README.md)은 `--kind native`다. WFP 차단·종료와 실행 리비전은 별도 확인한다. 과거 ZIP에는 이 원시 XML이 없다.

```powershell
$r = Get-Content -Raw "$env:BASE/work/result.json" | ConvertFrom-Json
if ($r.line -ne 'line43' -or $r.stage -ne 'report') { throw '4.3.2 시험 기록 필요' }
python -B -m verification.runtime.jpa-batch.replay --scope default --kind original `
  --source "$env:BASE/src" --log "$env:BASE/work/test.log" --exit-code $r.exit_code
```

- `--scope default`: 루트에서 `-o -fae clean test`한 전체 31개 프로젝트의 계획을 요구한다. `--scope selected`: 별도 격리 사본에서 `-o -fae -pl :org.egovframe.rte.psl.data.jpa,:org.egovframe.rte.bat.core -am clean test`한 **8개 프로젝트**의 계획만 받는다. 이 인수는 Maven 실행 범위 설명이며 판독기가 실행하지 않는다. 모듈 선별도 Data Access 시험을 그대로 실행하므로 여기서 실패하면 두 모듈을 복원한 것이 아니다. 메서드 선별(`-Dtest`)·시험 생략·설치된 JAR 대체는 허용하지 않는다. 위 표는 선별 실행이 아니다.
- 태그 [34c80d0f](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)의 루트·모듈 POM, 시험 Java, 해당 여섯 모듈의 `src/`, validation 원본 또는 조립 기록을 대조한다. Data Access가 덮어쓴 `outResultFile.txt`는 Maven이 먼저 복사한 입력으로 확인한다. 프로젝트별 `clean`·리액터·XML 합계와 두 모듈의 JDK 8·UTF-8·OS·선행 클래스 경로 및 기본 사례 ID도 비교한다. [기본 패턴](../tests43.md) 밖의 Batch `*Tests.java` 19개는 포함하지 않는다.
- `cases`는 XML에 실제로 나온 ID와 상태다. XML의 `skipped`와 미보고 `unreported`, 프로젝트의 `reactor=SKIPPED`와 선행 미성공 목록 `blocked_by`는 서로 다르다. 양쪽 XML이 모두 없으면 `target_jvm`은 `null`이다. 종료 **2**는 입력·범위·집계 대조 불가, **1**은 전체 Maven 실패 또는 대상·선행 시험·인덱스 출력 미충족, **0**은 이 범위 충족이다. 종료 0도 전체 기본 시험 완주나 후보 승인 판정은 아니다.

## 다시 실행할 때의 전제

[기존 격리 절차](../native/README.md)의 검증된 일회용 태그 사본·빈 홈·전용 캐시·JDK 8·Maven 3.9.16·JUnit 4 제공자 3.5.2를 사용한다. `-o`만으로 통신을 막을 수 없다. 개인 PC에서 Maven을 직접 실행하거나 이전 사본·캐시를 재사용하지 않는다.

- [JPA](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Persistence/org.egovframe.rte.psl.data.jpa/pom.xml#L27-L31)는 logging → Data Access를 요구한다. Spring 내장 HSQL·Hibernate 초기화와 CRUD 4건, Simple 3건, 조회·관계·페이징 각 1건을 구분한다. 외부 DB는 필요 없다.
- [Batch](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Batch/org.egovframe.rte.bat.core/pom.xml#L27-L61)는 추가로 cmmn·idgnr·validation이 필요하다. validation은 자체 시험이 없고 MVC가 선행 조건은 아니다. 내장 HSQL 초기화, 스케줄러 2건의 각 50초 제한, `EgovIndexFileReaderWriterTest`가 쓰는 사본의 `src/test/resources`와 `EgovDeleteStepTest`가 지우는 클래스 경로의 시험 데이터에 유의한다. 인덱스 출력은 Linux 바이트와의 일치 또는 Windows의 CRLF 차이만 별도 표시한다.
- `EgovShellScriptStepTest#testJobRun`은 작업 이름과 `COMPLETED`를 단언한다. [원본 작업 XML](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Batch/org.egovframe.rte.bat.core/src/test/resources/org/egovframe/batch/jobs/delimitedToDelimitedJob-ShellStep.xml#L14-L33)은 `ls -al`과 UTF-8이 활성이고 Windows 예시는 주석이다. Windows 경로에 별도 Unix 도구를 넣거나 작업 XML을 바꾸지 않는다. 실제 Windows 통과 여부는 미확인이다.
