# Phase 10 · 실행환경 복원 결과와 Phase 11 판단 기준

**2026-12-29 KST · 비공개 기술보고서 · 두 계열 모두 보류(HOLD).** 4.3.2에서 validation을 다시 컴파일하고 시험 세 곳을 바꾼 사본에 실제 서버를 연결하자 **31개 프로젝트가 모두 성공**했습니다. 이전에 실행하지 못한 Excel 26건도 통과했습니다. 다만 Windows 전용 4건을 건너뛰어 **전체 시험의 엄격 판정은 미통과**입니다. Git 원본의 클래스 누락은 그대로이며 센터 배포물의 빌드 과정도 아직 확인하지 못했습니다. 이번 단계에서 공식 저장소에 새로 제출하거나 센터에 발송하지 않았습니다. 패치 채택·재배포 승인도 없습니다.

## 01–08 · 4.3.2에서 어떤 입력이 결과를 바꿨나

기준은 [4.3.2 `34c80d0f`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)입니다. [Phase 9](phase9.md)의 **시험 생략 패키징**은 원본 30/31, 클래스 보충본 31/31입니다. 아래는 이와 다른 **기본 시험** 결과입니다. 한 줄이 한 실행이며 프로젝트 수와 Surefire 사례 수를 나눴습니다.

| 입력 | 프로젝트 성공 / 실패 / 생략 | XML | 통과 / 사례 | 실패 / 오류 / 건너뜀 | 미실행 메서드 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [9차 Git 원본](../verification/runtime/tests43.md) · 외부망 차단 | 22 / 8 / 1 | 156 | 1,848 / 1,878 | 2 / 24 / 4 | 79 |
| 9차 validation 재컴파일 · 외부망 차단 | 23 / 7 / 1 | 174 | 1,901 / 1,931 | 2 / 24 / 4 | 26 |
| **10차 재컴파일 + 시험 수정 3개 + 격리 서버 4종** | **31 / 0 / 0** | **180** | **1,953 / 1,957** | **0 / 0 / 4** | **0** |

- **01 [validation 0.9 빌드 근거](../verification/runtime/validation/README.md)** — 센터 클래스 418개는 PavLab 보관 JAR과, 리소스 10개는 Git 모듈과 같았습니다. 보관본의 Ant·JDK 표기는 센터 빌드 기록이 아닙니다. 공개 선언에 따라 Java 314개를 1.3 → 1.5 → 1.3 대상으로 나눠 컴파일했습니다.
- **02 [컴파일 옵션](../verification/runtime/validation/options.md) · 03 [FieldChecks 의존성](../verification/runtime/fieldchecks/README.md)** — 클래스 경로와 버전은 418/418, 센터와 바이트 일치는 `-g` 209개, 기본 84개, `-g:none` 0개입니다. `FieldChecks`는 세 조건 모두 바이트가 달랐습니다. 센터·전체 조립본·5개 소스 선별본에서 공개·보호 선언 25개와 참조 심벌 92개는 같았고 MVC 두 소스가 컴파일됐습니다. validation을 빼면 상위 클래스를 찾지 못합니다.
- **04 [Security XSD](../verification/runtime/controls/security-xsd.md) · 05 [홈 경로](../verification/runtime/controls/file-home.md) · 07 [외부 조회](../verification/runtime/controls/offline-io.md)** — 시험 XML은 로컬 매핑이 있는 `4.3.2`를 가리키게 했습니다. 고정 계정 경로 대신 임시 디렉터리와 JVM 홈 사이의 이동을, 외부 응답 대신 한글·줄바꿈이 있는 UTF-8 스트림 전체를 확인했습니다. 제품 코드 변경이나 시험 제외는 없습니다.
- **06 [Excel](../verification/runtime/excel.md)** — 앞선 파일 모듈 실패로 Excel 프로젝트가 생략됐습니다. 원본 선별 실행과 이번 전체 실행에서 이전에 빠진 6개 클래스의 같은 26개 메서드가 각각 26/26 통과했습니다. 별도 집계하지 않습니다.
- **08 [전체 회귀](../verification/runtime/controls/regression.sh)** — Linux arm64 Docker에서 새로 조립한 `-g` 클래스 418개 중 209개가 센터와 같았습니다. Maven 3.9.16·Temurin 8 `-o -fae clean test` 종료 0, Security 31/31·MVC 53/53·Excel 26/26입니다. `EgovFilesSecurityTest`의 Windows 조건부 4건 때문에 [로그·XML 대조](../verification/runtime/tests43.md)는 종료 1입니다. 미실행 0은 기본 대상이 모두 보고됐다는 뜻이지 모든 사례가 통과했다는 뜻이 아닙니다.

