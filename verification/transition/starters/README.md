# 실제 Beta-2 스타터 전환 대조

[기존 소비자 시험](../README.md)과 달리 `v5.1.0-Beta-2`의 `Boot` 아래 [네 모듈](inventory.md) 소스를 직접 컴파일한다. 기존 실행환경의 부모 POM, 센터 사설 버전 또는 배포 JAR을 그대로 사용한 시험은 아니다. 독립적인 시험 POM과 공개 Boot BOM을 사용한다. `4.3.2` 백포팅에 이 결과를 적용하지 않는다.

| 단계 | 공개 Boot | 관측하는 것 |
| --- | --- | --- |
| `baseline` | 3.5.16 | 원본 `src`와 시험을 함께 패키징한 기준값 |
| `unchanged` | 4.1.4 | 같은 소스·시험·POM에서 BOM만 바꿔 `test-compile`. 성공해도 기동·동작은 미확인 |
| `migrated` | 4.1.4 | 필요한 API·의존성만 임시 사본에서 옮긴 뒤 같은 시험을 다시 실행하고 패키징 |

## 모듈별 관측 · JDK 17

| 모듈 | 3.5.16 기준 시험 | 4.1.4 무수정 컴파일 | 4.1.4 이행 후 시험 | 확인한 동작 |
| --- | ---: | --- | ---: | --- |
| [Access](access/src/test/java/org/egovframe/backport/starters/access/AccessStarterTest.java) | 3/3 | 실패 | 3/3 | JDBC 자동설정 경로 변경. H2에서 사용자 역할·경로를 조회하고 재적재 전후의 차이를 확인 |
| [Security](security/README.md) | 2/2 | 실패 | 2/2 | 자동설정 순서·공급자·역할 계층·인가 API와 분리된 JAR을 반영한 사본에서 세션과 DB 정책 확인 |
| [Logging](logging/README.md) | 18/18 | 성공 | 18/18 | 기존 17건과 추가 등록·예외 후 정리 1건. 새 후처리기와 등록 키를 함께 사용 |
| [Crypto](crypto/src/test/java/org/egovframe/backport/CryptoStarterTest.java) | 3/3 | 성공 | 3/3 | 별도 이행 없이 공개 API로 설정 바인딩, UTF-8 왕복과 DB 필드 처리 확인 |

**BOM만 교체하는 안은 보류다.** 각 모듈은 독립 JVM에서 실행했다. 두 컴파일 실패는 같은 원인이 아니다. Access는 JDBC 자동설정 참조만 이동했지만 Security에는 추가 의존성과 API 변경이 필요했다. 컴파일된 Logging·Crypto 역시 네 스타터를 같이 쓰는 앱의 동작을 입증하지 않는다. Crypto의 관측은 기능 검증에 한정한다.

## 실행

JDK 17과 [확인된 Maven 3.9.16](../../maven/)을 쓴다. `BETA_SOURCE`는 [고정한 커밋](../../../artifacts/releases.csv)의 루트다. 각 모듈의 `src` 전체를 경로순으로 정렬한 `SHA-256  상대경로`와 LF의 SHA-256을 원본 Git 아카이브 기준값과 대조한다. 원본 시험을 덮어쓰지 않는다.

```sh
python3 -m verification.transition.starters.run --source "$BETA_SOURCE" --maven "$MAVEN_HOME" --online
# 캐시가 준비된 후에는 --online 없이 실행한다. 첫 줄에 표시된 디렉터리를 지정한다.
python3 -m verification.transition.starters.run --verify "$RUN"
```

`build/phase12/starters/public/repository` 전용 캐시를 공용으로 쓴다. 동시에 다른 실행으로 쓰지 않는다. `--module access` 등으로 부분 실행할 수 있으나 [후보 판정](../../../contribution/candidate.md)에는 네 모듈 모두 필요하다. 종료 0은 모든 단계 성공, 1은 컴파일 또는 시험 미통과, 2는 준비·근거 오류다. **무수정 컴파일 실패는 이행 성공으로 상쇄하지 않는다.**

`--verify`는 현재 시험·이행 규칙으로 입력 사본을 다시 구성해 원본과 단계별 POM·소스를 대조한다. 두 공개 Boot BOM, 4.1.4가 가져오는 세 BOM, 자동설정 JAR을 [고정 해시](../../../tools/upgrade_compatibility.py)로 확인한다. Maven 종료 기록과 JDK 17 XML의 Boot 버전·시험 이름·결과를 대조하고 패키징한 시험 JAR의 등록 파일, 설정 클래스와 내장 POM을 확인한다. 서명이 없는 로컬 관측이고 모든 전이 의존성의 출처나 프로그램 동작 전체를 증명하지 않는다. 원본, 로그, 로컬 경로가 든 `classpath.txt`와 시험 바이너리는 `build/`에만 둔다.
