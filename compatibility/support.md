# 실행환경별 Spring 지원 일정과 유지보수 선택지

2026-12-30 기준. **두 실행환경이 관리하는 Boot·Framework·Security·Integration의 원본 8개 계열은 모두 Spring OSS 지원 종료 시점을 지났다.** 센터가 배포한 `-egov.2`의 유지보수, 원본 Spring의 Enterprise 구독, OSS 지원 계열로의 전환은 서로 다른 경로다. 일정 대조로 설치 여부·수정 적용·권고를 판정하지 않는다. **4.3.2·5.1.0-Beta-2와 `egov.3` 모두 HOLD**다.

## 현재 기준과 일정

[실행환경별 POM 원장](runtime.csv)의 버전에서 원본 마이너 계열을 찾고, Spring 지원표의 최초 공개 월·OSS 종료 월·Enterprise 종료 월을 그대로 옮겼다. 제품 링크는 지원표, 상용판 링크는 공개된 Enterprise 문서 목록이다. 상용판은 **같은 계열의 예시**이지 센터판의 대체 버전이나 조합 권장안이 아니다.

| 실행환경 | 제품 | 관리 버전 | 최초 공개 월 | OSS 종료 월(표) | Enterprise 종료 월 | 상용판 예시 |
| --- | --- | --- | --- | --- | --- | --- |
| 4.3.2 | [Boot](https://spring.io/projects/spring-boot#support) | 2.7.18 | 2022-05 | 2023-06 | 2029-06 | [2.7.37.1](https://enterprise.spring.io/page-data/projects/spring-boot/page-data.json) |
| 4.3.2 | [Framework](https://spring.io/projects/spring-framework#support) | 5.3.39-egov.2 | 2020-10 | 2024-08 | 2029-06 | [5.3.52](https://enterprise.spring.io/page-data/projects/spring-framework/page-data.json) |
| 4.3.2 | [Security](https://spring.io/projects/spring-security#support) | 5.8.16-egov.2 | 2022-11 | 2023-12 | 2029-06 | [5.8.30](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json) |
| 4.3.2 | [Integration](https://spring.io/projects/spring-integration#support) | 5.5.20-egov.2 | 2021-05 | 2023-06 | 2029-06 | [5.5.24](https://enterprise.spring.io/page-data/projects/spring-integration/page-data.json) |
| 5.1.0-Beta-2 | Boot | 3.5.16 | 2025-05 | 2026-06 | 2032-06 | [3.5.19](https://enterprise.spring.io/page-data/projects/spring-boot/page-data.json) |
| 5.1.0-Beta-2 | Framework | 6.2.19-egov.2 | 2024-11 | 2026-06 | 2032-06 | [6.2.22](https://enterprise.spring.io/page-data/projects/spring-framework/page-data.json) |
| 5.1.0-Beta-2 | Security | 6.5.11-egov.2 | 2025-05 | 2026-06 | 2032-06 | [6.5.14](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json) |
| 5.1.0-Beta-2 | Integration | 6.5.10-egov.2 | 2025-05 | 2026-06 | 2032-06 | [6.5.13](https://enterprise.spring.io/page-data/projects/spring-integration/page-data.json) |

### 종료 공지와 실제 공개일이 다를 때

- **Boot 2.7.x**: 표는 2023-06이고 [Broadcom의 2026-12-16 지원 정책 설명](https://techdocs.broadcom.com/us/en/truesource-software/platform/truesource-spring-enterprise/commercial/tse/support-lifecycle.html)은 2.7.0의 예시로 **2023-06-30**을 명시한다. 반면 [2023-11-23의 2.7.18 발표](https://spring.io/blog/2023/11/23/spring-boot-2-7-18-available-now)는 이 릴리스로 2.x OSS 지원이 끝났다고 밝혔다. 후자는 **종료 발표일**이다. 그 사이 모든 패치의 지원을 보장했다거나 다른 표의 월도 말일에 끝난다고 해석하지 않는다.
- **Integration 5.5.x**도 표는 2023-06이나 [2023-11-22 발표](https://spring.io/blog/2023/11/22/spring-integration-6-2-goes-ga)는 5.5.20을 마지막 OSS 릴리스라고만 했다. 이를 별도의 지원 종료일로 환산하지 않는다.
- **Framework 5.3.x·Security 5.8.x**: [일정 조정 공지](https://spring.io/blog/2024/03/01/support-timeline-announcement-for-spring-framework-6-0-x-and-5-3-x)는 모두 2024-08-31로 맞췄다. Security 표의 2023-12보다 늦다. [Framework 5.3.39 발표](https://spring.io/blog/2024/08/14/spring-framework-6-1-12-6-0-23-and-5-3-39-available-now)는 이 날짜를 재확인했다. [Security 5.8.16의 Central 공개 기록](https://repo.maven.apache.org/maven2/org/springframework/security/spring-security-core/5.8.16/)은 2024-11-18이지만 지원 연장의 근거는 아니다.
- **5.1 베타의 원본 계열**: [Boot 3.5.16](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now)은 2026-06-25에 OSS 종료를 발표했다. [Framework 지원 안내](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions#supported-versions)는 6.2.x의 종료 **월**을 2026-06으로 명시하고 [6.2.19 발표](https://spring.io/blog/2026/06/08/spring-framework-7-0-8-and-6-2-19-available-now)는 마지막 OSS 릴리스일 가능성을 언급했다. [Security 6.5.11](https://spring.io/blog/2026/06/09/spring-security-releases-2026-06)·[Integration 6.5.10](https://github.com/spring-projects/spring-integration/releases/tag/v6.5.10)도 공개 릴리스다. 세 제품의 종료일을 Boot 발표일로 채우지 않는다.

## 유지보수 경로를 정할 때

**4.x와 Boot 2.7.x는 2029-06, 5.x와 Boot 3.5.x는 2032-06**으로 센터 서비스와 원본 Enterprise 지원의 종료 월이 각각 같다. 두 일정은 지원 주체와 대상이 다르다. 센터 서비스를 이용한다고 [구독판 사용·이전 권리](enterprise.md)가 생기는 것은 아니다.

1. **센터 지원** — [2026-11-09 EOS 공지 1·2절](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)에 따르면 표준프레임워크 4.x는 2029-06, 5.x는 2032-06에 서비스 지원이 끝난다. 이후 오류 개선·보안패치·백포팅·적용 점검·호환성 확인은 종료되지만 **기술 문의 대응과 상위 버전 전환 안내는 계속된다**. 문의 창구는 [기술지원 → 묻고 답하기](https://www.egovframe.go.kr/home/sub.do?menuNo=69)다. 개별 베타판의 유지 기간이나 다음 패치 일정은 이 표로 알 수 없다.
2. **같은 원본 계열의 Enterprise 지원** — [Spring 지원 정책](https://spring.io/support-policy/)의 Boot 마이너 최소 13개월·구독 제품 제공 시점부터 최소 25개월은 13개월에 25개월을 더한다는 뜻이 아니다. [2025-02-13 정책 변경 발표](https://spring.io/blog/2025/02/13/support-policy-updates)는 당시 지원 중이던 Boot 2.7·3.5 연계 계열에도 마지막 마이너의 **Enterprise 5년 추가**를 적용하고 Framework 6.2를 2032년 중반까지로 안내했다. 구체적인 월은 제품별 지원표에서 확인한다. [Enterprise 지원 대상](https://enterprise.spring.io/lts-releases/)에 네 제품이 있어도 개별 계약 자격과 `-egov.N` 혼용 시 지원 범위는 미확인이다.
3. **OSS 지원 계열로 전환** — [Boot 4.0.11 발표](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now)는 2026-12-17에 4.0.x의 OSS 종료와 4.1.x·4.2.x 전환을 안내했다. [4.1](https://docs.spring.io/spring-boot/4.1/system-requirements.html)과 [4.2](https://docs.spring.io/spring-boot/4.2/system-requirements.html)는 Java 17 이상과 Framework 7이 필요하며, 외부 WAS에 WAR로 배포하려면 Servlet 6.1 이상을 지원해야 한다. 센터의 Boot 4 지원 조합·일정은 [실행환경 #505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 질문만으로 확인되지 않는다. [전환 검토 기준](../reviews/boot.md)에 따라 부모 POM·스타터 변경, 실제 WAS 기동·업무 회귀·복구를 따로 검증한다.

센터의 [4.3.1·4.3.2 → 5.1.0 가이드](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=75&bbsId=3&nttId=1824)는 **Boot 4로 전환하는 절차가 아니다.** [배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 4.3.2는 Boot 2.7.18, 5.1.0 Beta 2는 3.5.16을 지원한다. 센터는 5.1.0이 베타이므로 적용 시점의 배포 상태와 시스템별 영향·호환성을 확인하도록 안내한다. [센터 BOM](bom.csv)과 실제 배포 좌표, 권고별 반영 내역을 대조한다.

### 공개판으로 옮길 때의 기준

- **4.3.2 출발:** [Boot 3 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)에 따라 먼저 2.7.x에서 Java 17·Framework 6·Security 6 전환 영향을 확인한다. 센터가 이미 Security 5.8 계열을 관리해도 6.x 호환을 보장하지 않는다.
- **5.1.0-Beta-2 출발 또는 3.5.x 도달 후:** [Boot 4 전환 지침](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)은 이용 가능한 최신 3.5.x에서 폐기 예정 API와 직접 지정한 의존성을 점검하도록 한다. 이는 상용판 사용 허가나 OSS 지원이 끝난 4.0.x를 운영 목표로 삼으라는 뜻이 아니다.
- **목표 선택:** [지원 원장](support.csv)과 아래 BOM을 대조하면 Boot와 세 Spring 계열의 OSS 종료 월은 4.1.x 조합이 **2027-07**, 4.2.x 조합이 **2027-12**다. 세 BOM이 모두 바뀌므로 [4.1](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.1-Release-Notes)과 [4.2](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)의 변경 사항을 따로 검토한다. [포털의 공개 Boot 3.5.16 → 4.1.4 비교](../verification/transition/portal/README.md)는 4.2 검증이나 센터 조합의 지원 근거가 아니다.

### Boot와 연결된 공개 릴리스

[Spring 계열 매핑](https://spring.io/page-data/projects/generations/page-data.json)은 호환 계열 목록이고, 아래는 특정 Boot 원본 BOM의 관리값이다. 예를 들어 2.7.x에는 Security 5.7.x·5.8.x가 모두 연결되지만 **2.7.18 기본값은 5.7.11**, 센터는 5.8.16-egov.2다. Boot의 종료 월을 모든 의존성에 복사하지 않는다. Framework 7.0.x는 Boot 4.0과 4.1이 함께 쓰며 OSS 종료 월은 2027-07이다.

| Boot 원본 BOM | Framework | Security | Integration | Boot OSS 종료 월 | Boot Enterprise 종료 월 |
| --- | --- | --- | --- | --- | --- |
| [2.7.18](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/2.7.18/spring-boot-dependencies-2.7.18.pom) | 5.3.31 | 5.7.11 | 5.5.20 | 2023-06 | 2029-06 |
| [3.5.16](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom) | 6.2.19 | 6.5.11 | 6.5.10 | 2026-06 | 2032-06 |
| [4.0.11](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.0.11/spring-boot-dependencies-4.0.11.pom) | 7.0.12 | 7.0.10 | 7.0.9 | 2026-12 | 2027-12 |
| [4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom) | 7.0.12 | 7.1.4 | 7.1.4 | 2027-07 | 2028-07 |
| [4.2.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom) | 7.1.1 | 7.2.1 | 7.2.1 | 2027-12 | 2028-12 |

## 기준일별 표 생성과 갱신

```sh
mkdir -p build/phase15/55
out=$(mktemp -d build/phase15/55/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.support_calendar --as-of 2026-12-30 --output "$out/support.md"
mise exec python@3.12.16 -- python -B -m tools.support_calendar --online --output "$out/support-proposed.csv"
diff -u compatibility/support.csv "$out/support-proposed.csv"
```

- `--as-of`는 오프라인으로 [지원 일정 원장](support.csv)과 실행환경·BOM을 대조한다. 과거 시점의 핀·배포판·계약을 복원하지 않는다. 표 기준(`oss_end`)과 공지 기준(`oss_date`)을 나란히 표시한다. 공지가 있으면 명시한 종료일을 우선하고, 릴리스로 종료를 알린 경우에는 게시일 전후만 구분한다. 월만 있으면 해당 월 내내 ‘종료 월’로 표시한다. `-`는 해당 일자·공지나 예시를 기록하지 않았다는 뜻이다.
- [공개 지원표 갱신안](calendar-update.md)은 계열별 최초 공개 월과 두 종료 월을 대조한다. 종료 공지와 표가 다르면 양쪽을 남긴다. Enterprise 예시는 공개 `documentation[].version`에서만 확인한다. 새 센터 태그나 Spring 공개판이 나오면 원본 BOM 세 속성·센터 공지·확인일도 별도로 검토하고 기준일 표를 다시 생성한다.

### 2026-12-30 확인 범위

- **Spring:** [네 제품의 공개 지원표](calendar-update.md)와 위 Enterprise 문서 목록의 지원표에서 각각 20개 계열의 최초 공개·OSS 종료·Enterprise 종료 월 60개 값이 원장과 일치했다. 종료 공지 5건과 Enterprise 문서 예시 8개도 확인했다. Boot 4.0.x는 12월 17일 종료를 발표했지만 Security·Integration 7.0.x는 **종료 월**까지만 확인된다. 같은 BOM의 Framework 7.0.x는 OSS 종료 월이 2027-07이다.
- **센터 EOS:** [2026-11-13 오픈커뮤니티 사무국 공지](https://open.egovframe.org/oc/support/noticeItem.do?nttId=21217)에서 3.x 이하 **2026-12-31**, 4.x **2029-06**, 5.x **2032-06**과 종료되는 서비스 범위를 확인했다. 3.x 이하와 달리 4.x·5.x에 일자를 덧붙이지 않는다. 센터 원문과 배포·후속 공지 직접 조회는 HTTP 400이었다. 사무국 요약에 없는 기술 문의·전환 안내 지속은 [기존 원문 확인 기록](../contribution/phase13.md)을 따랐다.
- **실행환경:** [4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v4.3.2-Final)과 [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)는 모두 2026-11-17 공개됐고 제품별 관리 버전 8개가 원장과 일치했다. [공식 릴리스 목록](https://api.github.com/repos/eGovFramework/egovframe-runtime/releases)의 Beta-2는 `prerelease: false`이지만 태그와 [11월 26일 베타 안내](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1975)를 무시하고 정식판이나 Boot 4 지원으로 판정하지 않는다.

### 2026-12-30 미착수 그룹 재실행

기준일 표 생성을 다시 돌렸다. 오프라인 대조는 종료 0(`build/phase15/55/run-YIPzACo1/support.md`)이고 온라인 갱신 대조도 변경 제안 0항목으로 원장과 차이가 없다. HOLD와 재개 조건은 그대로다.
