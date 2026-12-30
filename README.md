# eGovFrame Backport

**전자정부 표준프레임워크의 공식 조치 이력을 대조하고, 실행환경을 바꿔도 같은 업무가 이어지는지 검증하는 비공식 기여 프로젝트입니다.**

[빠른 시작](#빠른-시작) · [포털 사용법](#포털-사용법) · [아키텍처](#아키텍처) · [검토 자료](#검토-자료) · [기여 안내](#기여-안내)

| 목적 | 시작점 |
| --- | --- |
| 신청부터 승인까지 직접 실행 | [모아 업무포털](#빠른-시작) — Docker Compose와 파일 DB |
| 공개 권고와 센터 공지 대조 | [공식 이력](history/README.md) · [검토 목록](advisories/README.md) · [실행환경과 BOM](compatibility/README.md) |
| 버전 전환과 복귀 검증 | [스타터 비교](verification/transition/starters/README.md) · [두 WAR와 공유 DB](verification/transition/portal/README.md) |

> `egov.3`는 검토 차수이며 센터의 공식 버전이나 배포 일정이 아닙니다. **배포 보류** 상태입니다. 이 저장소에서는 Spring 패치 원본이나 공식 배포 바이너리를 제공하지 않습니다.

[![모아 업무포털의 신청 현황과 공지사항](verification/transition/portal/screens/portal-overview.png)](verification/transition/portal/screens/README.md)

## 빠른 시작

Docker Engine과 Compose가 실행 중인 환경에서 이 저장소를 내려받고 **저장소 루트**에서 실행하세요. 호스트에 Java·Maven·Python을 설치할 필요가 없습니다. 처음에는 GitHub의 공개 소스와 Maven 의존성을 내려받습니다.

```sh
docker compose up
```

다른 터미널에서 같은 디렉터리로 이동한 뒤 시험용 비밀번호를 확인하세요.

```sh
docker compose exec portal cat data/password
```

[http://127.0.0.1:8080/](http://127.0.0.1:8080/)에서 **신청 담당자** 또는 **승인 담당자**를 선택하세요. 두 계정은 첫 기동 시 생성한 시험용 비밀번호를 공유합니다. 외부에 공개하거나 실제 업무 자료를 입력하지 마세요.

## 포털 사용법

1. **신청 담당자 · `editor`** — `업무 신청`에서 제목을 입력하고 신청합니다. 본인 신청의 제목을 누르면 처리 이력과 첨부를 볼 수 있습니다. 승인 대기 중에 파일 하나를 첨부할 수 있습니다.
2. **승인 담당자 · `approver`** — 로그아웃 후 계정을 바꿉니다. `업무 신청함`에서 새 항목을 승인하고 `오늘 집계 실행`으로 현황을 확인합니다.
3. **표시명 관리** — `사용자 관리 → 신청 상태 표시명`에서 두 이름을 서로 다르게 지정하고 저장합니다. 새로고침한 신청함과 홈에 반영됩니다. `PENDING`·`APPROVED` 코드와 승인 권한은 바뀌지 않습니다.
4. **결과 확인** — 신청자로 다시 로그인해 승인 상태를 확인합니다. 신청자는 사용자 관리 메뉴를 볼 수 없고 표시명도 수정할 수 없습니다.

### 재기동과 보관

| 작업 | 명령 또는 동작 |
| --- | --- |
| 백그라운드 기동과 준비 확인 | `docker compose up -d --wait` |
| 기본 포트가 사용 중인 경우 | `PORTAL_PORT=18080 docker compose up` |
| 코드 변경 후 다시 빌드 | `docker compose up --build` |
| 기존 DB를 조회 전용으로 열기 | `PORTAL_PAUSED=true docker compose up -d --wait` · 쓰기 재개는 `docker compose up -d --wait` |
| 종료 후 데이터 유지 | `docker compose down` · 다음 기동에도 `portal-data` 볼륨을 사용합니다. |

파일 DB와 비밀번호는 같은 볼륨의 `/app/data`에 있습니다. 백업할 때는 먼저 포털을 중지하고 디렉터리 전체를 보관하세요. **`docker compose down -v`는 신청·첨부·공통코드·비밀번호를 모두 삭제합니다.** 단일 인스턴스용 로컬 예제이며 운영 인증이나 이중화 구성이 아닙니다.

## 아키텍처

```mermaid
flowchart TD
    UI[브라우저 · 모아 업무포털] --> Security[eGovFrame Security · 세션과 CSRF]
    Security --> Access[eGovFrame Access · 현재 역할 확인]
    Access --> Work[신청 · 승인 · 이력 · 첨부 · 집계]
    Access --> Codes[공통상세코드 조회 서비스와 관리 저장소]
    Work --> JDBC[Spring JDBC]
    Codes --> JPA[Spring Data JPA]
    JDBC --> DB[(H2 파일 DB)]
    JPA --> DB
```

- **실행환경** — [eGovFrame 5.1.0-Beta-2 소스](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1)의 Access·Security·Logging·Crypto 스타터와 FDL 공통 모듈을 공개 Spring Boot 3.5.16 기반으로 빌드합니다. Logging은 요청 추적을 맡습니다. Crypto의 시험 설정은 업무 데이터 암호화를 의미하지 않습니다.
- **공통컴포넌트** — [공식 Modulith 공통컴포넌트](https://github.com/eGovFramework/egovframe-modulith-common-components/tree/54857d52704e78776cddc2a85a6a86feadc9cb22/src/main/java/egovframework/com/sym)의 `EgovCmmnDetailCodeLookupService` 구현과 JPA 저장소를 사용합니다. `COMTCCMMNDETAILCODE`의 `WORK_STATUS` 그룹에서 사용 중인 표시명을 조회하고 변경자와 시각을 기록합니다. 전체 공통컴포넌트 관리 사이트를 설치하지는 않습니다.
- **빌드 경계** — [준비 스크립트](portal/prepare.py)가 두 아카이브의 SHA-256을 대조하고 `build/portal/`에 Maven 프로젝트를 구성합니다. 기존 [비교용 WAR](verification/transition/portal/README.md)는 고정 표시명과 기존 스키마를 유지합니다. Compose로 실행한 JAR은 Boot 4.1.4 이행 시험이나 센터 배포물 재현을 대신하지 않습니다.

### Docker 없이 실행하기

Python 3.12 이상, Maven 3.9, JDK 17·21·25 중 하나를 준비하세요. `JAVA_HOME`은 해당 JDK를 가리켜야 합니다. 아래는 Bash 기준입니다.

```bash
python3 portal/prepare.py
mvn -B -ntp -f build/portal/pom.xml clean verify
read -rs -p '첫 기동용 시험 비밀번호: ' PORTAL_DEMOPASSWORD; echo
export PORTAL_DEMOPASSWORD
java -jar build/portal/app/target/portal.jar
```

첫 기동 시 입력한 비밀번호는 계정 생성에만 사용합니다. 로컬 DB는 `./data/`에 있으며 Docker 볼륨과 별개입니다. JDK를 바꾼 뒤에는 `java -version`과 `mvn -v`로 실행 환경을 확인하고 `clean verify`를 다시 실행하세요.

## 검토 자료

Python 3.12 이상에서 아래 명령은 네트워크 없이 실행할 수 있습니다. CSV 정합성과 공식 이력을 확인하며 실제 설치 환경의 영향이나 패치 효과를 판정하지 않습니다.

```sh
python3 tools/catalog.py check
python3 tools/catalog.py summary
python3 -m tools.phase2 check
python3 -m tools.report --output build/reports/index.html
```

[오프라인 보고서](reports/README.md)는 확정한 CSV를 표시합니다. 새 공개 자료는 [별도 검토 대기열](advisories/sync.md)로 관리합니다.

| 확인할 내용 | 근거 |
| --- | --- |
| 공지와 FAQ, 계열별 판정 | [공식 목록](history/official.csv) · [불일치 대조](history/reconciliation.md) · [검토 조건](reviews/README.md) |
| 빌드 출처와 재현 | [릴리스 좌표](artifacts/provenance.md) · [재빌드](contribution/phase8.md) · [원본 복원](contribution/phase9.md) · [실행 기록](verification/README.md) |
| 실행환경 유지와 이행 | [서비스 연동](contribution/phase10.md) · [호환성](contribution/phase11.md) · [스타터](contribution/phase12.md) · [통합](contribution/phase13.md) · [영속 DB](contribution/phase14.md) |
| 배포 판단 | [후보 현황판](contribution/candidate-board.md) · [공급자 근거](contribution/supplier.md) · [SBOM](sbom/portal.md) · [재배포 권리](upstream/rights.md) · [독립 승인](contribution/approval.md) |

## 기여 안내

1. [기여 절차](CONTRIBUTING.md)를 읽고 `main`에서 작업 브랜치를 분리하세요. 공개 자료 검토는 [전용 양식](.github/ISSUE_TEMPLATE/review.yml)을 사용하고 결함 제목은 `[Bug] 발생 조건과 증상`으로 작성하세요.
2. 변경한 영역을 검사하세요. 목록 변경에는 `python3 tools/catalog.py check`, 포털 변경에는 위 Maven 검증과 브라우저의 신청·승인 확인이 필요합니다.
3. 커밋과 PR 제목은 `feat: 신청 상태 표시명 관리 추가`처럼 유형을 한 번만 붙입니다. [PR 양식](.github/pull_request_template.md)에 대상 계열, 공개 근거, 실행한 명령과 결과, 미확인 범위를 적어 주세요.

미공개 제보는 해당 프로젝트의 보안 정책을 따르세요. 인증 정보·운영 로그·개인정보·로컬 캐시·빌드 결과물은 올리지 마세요. 이 저장소에 병합해도 업스트림 제출이나 공식 배포가 승인되지는 않습니다.