[조립 JAR·영수증](../verification/runtime/recovery/README.md)과 [서비스 입력](../verification/runtime/services/README.md)을 준비한 뒤 저장소 루트에서 이번 조합을 다시 실행할 수 있습니다. 아래는 실측 당시 조립 폴더입니다. 매번 새 실험 폴더의 `results.json`을 읽고 Maven 종료 코드와 구분합니다. 이번 결과는 `build/phase10/services-GTnJkDkc/results.json`입니다. 원시 로그와 작업 사본은 외부에 전달하지 않습니다.

```bash
bash verification/runtime/controls/regression.sh build/phase10/integration/assembly
```

## 09–16 · 실제 서버에서 확인한 범위

**16 [Docker 통합 환경](../verification/runtime/services/README.md)**은 Maven과 일회용 서버 네 개가 외부망 없는 네트워크 공간의 루프백만 공유합니다. 호스트에 포트를 열지 않았고 종료 뒤 시험용 컨테이너를 정리했습니다.

| 구분 | 작업과 실측 | 집계 방식 |
| --- | --- | --- |
| 09 · 12 | [MySQL](../verification/runtime/services/mysql.md) 권한 조회 `fdl.access` 5/5, [MongoDB](../verification/runtime/services/mongodb.md) 일반 8건·반응형 1건 모두 통과 | 08에 포함 |
| 13 · 14 | 반응형 [Redis](../verification/runtime/services/redis.md) 1/1, [Cassandra](../verification/runtime/services/cassandra.md) 1/1 | 08에 포함 |
| 10 | [PostgreSQL 17.6](../verification/database/postgresql/README.md) 채번·잠금·롤백·저장점·반복 읽기 등 게시판 SQL 5/5 | 별도 서버 시험 |
| 11 | [MariaDB 11.4.14](../verification/database/mariadb/README.md) 문장 취소·부분 롤백·커밋 가시성 대조 통과, 두 계열 JDBC 각각 3/3 | SQL과 JDBC 별도 |
| 15 | [Beta-2 R2DBC](../verification/services/r2dbc/README.md) PostgreSQL 트랜잭션 5/5, 별도 조회로 최종 7행 확인 | 별도 사본에서 시험용 H2 의존성 교체 |

## 17–24 · 유지보수와 공개 수정판 전환은 다른 결정

