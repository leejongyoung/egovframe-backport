# Phase 9 · 빌드 재현성과 다음 공식 기여

**2026-12-29 KST · 비공개 검토용.** 4.3.2에서 빠진 클래스를 별도 소스로 만들면 MVC까지 패키징하고 시험 53건을 실행할 수 있습니다. **Git 원본은 여전히 30/31입니다.** 두 운영체제에서 같은 JAR을 다시 만들었지만 센터가 배포한 JAR을 그대로 재현한 것은 아닙니다. 다음 기여는 [#503 소스 조회 안내](source-review.md)를 우선합니다. 이번 단계에서 공식 저장소에 새로 제출하거나 센터에 발송하지 않았습니다.

## 01–06 · 무엇을 보충했을 때 빌드가 달라졌나

[센터 validation 0.9의 Java 314개](../artifacts/validation-sources.md)는 공개 포크 `release-0_9`와 줄바꿈만 달랐습니다. 4.3.2 태그의 해당 모듈에는 Java가 없습니다. [소스 5개로 MVC 상속 관계를 확인](../verification/runtime/fieldchecks/README.md)한 뒤, [전체 소스를 별도 컴파일](../verification/runtime/recovery/README.md)해 얻은 클래스 418개를 새 작업 트리에만 보충했습니다. 센터와 경로·클래스 버전은 모두 같지만 바이트는 209개만 같았고 `FieldChecks`는 달랐습니다.

| 4.3.2 입력 | 시험 생략 패키징 · 프로젝트 | 별도 [망 차단 기본 시험](../verification/runtime/tests43.md) · 통과 / 사례 | 남은 문제 |
| --- | ---: | ---: | --- |
| Git 원본 `34c80d0f` | 30/31 | 1,848/1,878 | MVC 컴파일 실패, 미실행 79메서드 |
| 재컴파일한 클래스 보충 | 31/31 | 1,901/1,931 | MVC 53/53 통과, 미실행 26메서드 |
| 센터 클래스 복사 대조군 | 31/31 | 이 비교에서 제외 | 센터 입력 재사용. 모듈 자체를 제외한 [30/30 대조군](../verification/runtime/line43.md)과도 다름 |

두 기본 시험 모두 실패 2건·오류 24건·건너뜀 4건, Maven 종료 1입니다. 서버 연결, 외부 조회, 임시 홈 경로와 설정 스키마 문제를 구분했습니다. **별도 시험 사본**에서 Security 시험 XML의 XSD 참조만 `4.3.0`에서 `4.3.2`로 바꾸자 `EgovSecurityConfigTest` 12/12가 통과했습니다. 원본 수치에서 차감하지 않습니다.

5.1.0-Beta-2 `617153f5`의 [34/34 및 macOS 기본 시험 3,099/3,104](../verification/runtime/line51.md)는 [Phase 8](phase8.md) 기록입니다. 이번에 [격리한 Linux 빌드](../verification/runtime/container/README.md)에서 34/34를 다시 확인했고, macOS에서 건너뛴 5건만 [Windows Server 2025 실행 52456741973](../verification/runtime/windows/README.md)에서 **5/5 통과**했습니다. 한 실행의 3,104건 통과로 합치지 않습니다.

## 07–12 · 재현되는 것과 재현되지 않는 것

- **이번 독립 빌드:** [시각·시간대·파일 권한을 고정](../verification/runtime/repeat.md)하고 macOS와 Linux에서 각각 두 번씩 만든 뒤 OS 사이에서도 기본 JAR 전체 SHA-256을 비교했습니다. 각 비교에서 4.3.2 원본 **27/28**(양쪽 모두 없는 MVC 제외), Beta-2 원본 **31/31**이 같았습니다. validation까지 매번 재컴파일한 4.3.2 파생본은 **macOS 두 번만 28/28**입니다. 모두 시험을 생략했습니다.
- **기존 산출물 재분석:** [JDK 17·Maven 3.9.12 대조군](../artifacts/build-matrix.md)은 4.3.2에서 센터 validation을 사용했습니다. 센터와 58쌍 중 [55쌍은 포장만 달랐고 3쌍은 파일도 추가](../artifacts/jar-modes.md)됐습니다. 공통 항목 2,249개의 압축 데이터는 같지만 [JAR마다 시각 하나로 맞출 수 있는 항목](../artifacts/jar-times.md)은 최대 2,185개입니다. [플러그인을 바꾼 별도 실험](../artifacts/manifest-build.md)에서 매니페스트 차이도 재현했지만 센터의 도구 버전은 미확인입니다.
- **후보 평가 기준:** [원본 재빌드와 센터의 전체 해시 일치](candidate.md)는 4.3.2 **0/27**(MVC 누락), Beta-2 **0/31**입니다. 위 대조군은 합계가 같아도 비교한 파일이 다릅니다.

## 13–26 · 공급자 근거와 실제 서비스 시험

[Framework 67개 좌표](../upstream/framework.md)의 공개 파일, [Security의 BOM 포함 Gradle 메타데이터 80개](../upstream/security.md), [Integration 156개 좌표](../upstream/integration.md)를 구분했습니다. Integration에서 공개판과 소스 코드가 일치한 센터 모듈은 150개지만 클래스까지 일치한 것은 90개입니다. 세 제품 모두 센터 수정 커밋과 빌드 기록이 필요합니다. [322개 좌표의 라이선스 선언](../upstream/permissions.md)은 직접 318개·부모 근거 4개입니다. [231쌍의 바이너리에만 있는 고지 자료](../upstream/notice-audit.md)는 검토 단서이지 위반 판정이 아닙니다.

[서비스 공통 실행기](../verification/services/README.md)로 한 번에 실행한 **14/14 통과**는 아래 저장소 11건과 Boot 3건입니다. 이들을 별도 실행과 중복 집계하지 않습니다. 브라우저 시험은 이 14건에 포함되지 않습니다.

| 이번 실행 | 결과와 범위 |
| --- | --- |
| [Chrome → Tomcat 6회](../verification/web-sample/journeys.md) | HSQLDB 2회는 Tomcat 9·4.3 파생본과 10.1·5.1 개발본에서 쪽 이동·취소·검색·등록·수정·삭제 확인. 서버 DB는 5.1 개발본으로 각각 두 번 실행하고 변경 이력과 대조: [PostgreSQL](../verification/database/postgresql/README.md) 번호 2·12 → 다음 22, [MariaDB](../verification/database/mariadb/README.md) 115·125 → 다음 135 |
| [Beta-2 소스와 실제 서버](../verification/services/README.md) | MongoDB 4건, Redis 3건, Cassandra 2건, PostgreSQL R2DBC 2건 통과. 별도 저장소 시험이며 위 게시판이나 4.3.2 망 차단 실패를 대체하지 않음 |
| [Boot 3.5.16 예제](../verification/services/boot/README.md) | 센터 `5.1.0` 의존성으로 내장 Tomcat HTTP 시험 3건 통과. 실행 JAR 기동도 확인했으나 센터의 지원 정책이나 Boot 4.x 호환성 근거는 아님 |

## 33–39 · 검증 기록과 사람의 결정

[비공개 검증 브랜치 실행 52457889883](../verification/actions.md) 시도 1, `bde98c78`에서 Linux·Windows·macOS × 두 계열 **6/6**, [공통 시험](../verification/platform.md) **162/162**, 보고서 포함 작업 **7/7** 통과입니다. 원본 Windows 5건과 다른 실행입니다. [원본 전체 빌드](../verification/runtime/workflow.md)·[반복 패키징](../verification/runtime/reproducibility-ci.md)·[서비스 연동](../verification/services/README.md)용 수동 워크플로를 이 실적으로 세지 않습니다.

[보관 절차](../verification/retention.md)에 따라 실행과 시도를 구분합니다. 기존 Java 검증 `52443739509`의 CycloneDX와 영수증을 [SPDX 2.3 두 문서](../sbom/spdx.md)로 로컬에서 변환·대조했습니다. 23개와 25개는 시험 클래스 경로의 패키지 수이지 배포 명세가 아닙니다.

[공개 권고 목록 38건](../reviews/coverage.md)은 이전 대조와 달라진 항목이 없고 계열별 31+38건이 원장과 일치했습니다. **독립 승인 0/69**, 관리 모듈 전체 **권리 검토 충족 0/322**, [문안 동의](reviews.md) **0/7**입니다. [내부 후보 현황판](candidate-board.md)에서 계열별 보류 사유를 확인합니다. 빌드·시험 통과로 이식이나 재배포를 승인할 수 없습니다.

## 27–32 · 다음 공식 기여 순서

1. **기존 PR의 요청부터 확인합니다.** [#497](review-497.md)과 [#508](review-508.md)은 조회 당시 리뷰 대기입니다. 공식 HEAD·리뷰·검사를 다시 보고 요청이 있으면 해당 제출본으로만 답합니다. #497 포크의 복구 시험은 9개 환경 모두 통과했지만 전체는 6/9입니다. #508의 Ubuntu 빈 캐시 BOM 조회와 macOS 러너 미배정은 각각 확인해야 합니다. 이 저장소의 교차 OS 성공으로 갈음하지 않습니다.
2. **첫 신규 제안은 [#503](source-review.md)입니다.** 최신 답변으로 해결되지 않은 경우 관리 버전 → BOM → 모듈 POM → 소스 JAR의 한 사례만 안내합니다. 센터 수정 커밋과 빌드 기록은 별도 질문입니다. [센터 문의문](packet.md)과 중복되는 질문은 한 경로만 택합니다.
3. **공식 문서 반영 의사가 확인되면 [README 변경안](readme-change.md)을 분리합니다.** `main`의 `89b47b26`에서 한 파일에 7줄만 추가되고 렌더링된 링크 5개가 맞았습니다. 대상 브랜치와 기준 SHA를 확정한 뒤 적용·렌더링·링크 검사를 다시 하고 패치와 PR 문안을 각각 검토합니다.
4. **[#505](boot-review.md)는 지원 정책만 묻습니다.** 센터 스타터와 Boot 3.5 유지·전환 조합의 지침을 확인합니다. [공급자에게 필요한 별도 근거](supplier.md)는 validation 조립 입력, 컴파일러·옵션, 수정 이력, 배포 해시와 권리 조건입니다. 답변을 받으면 원본과 파생본을 구분해 재시험하고 [독립 검토](../reviews/README.md)와 권리 검토를 각각 진행합니다.

모든 경로에서 **외부 전달 전** 수신처·공개 범위·최종 문안과 첨부 해시를 고정하고 [문서별 동의와 별도 최종 승인](approval.md)을 확인합니다. 답변이 이미 있거나 근거·문안이 달라졌다면 중단하고 다시 검토합니다. 내부 인계서·로그·캐시·원본 소스·바이너리는 보내지 않습니다.

## 40 · 비공개 실험 인계서 다시 만들기

저장소 루트에서 Python 3.12로 실행합니다. 아래는 보관한 작업 폴더 예시입니다. `--original`과 `--derived`는 각각 시험 당시 위치의 `source43`(Surefire XML 포함), `maven.log`, `maven.status`가 필요합니다. 파생 시험은 `prepared.json`, 패키징은 별도 `source43`(기본 JAR 포함)과 `package.log`, `result.json`을 사용합니다.

```sh
python3 -m tools.phase9_report \
  --assembly build/phase9/03 --center build/phase7/center \
  --package build/phase9/04/rebuilt \
  --original build/phase9/05/original --derived build/phase9/05/derived \
  --output build/phase9/40/report.md
```

[도구](../tools/phase9_report.py)는 조립 영수증·JAR과 파생 시험의 클래스·리소스를 대조한 뒤 두 실행의 로그와 XML을 다시 집계합니다. 교차 OS는 기존 [인계서](phase8.md#현재-자료로-인계서-만들기)의 보관본 대조를 사용합니다. 지정 Java 실행·SBOM·승인 상태는 그 인계서에서 따로 확인합니다. 빌드나 원격 조회는 하지 않습니다. 출력은 입력 밖의 `build/` 아래 `.md`입니다. 종료 `0`은 두 기본 시험과 교차 OS 대조 통과, `1`은 미통과 내역을 담은 인계서 생성(위 실측), `2`는 입력·대조·저장 오류로 기존 출력을 새 결과로 사용하지 않습니다.
