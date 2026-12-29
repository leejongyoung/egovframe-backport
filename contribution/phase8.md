# Phase 8 · 재빌드 결과와 기여 준비도

**비공개 검토용입니다.** 우선 검토할 기여는 [실행환경 #503의 소스 조회 안내](source-review.md)입니다. 관리 버전에서 공개 소스 JAR까지 찾는 방법을 설명할 수 있습니다. 그 소스로 센터의 배포본을 만들었다고 단정할 수는 없습니다. **외부 제출과 두 계열의 이식·배포는 보류합니다.** `egov.3`은 내부 검토 차수입니다.

## 직접 확인한 범위 · 2026-12-29 KST

### 빌드와 시험 결과

| 구분 | 결과 | 해석 |
| --- | --- | --- |
| [4.3.2 원본](../verification/runtime/line43.md) | JDK 8 · 30/31, Maven 종료 1 | MVC의 `RteFieldChecks` 컴파일만 실패했습니다. [0.9 모듈을 별도로 빌드](../artifacts/validation-inputs.md)해도 리소스 10개, Java·클래스 0개입니다. 센터 JAR을 쓴 별도 대조군의 30/30과 합치지 않습니다. |
| [5.1.0-Beta-2 원본](../verification/runtime/line51.md) | JDK 17 · 34/34 · XML 374개 | 기본 설정의 시험 3,104건 중 3,099건 통과, macOS에서 Windows 전용 5건 건너뜀, 실패·오류 0건입니다. |
| [격리한 설정 시험](../verification/runtime/line51.md#원본-pom에서-제외한-설정-시험-8건) | Cassandra 4/4 · Redis 4/4 | 기본 설정에서 빠진 4개 모듈 중 두 곳의 설정 시험만 별도 실행했습니다. MongoDB 두 모듈과 Cassandra·Redis 서버 저장소 연동은 확인하지 않았습니다. |
| [공통 검증](../verification/summary.md) | [Java 실행](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443739509)의 13/13 조합 · 영수증 2/2 | 병합 커밋 `5d7e178`의 산출물 16개를 다시 받아 집계했습니다. CI 요약과 바이트가 같고 Maven·Gradle 다섯 쌍이 일치했습니다. 이 작업 브랜치를 GitHub에서 시험했다는 뜻은 아닙니다. |
| [교차 OS](../verification/platform.md) | [별도 실행](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443783513)에서 Linux·Windows 4/4 · 108건 통과 | 같은 커밋의 공통 시험 27건씩입니다. **위 Windows 전용 원본 시험 5건을 실행한 것은 아닙니다.** |

[ZIP 비교](../artifacts/jar-comparison.md)에서 JDK 17과 Maven 3.9.12를 사용한 대조군 58쌍은 공통 항목 2,249개의 압축 데이터가 일치했지만 ZIP 기록 시각은 모두 달랐습니다. 전체 JAR 해시 일치는 0건입니다. [0.9 클래스 418개가 같은 공개 배포본](../artifacts/fieldchecks.md)도 확인했지만 같은 바이트만으로는 센터의 빌드 출처를 확정할 수 없습니다.

### 출처와 검토 범위

- [관리 모듈 명세](../artifacts/module-manifest.md)와 [라이선스 근거](../upstream/permissions.md)의 322개 좌표에서 POM·소스·기본 JAR 해시 966개가 모두 같았습니다. 세 파일의 리비전 선언까지 일치한 8건도 실제 센터 빌드 커밋을 입증한 것은 아닙니다. 나머지 314건은 선언 근거가 부족합니다.
- [Framework](../upstream/framework.md)·[Security](../upstream/security.md)·[Integration](../upstream/integration.md)에서 공개판과 센터판을 구분했습니다. 모듈 318개는 Apache-2.0을 직접 선언했고 4개는 부모 근거만 있습니다. 고지 자료에서 추가 확인이 필요한 320건을 라이선스 위반 건수로 해석하지 않습니다. **322개 모두 수동 검토 대상**입니다.
- [공급자 원문](../advisories/evidence.md) 38건은 기존 기록과 일치했습니다. [4.3.2의 31건](../reviews/line43.md)과 [Beta-2의 38건](../reviews/line51.md)을 대기열과 대조했고, 80개 모듈 참조가 각각 해당 계열의 BOM 행을 가리킵니다. [센터 공지 97행과 FAQ 75행](../history/reconciliation.md)은 별도 이력입니다. 한쪽에만 있는 항목을 새 조치로 세지 않습니다.

### 게시판과 서버 DB

동일한 루프백 주소에서 **다른 JVM과 임시 배포 폴더**를 사용해 순서대로 실행했습니다. [Chrome 화면 보고서](../verification/web-sample/report.md) 다섯 개의 PNG 25장을 SHA-256으로 대조했고, 데스크톱 1,280px과 모바일 폭 390px에서 단계 이동·이미지 로딩·DB 표시를 확인했습니다.

| 조합 | Chrome과 서버에서 따로 확인한 결과 |
| --- | --- |
| [4.3.2 파생본 · Tomcat 9](../verification/web-sample/tomcat9.md) | 기준 WAR와 Servlet API 두 종을 제외한 WAR 모두 마지막 쪽 ID 4개와 세션별 언어 분리, 필수 입력 경고·재설정·목록 복귀·한글 검색 및 CRUD 통과 |
| [5.1 개발본 · Tomcat 10.1](../verification/web-sample/tomcat10.md) | 첫 10행, CSS·JS 바이트와 형식, ID 검색과 언어 분리, [수정 취소·재설정·한글 검색 및 CRUD](../verification/web-sample/journeys.md) 통과 |
| [5.1 개발본 · PostgreSQL](../verification/database/postgresql/README.md) | Chrome의 글 `SAMPLE-00002`와 같은 ID로 등록·수정·삭제 이력 확인, 초기 글만 유지, 다음 채번 12 |
| [5.1 개발본 · MariaDB](../verification/database/mariadb/README.md) | Chrome의 글 `SAMPLE-00115`와 같은 ID로 등록·수정·삭제 이력 확인, 초기 글만 유지, 다음 채번 125 |

서버 DB 두 곳 모두 같은 5.1 개발본 WAR의 복사본에서 데이터 소스 설정과 JDBC 드라이버만 교체했습니다. SQL 변경 이력이 없으면 두 실행기 모두 종료 코드 1이었습니다. 별도 [직접 JDBC 시험](../verification/database/README.md)은 두 실행환경과 두 서버에서 총 12건을 통과했습니다. [기동·RSS·요청 시간](../verification/web-sample/timings.md)은 4.3.2의 Servlet API 제외 전후를 비교한 단일 환경 관측입니다.

### 기여 경로

- [#497](review-497.md)의 복구 시험 36건은 포크의 9개 조합 모두에서 통과했지만 전체 성공은 6/9였습니다. [#508](review-508.md) 동시 적용 시 Windows 세 조합이 성공한 결과와 섞지 않습니다. 포크의 macOS 작업 16건(패키징 14건·시험 2건)은 러너 배정 전에 취소됐고, Ubuntu에서 빈 캐시로 복구되는지는 미확인입니다. 공식 PR의 HEAD 검사는 두 건 모두 확인되지 않았습니다.
- [#503](source-review.md)은 소스 조회 방법과 빌드 커밋을 분리해 안내합니다. 센터 Maven 네 파일을 다시 받아 보관본 해시와 대조했고, [README 적용 시험](readme-change.md)에서 공식 `main`의 `89b47b26` 기준 README만 7줄 추가됐습니다. 나머지 1,654개 파일과 모든 모드가 같았습니다. [센터 문의](packet.md)와 같은 질문은 한 곳에서만 다룹니다.
- [#505](boot-review.md)는 [Boot 3.5 유지 또는 전환](../reviews/boot.md)에 대한 별도 지원 정책 질문입니다. [일정 갱신안](../compatibility/calendar-update.md)의 4개 제품 20개 계열은 원장과 같았으며, 센터의 Boot 4.x 지원을 의미하지 않습니다. 두 이슈 모두 조회 당시 공개 댓글이 없었습니다.

### 운영 증거와 승인 상태

[Actions 조회 결과](../verification/actions.md)에서 필수 작업 14개가 같은 커밋의 각 실행 시도에서 모두 성공했습니다. 작업 수와 시험 수는 다른 지표입니다. Java 검증의 [빌드 영수증](../sbom/receipts.md)과 [실행 간 비교](../compatibility/dependency-review.md)는 실제 시험에 쓰인 의존성만 다룹니다. GitHub 실행 한 건과 별도 로컬 실행 두 건을 대조한 결과 4.3.2의 23개와 Beta-2의 25개는 각 계열 안에서 PURL·버전·SHA-256이 일치했습니다. 이 중 센터판은 각각 17개와 19개입니다. 의존성을 바꾼 뒤에도 호환된다는 뜻은 아닙니다.

[주간 예약](../verification/health.md) 4개는 모두 활성 상태입니다. 최근 두 주의 예약 8건은 모두 등록 전이어서 점검 명령이 종료 코드 1(대상 없음)을 반환했습니다. 첫 점검 대상은 2027-01-04 월요일입니다. 그날 13:17 KST 점검에서 네 실행과 누락·실패 알림 경로를 확인해야 합니다.

[내부 후보](candidate.md)의 엄격 검사는 두 계열 모두 보류입니다. 원본에서 다시 빌드한 JAR 중 센터 배포 파일과 해시가 같은 것은 4.3.2가 27개 중 0개, Beta-2가 31개 중 0개였습니다. 4.3.2의 MVC 한 건은 비교할 파일이 없습니다. 공개 권고 **독립 승인 0/69**, 관리 모듈 전체 **권리 검토 충족 0/322**, 제출 문안 **동의 0/7**입니다. 검증 성공이나 해시 일치가 이 세 결정을 대신하지 않습니다.
## 어떤 근거가 더 필요한가

| 판단 대상 | 다음 확인 사항 |
| --- | --- |
| [4.3.2 · Java 8 · javax](../verification/runtime/line43.md) | [validation 0.9 조립 입력](../artifacts/validation-inputs.md)과 [FieldChecks 출처](../artifacts/fieldchecks.md)를 확인합니다. 센터 JAR 대체나 별도 조립 실험과 Git 원본 그대로의 MVC 빌드를 구분합니다. |
| [5.1.0-Beta-2 · Java 17 · jakarta](../verification/runtime/line51.md) | 패키징과 실제 단위시험의 실패·제외 범위를 따로 봅니다. Maven 버전 `5.1.0`이 아니라 태그의 커밋을 기준으로 [클래스·리소스·ZIP과 전체 해시](../artifacts/jar-comparison.md)를 대조합니다. |
| [센터 자체 빌드](../artifacts/module-manifest.md) | 실행환경 태그와 [Framework](../upstream/framework.md)·[Security](../upstream/security.md)·[Integration](../upstream/integration.md)의 수정 원본은 다릅니다. 모듈별 기준 커밋, 변경 순서, 빌드 입력·명령과 배포 해시를 연결하고 [파일별 수정·재배포 조건 및 고지](../upstream/permissions.md)를 확인합니다. |
| [공개 권고 검토](../reviews/README.md) | [센터 조치 이력](../history/reconciliation.md)과 [공급자 자료](../advisories/evidence.md)를 구분합니다. [4.3.2](../reviews/line43.md)와 [Beta-2](../reviews/line51.md)의 사용 조건을 각각 검토하고 해당 근거에 대한 독립 승인을 확인합니다. 정상 기능 시험이나 지원 일정만으로 조치를 판정하지 않습니다. |
| [내부 후보](candidate.md) | [의존성 변경 전후](../compatibility/dependency-review.md)와 [실제 산출물·SBOM 영수증](../sbom/receipts.md)을 연결합니다. 검증용 SBOM은 배포 명세가 아닙니다. 권리 확인 뒤에도 [이식 차이·회귀 근거와 별도 검토](../CONTRIBUTING.md#향후-패치와-배포-준비-조건)가 필요합니다. |

## 기여 경로별로 결정하기

- **#503 또는 [센터 문의](packet.md):** 최신 답변부터 확인합니다. 이미 해결된 질문은 제외하고 같은 질문은 한 곳에만 제안합니다. [README 개선안](readme-change.md)은 논의 후 대상 브랜치를 확정하고 패치와 PR 문안을 따로 검토합니다.
- **[#505](boot-review.md):** [Boot 유지·전환 조건](../reviews/boot.md)을 별도로 묻습니다. [OSS·상용 지원 일정](../compatibility/support.md)은 센터의 지원 약속이 아닙니다.
- **기존 [#497](review-497.md)·[#508](review-508.md):** 제출 커밋과 후속 포크의 변경을 구분합니다. 해당 HEAD의 검토 요청과 CI에서 확인한 내용만 후속 대응에 사용합니다.
- **제출 전:** [문서별 내부 동의](reviews.md)와 [최종 승인](approval.md)은 별개입니다. 수신처·공개 범위·최종 문안과 첨부의 해시를 확정하고 변경·철회 시 다시 검토합니다. 내부 인계서, 검토용 ZIP, 원본 로그와 바이너리는 첨부하지 않습니다.

## 현재 자료로 인계서 만들기

저장소 루트에서 Python 3.12로 실행합니다. 아래는 보관한 로컬 입력의 예입니다. [Java 검증](../verification/summary.md) 한 실행, [교차 OS 영수증](../verification/platform.md) 한 시도, [관리 모듈 캐시](../upstream/permissions.md), [원본 재빌드 대조표](../artifacts/rebuild-report.md)를 각각 지정합니다. 빌드·시험을 다시 실행하거나 원격 상태를 조회하지 않습니다.

```sh
python3 -m tools.phase8_report \
  --input build/verification/run-yp_e9vyw \
  --repository build/phase3/maven --rebuild build/phase8/12/original.json \
  --output build/phase8/report.md
```

- **지정 실행:** 저장된 `summary.md` 대신 JUnit XML·검증 SBOM·빌드 영수증과 Maven·Gradle 시험 JAR을 대조합니다. [비공개 Actions의 `5d7e178a` 검증](../verification/actions.md)과 비교하려면 `--input`을 `build/phase8/31/hosted-52443739509`로, `--output`을 별도 파일로 바꿉니다. 디렉터리 이름은 출처 증명이 아닙니다. 두 실행의 누락을 서로 채우거나 건수를 합산하지 않습니다.
- **교차 OS:** [보관본](../verification/platform-results.json)의 실행·시도·커밋과 시험 입력을 대조합니다. `--platform`은 선택 사항으로, 주면 현재 Linux·Windows·macOS의 여섯 JSON을 다시 집계하고 보관본과 내용도 비교합니다. 일치해도 로컬 파일의 출처를 증명하거나 해당 커밋 이후 변경을 시험한 것은 아닙니다. 위 Phase 8 실측은 두 운영체제의 당시 결과이며, 현재 검증에 누락된 macOS 자료를 대신하지 않습니다. 해시는 변경 감지용이지 서명이 아닙니다.
- **현재 검토 상태:** [잠금 원장](../artifacts/evidence-lock.json)과 별도로 인계서 생성 시점의 권고 결정·검토 이력과 초안별 해시·마지막 결정을 읽습니다. 실행 당시의 승인 상태를 복원하지 않습니다. `--repository`, 실제 권리 검토 기록이 있을 때의 `--reviews`, `--rebuild`는 [내부 후보 검토](candidate.md)와 같은 입력입니다. 생략한 근거를 통과로 간주하지 않습니다.
- **별도 확인:** [실제 웹 요청](../verification/web-sample/journeys.md)·[서버 DB](../verification/database/README.md)·[성능 측정](../verification/web-sample/timings.md)·[주간 예약 실행](../verification/health.md)은 인계서의 Java 시험 집계에 포함하지 않습니다.

출력은 입력 밖의 저장소 `build/` 아래 `.md`로 지정합니다. 종료 코드 `0`은 지정 실행과 교차 OS 대조 통과, `1`은 미통과 내역을 포함한 인계서 생성, `2`는 인수·원장·보관본·입출력 오류입니다. `2`이면 기존 파일을 새 결과로 쓰지 않습니다. **`0`도 내부 후보 검토 완료나 외부 승인과는 무관합니다.** 후보 보류를 종료 코드로 확인하려면 같은 근거로 `tools.candidate --strict`를 사용합니다.
