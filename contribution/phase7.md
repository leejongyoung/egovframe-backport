# Phase 7 종합 기술보고서와 기여 준비도

**2026-12-29 · 비공개 검토용.** 지금 검토할 수 있는 기여는 **소스 조회 안내와 공급자에게 남은 질문**입니다. 두 계열 모두 센터 수정본과 빌드 입력의 연결, 수정·재배포 조건이 확인되지 않았습니다. 실제 이식 패치나 배포 후보를 승인할 근거는 없습니다. 이 보고서는 [센터 검토용 초안](packet.md)이 아니며 외부로 전달하지 않습니다.

## 실측 결과 · 2026-12-29 KST

### 소스에서 어디까지 재현했나

| 조건 | 관측 결과 | 의미 |
| --- | --- | --- |
| [4.3.2 원본](../verification/runtime/line43.md) | 프로젝트 30/31 성공. MVC만 컴파일 실패 | Git의 validation 0.9는 Java·클래스 각각 0개. 센터는 [소스 314개, 클래스 418개](../artifacts/validation-inputs.md) |
| [4.3.2 대조군](../artifacts/fieldchecks.md) | validation을 센터 파일로 대체하면 30/30 성공. MVC 정상 시험 4/4 | 해당 의존성으로 실패를 분리했습니다. 누락된 소스의 빌드 방법은 미확인입니다. |
| [5.1.0 Beta-2](../verification/runtime/line51.md) | 프로젝트 34/34 성공, 별도 MVC 정상 시험 4/4 | 전체 단위시험을 생략한 패키징·검증입니다. 5.1 정식판의 결과가 아닙니다. |
| [네트워크 없는 Linux arm64](../verification/runtime/container/README.md) | 세 빌드가 호스트와 동일한 성공 수·실패 원인을 보였습니다. | 미리 준비한 전용 캐시로 인터넷 연결 없이 재실행했습니다. |
| [소스 JAR](../artifacts/source-comparison.md) | 대상 59개 중 57개를 확보해 53개가 Git과 전부 일치 | 4.3.2 validation과 XSD가 다른 세 모듈을 분리했습니다. 메타데이터 전용 두 모듈은 소스 자료가 없습니다. |
| [도구 조합을 맞춘 JAR](../artifacts/jar-comparison.md) | 4.3.2 대조군의 클래스 489개와 5.1의 661개가 모두 일치. **전체 파일 해시는 0/58** | 4.3.2의 차이는 XSD 9개에도 남습니다. 두 계열 모두 ZIP 시각·속성 차이가 있습니다. [자동 대조표](../artifacts/rebuild-report.md)는 같은 조건끼리 읽습니다. |

### 실제로 실행한 범위

