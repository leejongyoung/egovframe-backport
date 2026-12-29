# egovframe-backport

전자정부 표준프레임워크의 **공식 보안 조치 이력**과 **다음 차수에 검토할 공개 권고**를 실행환경별로 대조하는 비공개 기여 저장소입니다.

> `egov.3`는 이 저장소의 검토 차수입니다. 센터가 발표한 버전이나 배포 일정이 아닙니다. 여기에는 Spring 패치 원본이나 배포 바이너리가 없습니다.

[공식 이력](history/README.md) · [검토 목록](advisories/README.md) · [호환성 기준](compatibility/README.md) · [기여 절차](CONTRIBUTING.md)

[통합 업무 포털 실행](verification/transition/portal/README.md) · [Phase 14 · 영속 DB 전환과 복귀](contribution/phase14.md) · [Phase 13 · 최초 통합](contribution/phase13.md)

같은 신청·승인 업무를 공개 Boot 3.5.16과 4.1.4에서 비교한다. 네 시험 스타터를 함께 넣되 인증은 Security가 담당하고, Access는 같은 DB를 읽는 서비스로 연결한다. 로컬 예제의 성공은 기존 BOM을 바꾸기만 하면 호환된다는 뜻도, 센터 배포 승인을 받았다는 뜻도 아니다.

## 무엇을 확인할 수 있나요?

| 질문 | 자료 | 읽는 기준 |
|---|---|---|
| 센터가 이미 조치했다고 공지한 항목인가? | [공식 조치 이력](history/official.csv) | 실행환경과 CVE를 함께 조회합니다. Jackson 버전 변경은 백포팅과 구분합니다. |
| 이번 차수에 어떤 권고를 검토할까? | [신규 공개 권고](advisories/egov.3.csv) | 2026-11-17 공지 이후 11-19·12-17에 공개된 Spring 권고 148건입니다. 범위 밖인 항목도 제외 근거와 함께 보존합니다. |
| 이전 권고가 다른 계열에서만 조치됐나? | [이전 권고 재검토](advisories/prior.csv) | 별도로 선별한 28건입니다. 공식 목록에 없다는 이유만으로 미조치로 판정하지 않습니다. |
| 어떤 버전과 모듈을 비교했나? | [실행환경 기준](compatibility/runtime.csv) · [BOM 모듈](compatibility/bom.csv) | 릴리스 태그의 관리 버전과 실제 애플리케이션에 포함된 라이브러리는 다를 수 있습니다. |

## Phase 16 · 이행판이 멈춰도 승인한 업무를 이어갈 수 있나?

