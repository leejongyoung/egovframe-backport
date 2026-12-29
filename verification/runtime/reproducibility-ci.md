# 실행환경 기본 JAR 반복 빌드 · 수동 CI

[Runtime JAR reproducibility](../../.github/workflows/reproducibility.yml)는 **같은 입력으로 두 번 만든 기본 JAR의 전체 SHA-256**을 비교한다. ZIP 시각·권한도 파일의 일부다. 압축을 풀어 내용만 비교하거나 JAR을 다시 포장하지 않는다. 센터 배포본과의 일치, 서로 다른 실행·운영체제 간의 일치, 단위시험 통과는 별도 문제다.

## 실행과 판정

비공개 저장소의 **Actions → Runtime JAR reproducibility → Run workflow**에서 검토한 리비전을 선택한다. 기본 브랜치에 워크플로가 등록되어 있어야 한다. `workflow_dispatch`만 받으며 세 작업은 별도 Ubuntu 24.04 x64 러너에서 독립적으로 진행한다. 한 작업의 실패로 다른 작업을 취소하지 않는다.

| 작업 이름 | 입력 | 정상 관측 조건 |
| --- | --- | --- |
| `Repeat / 5.1.0-Beta-2 original` | [5.1.0-Beta-2 Git 원본](line51.md) · Temurin 17.0.21.1+2 | 두 번 모두 종료 0, 기본 JAR **31/31** 일치 |
| `Repeat / 4.3.2 MVC failure control` | [4.3.2 Git 원본](line43.md) · Temurin 8u514-b01 | 두 번 모두 종료 1, 31개 프로젝트 중 MVC의 `RteFieldChecks` 컴파일만 실패, MVC 기본 JAR만 양쪽 누락, **27/28** 일치 |
| `Repeat / 4.3.2 rebuilt validation` | [4.3.2 validation 재컴파일 파생본](recovery/README.md) · 같은 JDK 8 | 두 번 모두 종료 0, 조립 기록과 기본 JAR **28/28** 일치 |

**음성 대조군 작업의 성공은 원본 빌드 성공이 아니다.** `original43`의 `passed`는 반드시 `false`다. [로그 판정기](../../tools/reactor43.py)가 두 실행 각각의 프로젝트 순서·상태와 `FieldChecks` 오류를 확인한다. 다른 실패·추가 누락은 물론, 예상하지 않은 MVC 성공도 조사 대상이다. `derived43`의 성공으로 원본 누락을 채우지 않는다.

## 고정 입력과 격리

1. 검토 리비전의 [릴리스 원장](../../artifacts/releases.csv)에서 태그별 커밋과 루트 POM SHA-256을 읽는다. 공식 태그를 가져온 뒤 커밋·파일별 Git 객체·실행 비트와 POM을 확인한다. Action은 커밋으로, Python은 3.12.16으로 고정한다. [도구 원장](../../artifacts/build-inputs.json)의 Maven 3.9.16은 SHA-512, Linux x64 Temurin은 SHA-256을 검사한 뒤에만 푼다.
2. 매 작업의 새 `seed` 트리와 빈 Maven 저장소에서 [공통 설정](../web-sample/settings.xml)을 사용해 온라인 `clean package`를 실행한다. 시험·Javadoc은 생략한다. 4.3.2 두 작업 모두 이 준비 단계는 **Git 원본**이므로 MVC 단독 실패를 먼저 확인한다. 플러그인·의존성 다운로드 실패를 같은 결과로 인정하지 않는다. 이때 만든 JAR은 비교하지 않는다.
3. [반복 빌드 실행기](../../tools/repeat_build.py)가 같은 커밋을 두 디렉터리에 새로 풀고 원장에 있는 캐시 JAR과 두 캐시 복사본의 초기 지문을 확인한다. `derived43`만 별도 저장소에 validation 0.9 소스와 대조용 센터 JAR, 컴파일 의존성 12개를 해시로 확인한다. 두 트리에서 **각각** 소스를 재컴파일한다. 센터 클래스나 앞서 생성한 조립 JAR을 재사용하지 않는다.
4. 홈·임시 경로·소스·Maven 저장소를 나누고 `-o -fae clean package`를 두 번 실행한다. UTC, `umask 022`, `project.build.outputTimestamp=2026-01-01T00:00:00Z`를 공통 적용한다. Maven 오프라인 모드는 네트워크 차단이 아니다. 호스트는 공유하며 러너 이미지와 온라인에서 받은 모든 플러그인의 버전·해시까지 고정한 것은 아니다. [네트워크 격리 실험](container/README.md)과 구분한다.

## 결과 확인

`repeat-{baseline51|original43|derived43}-{실행 ID}-{시도 번호}`에서 **`repeat.json` 한 파일**만 14일간 보관한다. `source.commit`, `seed.sha256`, `builds`, `expected`, `identical`, `different`, `missing`을 먼저 확인하고, `jars`의 좌표별 `left.sha256`과 `right.sha256`을 대조한다. 누락된 쪽은 `null`이다. 파생본의 클래스 경로별 상세 항목은 제외한다. 경로 구분자가 남거나 결과가 생성되지 않았으면 업로드하지 않는다. 원본·JAR·캐시·로그를 첨부하지 않는다. 비교 후 판정이 실패해도 안전한 영수증이 있으면 남긴다. 준비 단계에서 중단된 경우를 불일치 0건으로 세지 않는다.

**2026-12-29 KST 로컬 확인:** `mise x actionlint@1.7.12 -- actionlint .github/workflows/reproducibility.yml` 통과. [기존 로컬 반복 빌드](repeat.md)의 세 영수증과 두 4.3.2 작업의 로그 네 개로 판정 단계를 실행해 위 세 조건을 확인했다. 별도 복사본에서 해시 차이 집계, MVC 이외 좌표 누락, 경로 혼입을 각각 거부했다. **이 워크플로의 GitHub 실행 결과는 아니다.** 원본 재실행과 파생본 준비 명령은 [로컬 절차](repeat.md#로컬-실행)를 따른다.