- [공통·연동 검증](../verification/summary.md) 13/13 조합, 41개 시험 클래스 실행, 211건 통과. 누락·오류·건너뜀 없이 SBOM 영수증 2/2와 Maven·Gradle 클래스 경로 5쌍이 일치했습니다.
- [DB](../verification/database/README.md) 4종 × 두 계열 × 한글 CRUD·중복키 롤백·커밋 가시성 = 24/24. 메모리 DB 12건은 위 211건에 포함되며 PostgreSQL·MariaDB 12건은 별도입니다. 운영 DB나 상시 서비스를 사용하지 않았습니다.
- [Chrome](../verification/web-sample/board43.md)에서 4.3.2 기준본·[Servlet API 두 JAR을 제외한 실험본](../verification/web-sample/servlet.md)·5.1.0 개발본이 모두 등록·조회·수정·재조회·삭제를 통과했습니다. 로컬 화면 15장의 SHA-256을 대조했습니다. [목록 응답 비교](../verification/web-sample/timings.md)는 성능 우열의 근거가 아닙니다.
- [비공개 Actions 실행](../verification/web-sample/hosted.md)은 기존 `main` 커밋 `bd7b8c6`의 5.1 수동 검증입니다. 원본 시험 39/39와 CRUD, 5개 화면을 확인했습니다. 새 분기 선택기나 주간 예약 실행의 성공으로 치지 않습니다.
- [JDK 배포판](../verification/vendors.md) 4조합에서 각각 같은 27개 시험을 통과했습니다. 병합 전 로컬에서는 Linux 두 계열만 확인했습니다. 병합 후 [같은 실행의 Windows·Linux 결과](https://github.com/leejongyoung/egovframe-backport/actions/runs/52443783513)로 네 조합 모두 통과한 것을 확인했습니다. [대조 절차](../verification/platform.md)는 로컬 관측과 구분합니다.
- [WAR 영수증](../sbom/trace.md) 세 건의 SHA-256이 브라우저 시험의 WAR 기록과 각각 일치했습니다. 제거한 두 라이브러리는 관리 목록에도 검증 클래스 경로에도 없어 두 목록만으로는 변경을 확인할 수 없습니다.
- [주간 점검](../verification/health.md) 대상 네 작업이 모두 12월 29일에 등록됐습니다. 12월 28일은 등록 전입니다. 첫 예약 실행과 알림 수신은 **2027-01-04** 이후 별도로 확인합니다.

### 내부 검토와 외부 승인

[공급자 자료](../advisories/evidence.md)에서 기존 권고 38건을 모두 확인했고 비교 항목은 원장과 같았습니다. 69개 검토 단위의 원본 계열 수정판 표기는 모두 Enterprise입니다. [지원 일정](../compatibility/support.md)과 센터의 지원 범위를 구분해야 합니다. 관리 좌표 322개의 POM·기본 JAR·소스 JAR은 모두 원장과 일치했지만 **재배포 승인 근거는 0/322**입니다. [내부 후보 검토](candidate.md)와 권리 점검의 엄격 모드는 모두 종료 코드 1로 보류했습니다.

[README 적용 시험](readme-change.md)은 한 파일에 7줄을 추가했고, 나머지 1,654개 파일과 모든 파일 모드는 같았습니다. [문의문과 기술보고서](packet.md)는 링크 7개와 PDF 목적지 28개를 대조했습니다. 이는 내부 검토 결과로, 공식 PR 제출·센터 문의·댓글 게시·배포는 수행하지 않았습니다.

## 다음 판단에 필요한 근거

| 대상 | 내부에서 사용할 근거 | 다음 판단에 필요한 것 |
| --- | --- | --- |
| [4.3.2](https://github.com/eGovFramework/egovframe-runtime/tree/v4.3.2-Final) · Java 8 · `javax` | [Git 원본 빌드](../verification/runtime/line43.md)와 센터의 `spring-modules-validation:0.9`를 넣은 대조군을 구분합니다. | [FieldChecks 차이](../artifacts/fieldchecks.md)를 해소할 생성·조립 입력과 명령을 확보하고 대체 없이 MVC까지 다시 대조합니다. 대조군 성공으로 원본 실패를 지우지 않습니다. |
| [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/v5.1.0-Beta-2) · Java 17 · `jakarta` | [태그 빌드](../verification/runtime/line51.md)와 [JAR 비교](../artifacts/jar-comparison.md)에서 클래스·리소스·메타데이터와 파일 전체를 나눕니다. | Maven 버전 `5.1.0`은 정식 출시 근거가 아닙니다. 센터의 생성 입력·도구·패키징 설정과 결과 해시를 대조합니다. 클래스 일치만으로 같은 배포본이라고 하지 않습니다. |
| 양쪽의 Spring 자체 빌드 | [공급자 확인표](supplier.md)에서 각 모듈의 기준 커밋 → 센터 수정 순서 → 실제 빌드 입력 → 배포 해시를 잇습니다. 실행환경 Git 태그와 Spring 포크의 소스는 다릅니다. | [파일별 권리 검토](../upstream/permissions.md)에서 수정 주체, 허용 범위, 변경 표시·LICENSE·NOTICE·제3자 조건과 담당자 결정을 확인합니다. 소스 JAR을 받거나 POM 선언을 확인한 것만으로 넘어가지 않습니다. |

**숫자의 분모가 다릅니다.** [실행환경 비교 대상](../artifacts/build-environment.md)과 [네 태그의 관리 모듈](../upstream/permissions.md), [검증용 클래스패스](../verification/parity.md), [실제 WAR](../sbom/trace.md)를 합산하지 않습니다. 정상 기능 시험은 사용한 조합에 한정합니다. 수정 반영, 운영 호환성 또는 공식 지원은 [공급자 근거](../advisories/evidence.md)와 [지원 일정](../compatibility/support.md)에서 별도로 확인합니다.

## 기여 경로별 결정

- **기존 PR은 후속 확인만 합니다.** [#497](review-497.md)의 제출 커밋과 추가 변경이 있는 포크 결과를 구분합니다. [#508](review-508.md)의 공식 검사 부재와 포크에서 완료되지 않은 macOS 패키징을 통과로 세지 않습니다. [공식 저장소 상태](../upstream/runtime.md)와 해당 HEAD의 검토 요청·작업 결과가 바뀌면 그 커밋부터 다시 확인합니다.
- **첫 문서 기여는 [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 조회 안내입니다.** [한 좌표의 근거](source-review.md)로 관리 버전에서 소스 JAR까지 찾는 방법만 검토합니다. [센터 문의](proposal.md)와 같은 질문은 한 채널만 선택하며 이미 해결됐으면 중단합니다. [README 패치](readme-change.md)는 논의 후 [대상 브랜치·기여 권한·시험 조건](upstream.md)이 정해져야 PR을 검토합니다. 시험 적용은 제출이 아닙니다.
- **[#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)는 별도입니다.** [Boot 검토](boot-review.md)에서 Boot 3.5.x 유지 시 지침과 전환 시 지원 조합을 구분합니다. 상용 지원 일정을 센터의 조치 약속으로 사용하지 않습니다.
- **신규 문안은 외부 제출 보류입니다.** [내부 결정 이력](document-reviews.csv)상 7건 모두 `pending`입니다. 선택한 원문별 [내부 동의](reviews.md) 뒤에도 수신처 한 곳·실제 최종 문안과 첨부의 해시·공개 범위에 대한 [별도 최종 승인](approval.md)이 필요합니다. 변경·철회 시 다시 검토합니다. 내부 ZIP·실행 로그·바이너리는 첨부하지 않습니다.
- **이식과 릴리스는 보류입니다.** [핵심 공개 권고 38건](../reviews/coverage.md)을 계열별로 나누면 4.3.2는 31건, Beta-2는 38건입니다. [결정 원장](../reviews/decisions.csv)에 완료 기록이 없어 69건 모두 대기입니다. 담당자는 해당 계열의 사용 조건과 공개 근거를, 별도 검토자는 원문과 판단을 대조합니다. `reviewed`는 문서 검토 완료일 뿐입니다. 소스·권리 확인 후에도 [변경 전후 회귀 근거와 독립 검토](../CONTRIBUTING.md), 후보별 해시·SBOM, 실제 채택과 배포 결정이 별도로 필요합니다.

## 현재 자료로 인계서 만들기

저장소 루트에서 Python 3.12로 실행합니다. `RUN`은 [검증 실행](../verification/summary.md) 한 건의 디렉터리입니다. 아래 예시를 보관한 실행 경로로 바꿉니다. 네트워크 요청이나 빌드·시험 재실행, 원장 변경은 없습니다.

```sh
RUN=build/verification/run-yp_e9vyw
python3 -m tools.phase7_report --input "$RUN" --output build/phase7/report.md
python3 -m tools.review_coverage --output build/phase7/coverage.csv
python3 -m tools.document_reviews check
python3 -m tools.candidate --input "$RUN" --output build/phase7/candidate.md --strict
```

- **`report.md`**는 저장된 `summary.md` 대신 JUnit XML·검증 SBOM·영수증을 읽고, **생성 시점**의 권고별 결정과 각 문서의 현재 SHA-256·마지막 결정을 함께 표시합니다. 실행 당시의 승인 이력을 복원하지 않습니다. 원문 변경 시 이전 동의를 적용하지 않으며 검토자·사유는 싣지 않습니다. 웹·외부 DB·격리 빌드 등 별도 실험과 원격 제출 여부는 자동 집계하지 않습니다.
- **인계서 명령 종료 코드:** `0`은 지정 실행의 검증 통과와 인계서 생성, `1`은 시험·영수증 등 미통과로 원인을 담은 인계서 생성, `2`는 입력 경로·원장 대조·출력 등의 오류입니다. `2`이면 기존 파일을 새 결과로 쓰지 않습니다. 출력은 입력 디렉터리 밖의 저장소 `build/` 아래 `.md`로 지정합니다.
- **검토 결과는 따로 읽습니다.** `coverage.csv`에서 계열별 미확인 항목을 찾고, [권리 점검](../upstream/permissions.md)에는 별도 캐시와 담당자 근거를 사용합니다. 마지막 [내부 후보 검토](../tools/candidate.py)는 `--strict`에서 보류 항목이 있으면 검토서를 남기고 `1`로 끝납니다. 인계서의 `0`과 모순되지 않습니다. 어느 명령도 제출·배포를 승인하지 않습니다.