[공유 DB 전환 시험](verification/transition/portal/README.md#공유-db에서-이행판만-멈춘-경우)은 실제 WAR 두 개를 동시에 실행한다. 기준판에서 신청하고 이행판에서 승인한 뒤 **이행판 JVM만 강제 종료**한다. 기준판에서 다시 로그인해 승인, 감사 이력, 첨부와 새 신청을 확인한다. DB를 이전 시점으로 돌리지 않는다는 점이 [백업 복원 시험](verification/transition/portal/README.md#전환-중-쓰기를-중지하고-원본으로-복귀하기)과 다르다.

[후보 검토서](contribution/candidate.md)와 [현황판](contribution/candidate-board.md)은 같은 두 WAR에서 나온 결과만 받는다. [공급자 기록](contribution/supplier.md), [재배포 권리](upstream/rights.md), [독립 승인](contribution/approval.md)은 업무 시험으로 대신할 수 없다. `egov.3`는 **배포 보류**다.

## Phase 15 · 원본 재현과 쓰기 중지 후 복귀

[이전 단계에서 정한 네 가지 조건](contribution/phase14.md#60--phase-15에서-보류를-다시-판단할-순서)을 따로 확인한다. **4.3.2·5.1.0-Beta-2·`egov.3` 모두 배포 보류**다. 번호는 작업 범위이지 시험 통과 수가 아니다.

| 범위 | 확인할 내용 | 근거와 한계 |
| --- | --- | --- |
| 01–16 | 어떤 원본을 다시 빌드해야 하는가? | [공식 게시 파일](artifacts/changes.md) 11개가 보관본과 일치했다. [소스 JAR](artifacts/source-comparison.md) 31개 중 24개는 Beta-2에만, 7개는 두 Beta에 모두 일치한다. 게시 시각·실제 커밋·조립 명령은 [공급자 기록](contribution/supplier.md)이 필요하다. |
| 17–32 | 실제 대상 OS에서 어떤 시험을 실행했는가? | [사례별 근거](verification/runtime/native/cases.md)와 [프로젝트 단위 결과](verification/runtime/native/comparison.md)를 구분한다. Linux나 Apple Silicon 결과로 Windows·Intel macOS의 누락을 채우지 않는다. |
| 33–48 | 복원할 때 백업 뒤 확정한 업무를 잃지 않는가? | [쓰기 중지 방식](verification/transition/portal/README.md#전환-중-쓰기를-중지하고-원본으로-복귀하기)은 복귀 전까지 변경을 받지 않는다. 중지 중 요청을 자동으로 재처리하지 않는다. [기존 방식](contribution/phase14.md)은 백업 이후 이행판의 승인이 사라지는 대조군이다. |
| 49–64 | 같은 파일로 배포 여부를 판단했는가? | [권리](upstream/permissions.md), [명세](sbom/portal.md), [서명 여부](artifacts/portal-observation.md)를 분리한다. [검토서](contribution/candidate.md)와 [현황판](contribution/candidate-board.md)의 통합 시험은 [외부 전달 동의](contribution/approval.md)나 공식 배포 승인이 아니다. |

[Validation 조립물](artifacts/reproduction43.md)은 센터 리소스 10개가 같아도 클래스는 418개 중 209개만 일치한다. [MVC의 남은 차이](artifacts/mvc-delta.md)와 [포장 시각](artifacts/reproduction51.md)을 따로 대조한다. 조립이나 ZIP 표준화로 일치한 파일을 원본 재현으로 집계하지 않는다.

## Phase 12 · 실제 스타터로 검증한 전환 범위

[결과와 다음 결정](contribution/phase12.md) · [실제 스타터 실행](verification/transition/starters/README.md) · [로컬 CI](verification/local-ci.md) · [검증 비용](verification/ci-costs.md)

Beta-2 스타터를 공개 Boot 3.5.16에서 실행한 뒤, 4.1.4에서 소스를 그대로 컴파일하는 경우와 API를 옮겨 다시 시험한 경우를 구분한다. 이행 후 성공은 기존 계열의 무수정 호환이나 `egov.3` 배포 승인이 아니다. [후보 현황판](contribution/candidate-board.md)은 이 차이를 기존 실행환경의 복원 결과와 나란히 보여 준다.

## Phase 11 · 기존 계열 유지와 공개판 전환 비교

[종합 판단과 후속 조건](contribution/phase11.md) · [후보 진입 판정](contribution/candidate.md) · [후보 현황판](contribution/candidate-board.md)

**원본 실행환경, 시험만 수정한 대조군, 새 공개판으로 작성한 예제 앱은 서로 대체하지 않습니다.** 기능이 동작해도 센터 배포물과 바이트가 같거나 기존 제품을 그대로 이전할 수 있다는 뜻은 아닙니다.

| 확인할 내용 | 근거와 재현 방법 |
| --- | --- |
| 01–08 · 원본과 다른 클래스·시험은 무엇인가? | [Ant 재구성](verification/runtime/validation/README.md) · [클래스 차이](verification/runtime/validation/options.md) · [세 입력을 하나씩 바꾼 결과](verification/runtime/controls/factors.md) · [서비스 반복 검증](verification/runtime/services/README.md) |
| 09–16 · OS별 미실행 및 서비스 연동 상태는? | [시험 전용 대조군](verification/runtime/native/README.md) · [Windows 조건부 시험](verification/runtime/windows/line43.md) · [Beta-2 도달 범위](verification/runtime/beta-coverage.md) |
| 17–32 · 기존 계열을 유지하거나 공개판으로 전환할 수 있는가? | [검토 경로](reviews/coverage.md) · [네임스페이스](compatibility/servlet-migration.md) · [소비자 실행](verification/transition/README.md) |
| 33–40 · 결과물과 출처를 어떻게 대조하는가? | [4.3.2](artifacts/reproduction43.md) · [Beta-2](artifacts/reproduction51.md) · [의존성 그래프](verification/gradle/trees.md) · [SBOM](sbom/pair.md) · [출처 증명](artifacts/attestation.md) |
| 41–48 · 센터에 확인할 사항과 남은 결정은? | [기술 근거 요청](contribution/supplier.md) · [권리·고지 요청](contribution/rights-request.md) · [외부 제출 전 확인](contribution/approval.md) |

## Phase 10 · 원본 시험과 서비스 연동 대조

[종합 판단과 다음 기여](contribution/phase10.md) · [후보 현황판](contribution/candidate-board.md) · [외부 전달 전 확인](contribution/approval.md)

**원본 태그, validation만 복원한 사본, 시험 설정까지 바꾼 사본을 따로 판정합니다.** 서버를 연결해 통과하더라도 원본 빌드 상태나 독립 검토·재배포 승인은 바뀌지 않습니다.

| 확인할 내용 | 근거와 재현 방법 |
| --- | --- |
| 01–08 · 4.3.2에서 어떤 시험이 다시 실행됐나? | [validation 빌드 근거](verification/runtime/validation/README.md) · [컴파일 옵션](verification/runtime/validation/options.md) · [시험 입력과 결과](verification/runtime/tests43.md) · [Excel](verification/runtime/excel.md) |
| 09–16 · 실제 서버에서 어떤 동작을 검증했나? | [격리한 서비스 실행](verification/runtime/services/README.md) · [PostgreSQL](verification/database/postgresql/README.md) · [MariaDB](verification/database/mariadb/README.md) · [R2DBC](verification/services/r2dbc/README.md) |
| 17–24 · 두 계열의 유지보수 범위가 어떻게 다른가? | [검토 단위별 근거](reviews/coverage.md) · [업데이트 호환성](compatibility/upgrade.md) |
| 25–32 · 원본과 같은 산출물인가? | [JAR 차이](artifacts/jar-delta.md) · [Gradle](verification/gradle/README.md) · [Maven](verification/maven/README.md) · [JDK](verification/jdk-vendors.md) · [라이선스](upstream/permissions.md) · [고지](upstream/notice-audit.md) · [SBOM](sbom/pair.md) · [출처와 서명](artifacts/attestation.md) |
| 33–44 · 공식 기여 전에 무엇을 확인해야 하나? | [#497](contribution/review-497.md) · [#508](contribution/review-508.md) · [소스 조회](contribution/source-review.md) · [Boot 정책](contribution/boot-review.md) · [README 제안](contribution/readme-change.md) · [센터 문의](contribution/supplier.md) · [3개 운영체제 원본 시험](verification/runtime/native/README.md) |

## Phase 9 · 원본 복원과 독립 검증

[종합 판단](contribution/phase9.md) · [후보 검토](contribution/candidate.md) · [제출 전 확인](contribution/approval.md)

**4.3.2 원본은 여전히 MVC에서 컴파일에 실패합니다.** 별도 트리에서 validation을 재컴파일하면 31개 프로젝트가 모두 패키징되고 MVC 53건이 통과합니다. 전체 시험 통과나 센터 배포본 재현을 의미하지 않습니다.

| 확인할 내용 | 근거와 재현 방법 |
| --- | --- |
| 01–06 · 무엇을 복원했고 어떤 시험이 남았나? | [소스 출처](artifacts/validation-sources.md) · [조립과 전체 빌드](verification/runtime/recovery/README.md) · [4.3.2 실패 분류](verification/runtime/tests43.md) · [Beta-2 Windows 전용 시험](verification/runtime/windows/README.md) |
| 07–12 · 환경을 바꿔도 같은 JAR인가? | [시각](artifacts/jar-times.md) · [ZIP 권한](artifacts/jar-modes.md) · [JDK와 Maven](artifacts/build-matrix.md) · [Manifest](artifacts/manifest-build.md) · [반복 빌드와 플랫폼 간 대조](verification/runtime/repeat.md) · [격리 컨테이너](verification/runtime/container/README.md) |
| 13–18 · 어디서 왔으며 재배포할 수 있나? | [Framework](upstream/framework.md) · [Security](upstream/security.md) · [Integration](upstream/integration.md) · [라이선스](upstream/permissions.md) · [고지·저작권](upstream/notice-audit.md) · [CycloneDX와 SPDX](sbom/spdx.md) |
| 19–26 · 실제 서비스에서 확인한 범위는? | [PostgreSQL](verification/database/postgresql/README.md) · [MariaDB](verification/database/mariadb/README.md) · [MongoDB](verification/services/mongodb/README.md) · [Redis](verification/services/redis/README.md) · [Cassandra](verification/services/cassandra/README.md) · [R2DBC](verification/services/r2dbc/run.sh) · [Tomcat 9·10.1](verification/web-sample/journeys.md) · [Boot](verification/services/boot/README.md) |
| 27–32 · 이미 제안된 변경과 문의할 내용은? | [#497](contribution/review-497.md) · [#508](contribution/review-508.md) · [#503](contribution/source-review.md) · [#505](contribution/boot-review.md) · [README 변경](contribution/readme-change.md) · [센터 문의](contribution/supplier.md) |
| 33–40 · 무엇을 자동으로 확인하고 보관하나? | [운영체제별 검증](verification/platform.md) · [워크플로별 결과](verification/actions.md) · [실서버 통합 실행](verification/services/README.md) · [장기 보관](verification/retention.md) · [후보 검토 기준](contribution/candidate.md) · [검증 결과와 다음 순서](contribution/phase9.md) |

## Phase 8 · 재빌드와 기여 준비도

[종합 판단](contribution/phase8.md) · [내부 후보 검토](contribution/candidate.md) · [제출 전 확인](contribution/approval.md)

| 확인할 내용 | 근거와 실행 방법 |
| --- | --- |
| 01–06 · 원본을 어디까지 빌드했나? | [Windows·Linux](verification/platform.md) · [FieldChecks 출처](artifacts/fieldchecks.md) · [0.9 독립 빌드](artifacts/validation-inputs.md) · [4.3.2 전체 모듈](verification/runtime/line43.md) · [5.1 Beta-2 원본 시험](verification/runtime/line51.md) · [JAR 차이](artifacts/jar-comparison.md) |
| 07–12 · 어느 소스와 파일을 대조했나? | [Framework](upstream/framework.md) · [Security](upstream/security.md) · [Integration](upstream/integration.md) · [모듈 명세](artifacts/module-manifest.md) · [고지와 권리](upstream/permissions.md) · [재현성 보고서](artifacts/rebuild-report.md) |
| 13–18 · 담당자 검토가 필요한 내용은? | [센터 공지](history/reconciliation.md) · [공급자 근거](advisories/evidence.md) · [4.3.2](reviews/line43.md) · [5.1.0 Beta-2](reviews/line51.md) · [Boot](reviews/boot.md) · [지원 종료 일정](compatibility/support.md) · [독립 검토](reviews/README.md) |
| 19–24 · 어떤 조합에서 웹 요청을 보냈나? | [Tomcat 9](verification/web-sample/tomcat9.md) · [Tomcat 10.1](verification/web-sample/tomcat10.md) · [서버 DB 연동](verification/database/README.md#웹-게시판에서-서버-db-검증) · [브라우저 동작](verification/web-sample/journeys.md) · [측정 범위](verification/web-sample/timings.md) |
| 25–30 · 어떤 기여를 제안할 수 있나? | [#497](contribution/review-497.md) · [#508](contribution/review-508.md) · [#503](contribution/source-review.md) · [#505](contribution/boot-review.md) · [README 적용](contribution/readme-change.md) · [센터 문의](contribution/packet.md) |
| 31–36 · 같은 실행의 검증 결과인가? | [Actions 집계](verification/actions.md) · [SBOM 영수증](sbom/receipts.md) · [의존성 전후 비교](compatibility/dependency-review.md) · [주간 점검](verification/health.md) · [후보별 보류 사유](contribution/candidate.md) |

## Phase 7 · 공식 프로젝트 기여와 소스 재현

[종합 기술보고서](contribution/phase7.md)에서 실제로 실행한 범위와 확인하지 못한 항목을 구분합니다. **테스트 통과는 센터 포크의 소스 재현이나 재배포 승인이 아닙니다.**

| 확인할 내용 | 근거와 실행 방법 |
| --- | --- |
| 01–08 · 기여 검토 | [실행환경 변동](upstream/runtime.md) · [#497 독립 결과](contribution/review-497.md) · [#508 미배정 작업](contribution/review-508.md) · [제출 조건](contribution/upstream.md) · [#503 소스](contribution/source-review.md) · [#505 Boot](contribution/boot-review.md) · [README 시험 적용](contribution/readme-change.md) · [센터 문의 대조](contribution/packet.md) |
| 09–16 · 배포본과 소스 | [validation 입력](artifacts/validation-inputs.md) · [FieldChecks 누락](artifacts/fieldchecks.md) · [4.3.2 독립 빌드](verification/runtime/line43.md) · [5.1.0 Beta-2 독립 빌드](verification/runtime/line51.md) · [비교용 원장](artifacts/build-environment.md) · [소스 대조](artifacts/source-comparison.md) · [JAR 대조](artifacts/jar-comparison.md) · [모듈별 보고서](artifacts/rebuild-report.md) · [격리 빌드](verification/runtime/container/README.md) |
| 17–24 · 호환성 | [4.3.2 게시판](verification/web-sample/board43.md) · [5.1.0 호스팅 기록](verification/web-sample/hosted.md) · [Servlet API 정리 실험](verification/web-sample/servlet.md) · [브라우저 보고서](verification/web-sample/report.md) · [4종 DB](verification/database/README.md) · [운영체제](verification/platform.md) · [JDK 배포판](verification/vendors.md) · [WAR 전후 비교](verification/web-sample/timings.md) |
| 25–32 · 내부 후보 검토 | [공급자 근거](advisories/evidence.md) · [계열별 검토 단위](reviews/coverage.md) · [지원 일정](compatibility/support.md) · [재배포 조건](upstream/permissions.md) · [WAR와 SBOM](sbom/trace.md) · [내부 후보](contribution/candidate.md) · [주간 실행 상태](verification/health.md) · [기여 준비도](contribution/phase7.md) |

## Phase 6 · 배포 파일 대조와 기여 검토

**검토할 자료부터 선택하세요.** 배포 파일을 사용한 시험, 소스에서 재빌드한 시험, 공급자가 발표한 지원 범위는 서로 다른 근거입니다.

| 목적 | 시작점 |
|---|---|
| 공식 프로젝트의 최신 상태 확인 | [실행환경 기준과 변경 감지](upstream/runtime.md) · [PR #497](contribution/review-497.md) · [PR #508](contribution/review-508.md) |
| 문의 한 건 검토 | [#503 소스 위치](contribution/source-review.md) · [#505 Boot 지원](contribution/boot-review.md) · [README 적용 확인](contribution/readme-change.md) · [센터 문의 절차](contribution/proposal.md) |
| 센터 수정본의 출처 확인 | [제품별 공개 소스](upstream/README.md) · [빌드 입력](artifacts/build-environment.md) · [라이선스·재배포](upstream/rights.md) · [공급자 확인 사항](contribution/supplier.md) |
| 웹 예제 실행 | [4.3.0 예제와 4.3.2 조합](verification/web-sample/line43.md) · [5.1.0 개발본 정기 검증](verification/web-sample/weekly.md) · [게시판 화면 보고서](verification/web-sample/report.md) |
| Java 호환성 비교 | [Tomcat](verification/tomcat/README.md) · [H2·HSQLDB](verification/database/README.md) · [Maven·Gradle 대조](verification/parity.md) · [주간 실행 확인](verification/weekly.md) |
| 검토 대상과 변경 이력 확인 | [공지·FAQ](history/reconciliation.md) · [권고별 검토 범위](reviews/README.md) · [현황판](reports/README.md) · [Boot 전환 조건](reviews/boot.md) · [SBOM 이력](sbom/history.md) |
| 내부 검토 인계 | [종합 기술보고서와 내부 묶음](contribution/packet.md) · [문서별 결정](contribution/reviews.md) · [대상별 최종 승인](contribution/approval.md) |

공개 권고 **38건**을 계열별로 나누면 `4.3.2` 31건과 `5.1.0-Beta-2` 38건, 총 **69건**입니다. 두 계열의 근거를 별도로 검토합니다. 검토용 파일을 생성해도 담당자 배정·승인·전송은 일어나지 않습니다.

```sh
python3 -m tools.review_queue --output build/phase4/review-queue.csv --scope-output build/phase6/review-scope.csv
python3 -m tools.report --output build/reports/index.html --summary
```

## Phase 5 · 공식 예제 실행과 기여 준비

[공식 소스 기준](upstream/runtime.md)에서 실행환경 `main`과 `v5.1.0-Beta-2`의 파일 트리는 같지만, **웹 예제 `5.1.0`은 별도 저장소의 개발 커밋**입니다. 정식 릴리스 또는 센터가 인증한 조합으로 해석하지 않습니다.

| 목적 | 확인할 자료 |
| --- | --- |
| 01–06 공식 저장소 대응 | 기존 [테스트 탐색 PR #497](contribution/review-497.md) · [JDK/Windows PR #508](contribution/review-508.md)의 리뷰 상태, [README 변경안](contribution/readme-change.md), 소스 안내 [#503](contribution/issue-503.md)과 Boot 정책 [#505](contribution/issue-505.md) 의견 |
| 07–12 웹 예제 사용 | [5.0.0과 개발본 차이](verification/web-sample/versions.md) · [전체 빌드와 Tomcat 기동](verification/web-sample/README.md#개발본-510) · [게시판 실행 화면](verification/web-sample/screens/README.md) |
| 13–18 변경 추적 | [릴리스·공지](upstream/releases.md) · [Maven 배포 파일](artifacts/changes.md) · [소스와 고지 현황](reports/README.md) · [문서별 결정](contribution/reviews.md) · [SBOM 이력](sbom/history.md) · [정기 시험 자료](verification/retention.md) |
| 19–24 제출 전 확인 | [포크와 브랜치 구분](contribution/fork.md) · [README PR 문안](contribution/readme-pr.md) · [한·영 제안서와 전달 자료 분리](contribution/package.md) · [제출 승인 점검표](contribution/approval.md) |

기존 PR 두 건과 이번 문서 제안은 별개입니다. **자동화는 자료를 생성하고 대조할 뿐, 외부에 게시하거나 심사를 승인하지 않습니다.**

```sh
# 한·영 문안과 예시 링크 대조 · 문서별 현재 상태 (오프라인)
python3 -m tools.briefs
python3 -m tools.document_reviews check

# 로컬 Chrome/Chromium과 한글 글꼴로 검토용 한 페이지 생성
python3 -m tools.center_report --output build/phase5/center-report.pdf
```

`python3 -m tools.briefs --check-links`는 고정된 공개 주소의 HTTP 응답까지 확인합니다. 자동 대조는 원문 검토를 대신하지 않습니다. 센터용 PDF는 소스 조회와 빌드 근거에 관한 별도 기술 제안이며, 아래의 권고 목록 인쇄물이나 ZIP과 함께 전송하지 않습니다.

[주간 관측](.github/workflows/upstream.yml)은 월요일 07:17 KST에 이전 성공 실행과 릴리스·공지를 비교하고 고정 Maven 파일을 원장과 대조합니다. [주간 호환성 검증](verification/retention.md)은 월요일 09:17 KST에 실행합니다. **자료를 읽지 못한 경우는 변경 없음이나 검증 통과가 아닙니다.**

## Phase 4 · 첫 기여 검토

첫 제안은 [실행환경 README](contribution/readme-change.md)에 `spring-webmvc`의 모듈 POM과 소스 JAR을 찾아가는 예시를 추가하는 것입니다. **문서 한 파일만** 바꿉니다. 공개 이슈·PR 제출이나 공급자의 빌드 변경은 포함하지 않습니다.

| 할 일 | 검토 자료 |
| --- | --- |
| 01–05 범위와 대상 브랜치 협의 | [기여 절차](contribution/upstream.md) · [README 변경본](contribution/runtime-readme.patch) · [#503 소스 문의](contribution/issue-503.md) · [#505 Boot 지원 논의](contribution/issue-505.md) · [한국어](contribution/brief.ko.md) / [영문](contribution/brief.en.md) 제안서 |
| 06–10 출처와 권리 확인 | [모듈 322개](upstream/origins.md) · [빌드 환경](artifacts/build-environment.md) · [저작권·고지](upstream/attribution.md) · [Maven 메타데이터](artifacts/metadata.md) · [공식 배포본과 시험 결과 구분](artifacts/boundary.md) |
| 11–16 정상 기능 확인 | [공식 예제 전체 빌드](verification/web-sample/README.md) · [MVC·권한·메시지·트랜잭션](verification/regression.md) · [JDK·Tomcat·예제 통합 보고서](verification/summary.md) |
| 17–20 검토와 인계 | [담당자 검토](reviews/README.md) · [SBOM 이력](sbom/history.md) · [대시보드와 PDF](reports/README.md) · [제출 전 검토용 ZIP](contribution/package.md) |

**먼저 읽을 자료:** [한국어 제안서](contribution/brief.ko.md)에서 범위를 확인하고, [원문 대조 절차](contribution/readme-change.md)에 따라 패치를 별도 사본에 적용합니다. 이 저장소의 검증 통과는 업스트림의 승인이나 공식 시험 통과를 의미하지 않습니다.

```sh
# 저장소 루트 · Python 3.12 이상 · 오프라인 검토
python3 -m tools.review_queue --output build/phase4/review-queue.csv
python3 -m tools.report --output build/reports/index.html --summary
python3 -m tools.submission --output build/phase5/submission.zip
python3 -m tools.publication --verify build/phase5/submission.zip
```

호환성 확인은 [JDK 4종과 빌드 도구](verification/README.md)를 준비한 뒤 `python3 -m tools.run_matrix --integrations`로 실행합니다. 공식 웹 예제 전체 빌드는 원본 의존성을 사용하므로 이 시험과 별도로 실행합니다.

## Phase 3 · 기여 전 확인 사항

**[계열별 사용 조건과 검토 상태](reviews/README.md)**에서 시작합니다. 핵심 권고 38건을 두 실행환경으로 나누면 확인할 항목은 69건입니다. 원문을 정리한 것과 담당자가 검토를 마친 것은 별개입니다. [Spring Boot 지원 경로](reviews/boot.md)는 별도입니다.

| 확인 목적 | 자료와 실행 방법 |
| --- | --- |
| 공식 파일과 출처 | [검증 캐시](upstream/cache.md) · [소스와 바이너리 대응](upstream/pairing.md) · [빌드 재현성](artifacts/reproducibility.md) |
| 재배포 전 확인 | [LICENSE·NOTICE 본문 및 Spring Data 부모 POM](upstream/notices.md) · [공급망 무결성](artifacts/integrity.md) |
| 정상 동작과 호환성 | [공통 API](verification/regression.md) · [JDK별 검증](verification/README.md) · [Tomcat](verification/tomcat/README.md) · [공식 예제](verification/sample/README.md) |
| 변경 검토와 기여 | [SBOM 비교](sbom/comparison.md) · [센터 제안서 초안](contribution/proposal.md) · [문서 PR 초안](contribution/readme-pr.md) |

```sh
python3 -m tools.provenance check
python3 -m tools.reviews check
python3 -m tools.report --output build/reports/index.html
```

공개 파일을 다시 받을 때만 [Release evidence](.github/workflows/evidence.yml)를 수동 실행합니다. 고정된 SHA-256과 Maven 메타데이터, 출처 목록을 대조하고 소스·바이너리 대응, 고지, 빌드 근거 CSV를 14일 보관합니다. JAR은 공유하지 않습니다. 같은 좌표와 해시만으로 수정 소스의 정확한 커밋이나 재배포 허가를 확정할 수 없습니다.

## Phase 2 · 배포 근거와 재현 검증

[네 릴리스의 원본](artifacts/provenance.md)에서 `-egov.1`·`-egov.2`가 붙은 고유 관리 좌표 334개를 추렸습니다. **모듈 322개와 BOM 12개**입니다. 실제 설치 목록, 보안 패치의 효과, 재배포 권한을 뜻하지 않습니다.

| 확인할 내용 | 시작점 |
| --- | --- |
| 01–03 배포 파일과 출처 | [Maven POM](artifacts/README.md) · [소스 및 고지 파일](upstream/README.md) · [바이너리 SHA-256](artifacts/checksums.md) |
| 04 공지와 FAQ 차이 | [같은 차수끼리 대조](history/reconciliation.md) · 공식 이력은 공지 기준 유지 |
| 05–08 Java 호환성 | [JDK 8·17·21·25](verification/jdks.md) · [Maven·Gradle로 두 실행환경의 Spring API 검증](verification/README.md) |
| 09–10 새 공개 권고 검토 | [Spring 자료 동기화](advisories/sync.md) · [조치 이력·버전 대조](advisories/triage.md) |
| 11–12 자동 산출물 | [CycloneDX SBOM](sbom/README.md) · [오프라인 검토 화면](reports/README.md) |

저장소 루트에서 Python 3.12 이상으로 아래 명령을 실행합니다. 별도 패키지 설치나 외부 통신 없이 증거 목록을 검사하고, `build/`에 로컬 검토 자료를 만듭니다.

```sh
python3 -m tools.phase2 check
python3 -m tools.reconcile --check
python3 -m tools.sbom --output build/sbom
python3 -m tools.report --output build/reports/index.html
```

[![공개 권고 검토 대시보드 실행 화면](reports/dashboard.png)](reports/README.md)

`build/reports/index.html`은 검토자가 확정한 CSV를 보여 줍니다. **새 권고 대기열과 기존 판정을 자동 병합하지 않습니다.** 새 권고는 아래처럼 별도로 생성합니다. 첫 명령만 Spring 공개 인덱스에 접속합니다.

```sh
python3 -m tools.sync --online --output build/advisories.json
python3 -m tools.triage --input build/advisories.json --since 2026-11-17 --output build/review.csv
```

[주간 검토](.github/workflows/advisories.yml)는 월요일 08:27 KST 또는 수동 실행 시 대기열을 생성합니다. [Java 검증](.github/workflows/verification.yml)은 정기 실행, 검증 프로젝트 변경 또는 수동 실행 시 JUnit 결과를 수집합니다. 두 작업 모두 저장소에 쓰거나 외부에 배포하지 않습니다.

## 로컬에서 확인하기

저장소 루트에서 Python 3.12 이상으로 실행합니다. 별도 패키지 설치, Maven 인증, 네트워크 연결은 필요하지 않습니다.

```sh
python3 tools/catalog.py check
python3 tools/catalog.py summary
python3 tools/catalog.py list --line 4.3.2 --scope core --severity HIGH
```

`list`는 탭으로 구분된 표를 출력합니다. `--severity`에는 `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`를 지정합니다. `--line`을 생략하면 같은 CVE를 한 행으로 보여 주며, `4.3.2` 또는 `5.1.0-Beta-2`를 지정하면 그 계열에서 검토할 항목만 남깁니다.

| `--scope` | 범위 |
|---|---|
| `core` (기본) | 기존 Spring Framework·Security·Integration BOM에 해당하는 후보 |
| `current` | 새 권고 전체. 계열을 지정하면 버전 범위 밖이거나 기준 버전을 모르는 항목은 제외 |
| `prior` | 이전 권고 중 지정한 계열에서 공식 반영 여부를 추가 확인할 항목 |

예를 들어 `CVE-2026-59270`은 5.1.0 Beta 2의 공식 조치 이력에 있지만 4.3.2에서는 재검토 대상으로 남습니다. 따라서 한 계열의 조치 기록을 근거로 두 계열에서 동시에 제외하지 않습니다.

## 변경 검증

`check`는 CSV 구조, 중복, 공개일과 조치 차수, 공식 이력과 검토 판정의 일치 여부, 핵심 후보의 BOM 버전·모듈을 대조합니다. 외부 URL의 응답이나 실제 배포물의 취약 여부, 패치 효과는 검증하지 않습니다. 새 공지 묶음을 추가할 때는 원문에서 확인한 공개일별 건수를 [검증 기준](tools/catalog.py)의 `BULLETINS`에 함께 반영합니다.

```sh
python3 -m unittest discover -s tests
```

[GitHub Actions](.github/workflows/catalog.yml)는 PR과 `main` 푸시에서 같은 검사와 집계를 수행합니다. 게시·배포 권한은 사용하지 않습니다.

## 근거와 기여 범위

- [표준프레임워크센터 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [Spring 보안 권고](https://spring.io/security/)가 판단의 출발점입니다.
- 센터 빌드의 소스 위치와 반영 내역은 [실행환경 이슈 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503), Spring Boot 대응 범위는 [이슈 #505](https://github.com/eGovFramework/egovframe-runtime/issues/505)에서 논의합니다. 이슈 자체는 공식 조치 근거가 아닙니다.
- 새 변경 제안은 [기여 절차](CONTRIBUTING.md)를 따릅니다. 비공개 제보나 실제 운영 환경 정보는 이 저장소의 이슈·PR·CSV에 기록하지 않습니다.