2026-12-29 KST 브라우저로 [센터 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 전체 본문을 받아 `tools.notice_drift --strict`로 각 원장과 대조했습니다. **97행과 75행 모두 이전 기록과 동일**합니다. 서로 중복되고 공지에는 이전 조치 23행이 있어 고유 권고 172건이 아닙니다. [같은 차수 74행과 75행](../history/reconciliation.md)의 차이인 Beta-2 `CVE-2026-40984`는 여전히 FAQ에만 있습니다. [공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)의 4.x 서비스 지원 종료는 **2029년 6월**입니다. 개별 수정 일정이나 Spring 구독 자격은 아닙니다.

| 작업 | 4.3.2 · 검토 단위 | [5.1.0-Beta-2 `617153f5`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1) · 검토 단위 | 실제 사용 여부를 확인할 자료 |
| --- | --- | --- | --- |
| 17 · 18 Framework | [5.3 · 16건](../reviews/framework-53.md) | [6.2 · 19건](../reviews/framework-62.md) | 웹 구성·바인딩·표현식 설정 |
| 19 · 20 Security | [5.8 · 4건](../reviews/security-5.md) | [6.5 · 4건](../reviews/security-6.md) | 인증 경로·정책·변환기 |
| 21 · 22 Integration | [5.5 · 11건](../reviews/integration-5.md) | [6.5 · 15건](../reviews/integration-6.md) | 선택한 어댑터·메시지 흐름 |

**23 [권고 대조](../reviews/coverage.md)** — [Spring 공개 목록](https://spring.io/security/)의 핵심 38건을 계열별로 세면 31+38건입니다. 두 태그 POM·센터 BOM 6개의 해시와 모듈 참조 35+45개를 대조했습니다. 기존 센터 조치 이력을 새 권고의 수정 근거로 옮기지 않습니다. 같은 계열 수정판은 구독용이며 **독립 승인 0/69**입니다. HIGH 16개 검토 단위부터 담당자와 독립 검토자를 나눕니다. [Boot](../reviews/boot.md)는 별도입니다.

**24 [공개 수정판 API·BOM 대조](../compatibility/upgrade.md)** — Boot 4.1.3·4.1.4가 각각 가져오는 실제 BOM을 비교했습니다. 4.3.2의 Java 8은 대상 클래스를 읽지 못합니다. Beta-2는 Java 17이어도 `DataSourceAutoConfiguration`의 패키지와 소속 JAR이 바뀝니다. 양쪽 모두 일부 Security 클래스가 다른 JAR로 이동합니다. 버전만 올리는 방안은 채택하지 않았고, 애플리케이션 호환성은 아직 입증되지 않았습니다.

## 25–32 · 재빌드와 공급망 근거

| 작업 | 관측과 한계 |
| --- | --- |
| 25 [센터 JAR 차이](../artifacts/jar-delta.md) | 두 계열 `fdl.logging`의 권한 차이는 13개·14개에서 각각 0개로 줄었지만 시각은 19항목 모두 달랐습니다. 센터 validation을 쓴 기존 대조군의 전체 해시 일치 0/58과 아래 원본 기준을 구분합니다. |
| 26 [Gradle](../verification/gradle/README.md) · 27 [Maven](../verification/maven/README.md) | Gradle 9.9.4와 SHA-512로 확인한 Maven 3.9.16에서 4.3.2·Beta-2 소비자 시험이 각각 27/27 통과했습니다. Gradle 오프라인 클래스 경로는 계열 순서대로 JAR 23·25개, POM 29·30개입니다. 소비자 시험은 실행환경 원본 전체 시험이 아닙니다. |
| 28 [JDK 배포판](../verification/jdk-vendors.md) | macOS arm64의 Zulu 8·Corretto 8, Temurin 17·Corretto 17에서 각각 Framework 7/7, 같은 계열에서 생성 클래스 3/3 해시 일치입니다. |
| 29 [권리](../upstream/permissions.md) · 30 [고지](../upstream/notice-audit.md) | 네 태그 관리 모듈 322개에서 라이선스 직접 선언 318개·부모 근거 4개입니다. 소스 JAR 319개에 NOTICE가 없고, JPA 1개는 양쪽 고지의 제목 버전이 대상과 다릅니다. 위반 판정이 아니며 소스 대응·라이선스·재배포 검토 충족은 **0/322**입니다. |
| 31 [CycloneDX·SPDX](../sbom/pair.md) | 로컬 및 보관한 Actions 입력에서 각각 생성·재대조했습니다. 두 계열 명세와 영수증 6개는 같고 입력 기록은 다릅니다. 23·25개는 시험 클래스 경로이지 배포 명세가 아닙니다. |
| 32 [출처·서명 검증](../artifacts/attestation.md) | 관측서 재계산은 로컬 무결성 검사입니다. 별도 신뢰 경로와 서명 번들이 필요한 검증 절차를 구분했습니다. 현재 **미서명**이며 빌드 주체가 인증된 것은 아닙니다. |

## 33–38 · 공식 기여를 진행할 순서

1. **33 [#497](review-497.md) · 34 [#508](review-508.md)** — 두 PR 모두 조회 시점에 리뷰 대기입니다. #497 포크는 복구한 36건이 9개 환경 모두 통과했지만 전체 작업은 6/9입니다. #508은 공식 검사 부재와 포크의 Ubuntu BOM 조회 실패·macOS 미배정을 분리했습니다. [빈 캐시 1건과 미확인 macOS 패키징 3건](ci-508.md)은 재검증 제안이지 해결 실적이 아닙니다.
2. **35 [#503](source-review.md) · 38 [센터 문의](supplier.md)** — 첫 신규 기여로 기존 이슈에 관리 버전 → BOM → 모듈 POM → 소스 JAR 한 사례를 제안합니다. 조회 환경별 응답 차이가 있어 게시 전 링크를 다시 확인합니다. 소스 위치만으로 수정 커밋·빌드 과정을 증명할 수 없습니다. 같은 질문의 센터 문의문은 중복 발송하지 않습니다.
3. **36 [#505](boot-review.md)** — 스타터 모듈의 부모와 앱용 부모를 구분하도록 초안을 먼저 고칩니다. Boot 3.5 유지·전환 지원 정책은 소스 조회와 다른 질문입니다.
4. **37 [README 변경안](readme-change.md)** — 공식 `main`의 `89b47b26`에서 README 한 파일 7줄 추가, 나머지 1,654개 파일 불변과 렌더링 링크를 확인했습니다. 대상 브랜치와 반영 의사 확인 후 최종 SHA에서 다시 대조합니다.

[문서별 동의](reviews.md)는 **0/7**입니다. 기존 답변으로 해결된 질문은 중단합니다. 나머지도 대상·원문·첨부 해시·공개 범위를 고정하고 [별도 최종 승인](approval.md) 전에는 게시·제출·발송하지 않습니다.

## 39–43 · 원본 전체 시험과 후보 판정

**42 [Actions 원본 시험](../.github/workflows/native.yml): 실행 6/6, 성공 0/6.** [비공개 실행 #52468091367 · 시도 1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52468091367/attempts/1)은 검증 브랜치 `verify/phase10-native-runners`의 `7b41f0c5ccadb4356bd694e6c215be93cbef88a7`에서 진행했습니다. 세 OS 모두 x64이며 원본 파일은 계열별 1,416·1,655개로 일치했습니다. 여섯 ZIP의 길이와 SHA-256, `revision.json`의 실행·시도·검증 커밋·원본 태그, `result.json`의 프로젝트별 합계를 대조했습니다.

모두 [네트워크 격리와 제공자 준비](../verification/runtime/native/README.md)를 마치고 원본 루트에서 `-o -fae clean test`를 실행했습니다. 여섯 건 모두 `stage=report`, `status=maven-failure`, Maven 종료 1입니다. **실행기 오류가 아니며, 실패 전부를 제품 결함으로 단정할 수도 없습니다.** 프로젝트는 성공/실패/생략, 시험 분모는 XML에 실제 기록된 사례 수입니다. 선행 실패로 실행하지 않은 프로젝트는 분모에 없습니다.

| 작업 | 원본 | 프로젝트 | 시험 통과 / 기록 | 실패 | 오류 | 건너뜀 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 39 [Windows Server 2025](../verification/runtime/native/windows.md) | 4.3.2 | 19/9/3 | 1,812 / 1,846 | 2 | 27 | 5 |
| Windows Server 2025 | Beta-2 | 30/2/2 | 2,816 / 2,827 | 1 | 2 | 8 |
| 40 [Ubuntu 24.04](../verification/runtime/native/linux.md) | 4.3.2 | 22/8/1 | 1,848 / 1,878 | 2 | 24 | 4 |
| Ubuntu 24.04 | Beta-2 | 31/1/2 | 2,821 / 2,827 | 0 | 1 | 5 |
| 41 [macOS 15 Intel](../verification/runtime/native/macos.md) | 4.3.2 | 22/8/1 | 1,848 / 1,878 | 2 | 24 | 4 |
| macOS 15 Intel | Beta-2 | 26/4/4 | 2,697 / 2,710 | 1 | 7 | 5 |

- **4.3.2:** 세 OS에서 모두 `FieldChecks` 부재로 MVC 컴파일에 실패했고 Excel을 실행하지 못했습니다. Windows에서는 `psl.dataaccess` 오류 2건과 `bat.core`·`psl.data.jpa` 생략이 추가로 관측됐습니다. 08의 서비스 대조군이나 [Beta-2의 Windows 선별 5건](../verification/runtime/windows/README.md)으로 채우지 않습니다.
- **Beta-2:** 세 OS에서 `fdl.filehandling` 오류 1건씩, Excel·MVC 생략이 공통입니다. Windows는 `bat.core`, macOS는 `ai.core`·`fdl.reactive`·Boot logging에서도 실패했습니다. macOS의 AI 연동 두 프로젝트도 생략됐습니다. [기존 기본 시험](../verification/runtime/line51.md)과 합산하지 않습니다.
- **원인 구분:** Beta-2 원본의 `FilehandlingServiceTest#testIOUtils`만 Linux arm64·Temurin 17·Maven 3.9.16·외부 통신 차단 환경에서 실행하자 503행의 `commons.apache.org` 조회가 `UnknownHostException`으로 끝났습니다. 호스팅 요약에는 사례별 예외가 없으므로 세 OS의 공통 오류가 같은 메서드인지는 미확정입니다. 다음 대조는 외부 통신을 허용하지 않고 해당 시험에서만 로컬 입력을 공급해 프로젝트별 결과를 비교합니다.

**43 [후보 현황판](candidate-board.md)** — [원본 재빌드 기준](candidate.md)에서 4.3.2는 대상 JAR 28개 중 MVC가 없어 센터와 27개만 비교했고 전체 SHA-256 일치는 0/27입니다. Beta-2는 0/31입니다. 두 태그의 권리 관문은 각각 0/84·0/99입니다. 기존 [공통 시험 162/162](../verification/platform.md)나 이번 파생본의 Maven 성공으로 원본 누락·해시 차이·사람의 결정을 대체하지 않습니다.

## 44 · Phase 11 종료 기준

다음 단계는 **공식 수정판을 적용할 수 있는지 계열별로 판정**하는 일입니다. 아래 자료를 한 조합씩 묶어 검토합니다. 실패나 미확인은 이유와 재검토 조건을 남기고 해당 조합을 후보로 넘기지 않습니다.

1. **입력 확정:** 기존 태그·센터 유지안과 공개 전환안을 분리합니다. 공급자의 수정 커밋·빌드 명령·validation 조립 입력을 배포 해시와 연결하고, 대상 JDK·Boot·세 BOM·해결된 의존성을 고정합니다. 구독판은 정당한 접근·사용 권한이 확인된 경우에만 검토합니다.
2. **호환성 판정:** 같은 소비자를 변경 전후 컴파일하고 기동·JDBC 설정·인증·메시지 흐름을 검증합니다. Java·Servlet 세대 전환과 클래스 이동에 필요한 코드 변경을 명시합니다. 원본과 변경본의 결과는 각각 보관하고, OS별 미실행·건너뜀이나 누락된 XML을 다른 실행의 통과 수로 채우지 않습니다.
3. **후보 진입:** 대상 모듈 누락과 센터 해시 불일치를 해소하고 실제 후보의 SHA-256·SBOM·출처 증명을 대조합니다. 해당 계열의 권고별 결정·독립 승인과 대상 파일별 권리 세 항목을 확인해 [엄격 후보 검사](candidate.md)를 다시 실행합니다. 통과해도 이식 차이와 회귀 근거의 독립 검토, 후보 채택·외부 전달·배포 결정은 각각 별도입니다.
