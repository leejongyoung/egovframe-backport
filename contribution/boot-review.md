# 실행환경 #505 댓글 대조 근거

**2026-12-30 KST · 게시 보류(HOLD) · 미승인·미게시.** [댓글 초안](issue-505.md)에서 스타터 모듈의 부모와 앱용 부모를 구분했습니다. 3.5.x 유지 시 권고별 안내와 4.1.x·4.2.x 전환 시 외부 WAS 지원 조합은 별도 질문입니다.

## Phase 15 · 57 · Boot 배포 일정과 전환 지원 결정

**2026-12-30 01:18 KST 기준 공개 답변 0건.** [#505](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505)는 열림·잠금 없음입니다. 작성 `2026-12-22T01:32:38Z` 이후 최종 갱신은 `2026-12-22T02:03:07Z`이지만 [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/comments?per_page=100)과 [이력](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/timeline?per_page=100)은 모두 비어 있습니다. 갱신 시각을 회신일로 기록하지 않습니다.

- **① 반영 여부·② 백포트 배포 계획:** [11월 17일 Beta-2 발표](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)의 `3.5.16` 지원은 11월 19일 두 권고 공개보다 앞섭니다. `CVE-2026-59411`·`CVE-2026-59414` 각각의 센터 스타터 적용 조건·조치와 `3.5.18` 상당의 자체 빌드 배포 여부·일정은 미확인입니다.
- **③ Boot 4 지원:** [#408의 유일한 댓글](https://github.com/eGovFramework/egovframe-runtime/issues/408#issuecomment-5748071038)은 `2026-09-20T06:15:49Z`에 차기 버전 반영을 검토하겠다고 한 답변입니다. #505의 접수 확인도, `4.0.10` 이상 지원 확약도 아닙니다. 4.1.x·4.2.x별 실행환경·스타터·외부 WAR용 WAS 지원 조합은 내부 전환 시험만으로 확정하지 않습니다.

[센터 문의](supplier.md)의 비공개 회신 여부는 미확인입니다. 메일은 열람하지 않았습니다. 초안은 `pending`이며 기존 질문을 반복 게시하지 않습니다. 안내가 나오면 해당 버전과 답변 날짜를 대조해 해소된 항목만 제외합니다.

## Phase 13 · 49 · 2026-12-29 19:45 KST 공식 답변 재확인

**직접 답변 없음 · 게시 보류(HOLD).** [#505 본문과 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505)는 열림·잠금 없음, [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/comments)과 [이력](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/timeline)은 모두 0건입니다. 본문에서 인용한 [#408의 9월 20일 답변](https://github.com/eGovFramework/egovframe-runtime/issues/408#issuecomment-5748071038)은 차기 버전 반영을 검토하겠다는 내용입니다. #505의 세 질문에 대한 결정은 아닙니다.

- **① 두 권고 반영 여부 · ② 백포트 계획과 일정:** 모두 미확인입니다. [현재 README 152행](https://github.com/eGovFramework/egovframe-runtime/blob/main/README.md#L152)은 스타터용 Boot 아티팩트를 `3.5.16`으로 개별 관리한다는 설명입니다. 백포트 제외 방침으로 해석하지 않습니다. 일정 질문은 반복하지 않고 `CVE-2026-59411`과 `CVE-2026-59414` 각각에 대한 센터 스타터 적용 조건과 반영 버전 또는 임시 지침을 구분해 확인해야 합니다.
- **③ Boot 4 지원 여부와 계획:** 미확인은 미지원 판정이 아닙니다. 외부 WAR 배포 시 센터가 지원하는 실행환경·스타터·Boot·WAS 조합을 4.1.x와 4.2.x별로 확인해야 합니다.

## Phase 12 · 45 · 2026-12-29 KST 공개 답변 대조

**새 답변은 확인되지 않았습니다.** 이전에는 이슈 API가 HTTP 403이어서 [#505 공개 페이지](https://github.com/eGovFramework/egovframe-runtime/issues/505)에서 확인했습니다. 이번 [이슈 API](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505)에서도 열림·잠금 없음·`Backlog`·댓글 0건·최종 갱신 `2026-12-22T02:03:07Z`는 같습니다. [댓글 목록](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/comments)과 [이력](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/505/timeline)은 모두 비어 있습니다. 본문이 인용한 [#408의 댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/408/comments)도 9월 20일의 검토 답변 한 건뿐입니다. Boot 4 지원 확약이나 두 권고에 대한 답변은 아닙니다.

본문의 ‘3.5.16에 고정’과 ‘백포트 대상에서 제외’는 제안자의 설명입니다. [공식 main README](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/main/README.md)는 스타터용 개별 관리를, [Beta-2 발표](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)는 `3.5.16` 지원을 명시합니다. 모든 앱의 실제 버전이나 향후 백포트 제외 방침까지 확인된 것은 아닙니다. **남은 질문**은 `CVE-2026-59411`·`CVE-2026-59414` 각각의 센터 스타터 적용 조건과 반영 버전 또는 임시 지침, 그리고 4.1.x·4.2.x별 외부 WAR 지원 조합입니다. [내부 전환 시험](../verification/transition/README.md) 결과로 센터 지원 여부를 대신 판단하지 않습니다.

## 수정한 문장과 근거

[Beta 2의 모듈 구성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/README.md#L116-L124)과 아래 POM을 대조했습니다. 스타터 4종이 상속하는 [실행환경 루트](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L361-L371)는 필요한 Boot 아티팩트만 개별 관리합니다. `spring-boot-starter-parent:3.5.16`을 상속하는 [앱용 부모](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Parent/org.egovframe.boot.starter.parent/pom.xml#L5-L24)는 별도입니다. 스타터 추가와 앱의 부모 선택이 다르다는 점을 두 번째 문단에 명시했습니다.

첫 문단의 `4.0.10`은 이슈에서 언급한 두 권고의 수정판이지 전환 대상으로 권하는 버전이 아닙니다. 외부 WAR 배포에 필요한 Servlet 버전과 센터의 지원 여부도 구분했습니다.

## 원문과 [댓글 초안](issue-505.md)의 차이

| #505에서 이미 물은 내용 | 초안에서 추가로 확인할 센터 지원 기준 |
| --- | --- |
| ① 두 권고 반영 여부, ② 3.5.18에 해당하는 백포트 계획·일정 | **3.5.x 유지:** 센터 스타터 기준으로 권고별 적용 조건과 반영 버전 또는 임시 대응 지침을 어디서 확인할 수 있는지 묻습니다. 배포 일정을 다시 묻지 않습니다. |
| ③ 실행환경 5.x의 Boot 4.0.10 이상 지원 여부 또는 4.x 대응 계획 | **4.x 전환:** OSS 지원이 남은 [4.1.x](https://docs.spring.io/spring-boot/4.1/system-requirements.html)·[4.2.x](https://docs.spring.io/spring-boot/4.2/system-requirements.html)는 외부 배포에 Servlet 6.1 이상이 필요합니다. 이 요건과 별개로 센터가 지원하는 실행환경·스타터·Boot·외부 WAS 버전 조합을 묻습니다. |

**답변이 오면** 센터 답변이나 공지의 링크·날짜와 적용 대상 버전을 기록하고 아래 기준에 따라 질문을 줄입니다.

- **유지:** 두 권고 각각에 대해 센터 스타터의 적용 조건과 조치가 명시된 안내가 있으면 해당 항목은 다시 묻지 않습니다. 임시 지침만 있으면 적용 범위와 해제 조건을 기록하되 수정판 배포로 처리하지 않습니다. 반영 버전이 제시되면 [실제 앱에서 배포 좌표를 대조](../reviews/boot.md)합니다.
- **전환:** 외부 WAR 배포를 포함한 지원 조합표나 명시적인 미지원 답변이 있으면 그 범위의 문의를 마칩니다. 한 계열만 안내됐다면 다른 계열로 확대하지 않습니다. [#408 본문](https://github.com/eGovFramework/egovframe-runtime/issues/408)의 Boot 4 전환은 제안자의 의견이며 [9월 20일 센터 답변](https://github.com/eGovFramework/egovframe-runtime/issues/408#issuecomment-5748071038)은 차기 버전 반영 검토에 그칩니다.

두 질문이 모두 해소되면 댓글을 게시하지 않습니다. 12월분 등 [다른 Boot 권고](../reviews/boot.md)의 판정과 [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 자체 빌드 출처 확인은 별도입니다.

## 센터가 안내한 범위

2026-12-29 [실행환경 릴리스 목록](https://api.github.com/repos/eGovFramework/egovframe-runtime/releases?per_page=1)의 첫 항목은 11월 17일 공개된 `v5.1.0-Beta-2`로, Boot `3.5.16` 지원을 명시합니다. 두 권고의 공개일보다 앞선 발표입니다. 같은 날 정적 조회에서는 HTTP 400이었지만 브라우저에서 [센터 공지 목록](https://egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6) 첫 페이지와 아래 공지 세 건·FAQ를 확인했습니다. 11월 17일 배포 공지 97행과 FAQ 75행은 [각각의 원장](../history/reconciliation.md)과 일치했습니다. 다른 채널이나 이후 안내까지 없다는 뜻은 아닙니다.

- [11월 9일 서비스 지원 종료 공지](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)는 **표준프레임워크 5.x**의 종료 시점을 2032년 6월로 명시합니다. 이후 오류 개선·보안패치·백포팅 제공·적용 점검·호환성 확인은 종료하고 기술 문의 대응과 전환 안내는 계속합니다. Spring Boot 3.5.x의 Enterprise 종료 월과 같아도 지원 주체와 대상이 다릅니다.
- [11월 17일 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [11월 26일 베타 안내](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1975)는 실행환경 5.1 베타의 Boot **3.5.16** 지원을 명시합니다. [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)는 5.1의 Boot 부모 POM 적용 예를 제공합니다.
- 이번에는 공지 목록 첫 페이지, 공지 1972와 FAQ 0944를 직접 GET으로 다시 확인했습니다(각 HTTP 200). FAQ는 새 패치가 나오면 백포팅으로 실행환경 패치 버전을 제공할 예정이라고 설명합니다. **11월 19일 공개된 두 권고**의 반영 버전·제공 일정이나 Boot 4 지원 조합은 위 자료에서 확인하지 못했습니다. 일반 방침을 개별 권고의 조치 약속으로 해석하거나 미조치로 단정하지 않습니다.

## POM에서 확인한 범위

- **스타터 빌드:** [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)의 [access](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.access/pom.xml#L6-L11)·[crypto](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.crypto/pom.xml#L6-L11)·[logging](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.logging/pom.xml#L6-L11)·[security](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Boot/org.egovframe.boot.starter.security/pom.xml#L6-L11)는 모두 `egovframe-rte-root:5.1.0`을 부모로 선언합니다. [루트의 Boot 전용 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L92-L93)은 `3.5.16`입니다. Maven 버전 `5.1.0`을 정식 릴리스의 근거로 쓰지 않습니다.
- **앱의 부모 선택:** [조회 당시 main의 README](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L152)는 루트에서 스타터용 Boot 아티팩트만 개별 관리한다고 설명합니다. 별도의 [앱용 부모](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/Parent/org.egovframe.boot.starter.parent/pom.xml#L5-L25)가 상속하는 [Spring의 배포 POM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-starter-parent/3.5.16/spring-boot-starter-parent-3.5.16.pom)은 다시 `spring-boot-dependencies:3.5.16`을 상속합니다. 스타터를 의존성에 추가하는 것만으로 앱이 이 부모를 상속하지는 않습니다.
- [센터 Maven의 `org.egovframe.boot:egovframe-boot-starter-parent:5.1.0`](https://maven.egovframe.go.kr/maven/org/egovframe/boot/egovframe-boot-starter-parent/5.1.0/egovframe-boot-starter-parent-5.1.0.pom)은 이전 대조에서 위 Beta 2 태그와 `main`의 앱용 부모 POM 양쪽과 일치했습니다(17,307바이트, SHA-256 `2da57d81e234c8ce1de1def3970299d71d5d49712bcd3fb6bb02d52052c46c34`). 앱별 버전과 적용 조건은 실제 의존성·구성에서 확인해야 합니다.

## 수정판과 지원 계열의 차이

| 구분 | Spring 공개 근거 | 댓글에서 구분할 점 |
| --- | --- | --- |
| 3.5.x 유지 | [6월 25일 3.5.16 발표](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now) · [지원 정책](https://spring.io/support-policy/) | 3.5.16은 3.5.x의 마지막 OSS 릴리스입니다. 마이너 계열은 OSS 최소 13개월, 구독 시 최소 25개월입니다. 메이저의 마지막 마이너인 3.5에 붙는 추가 5년은 Enterprise 전용입니다. |
| 11월 19일 두 권고 | [CVE-2026-59411](https://spring.io/security/cve-2026-59411/) · [CVE-2026-59414](https://spring.io/security/cve-2026-59414/) | 두 건 모두 3.5.0–3.5.17이 범위에 들고 3.5.18은 상용 전용입니다. 전자는 Cloud Foundry에 배포한 Servlet 기반 Actuator 앱에 자체 보안 구성을 임시 대안으로 제시합니다. 후자는 `EndpointRequest`·`PathRequest`에 대해 같은 대안을 제시하지 않습니다. |
| OSS 전환 | [4.0.11 종료 발표](https://spring.io/blog/2026/12/17/spring-boot-4-0-11-available-now) · [4.1.4](https://spring.io/blog/2026/12/17/spring-boot-4-1-4-available-now) · [4.2.1](https://spring.io/blog/2026/12/17/spring-boot-4-2-1-available-now) · [전환 가이드](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) | 두 권고의 OSS 수정판은 4.0.10·4.1.3입니다. 12월 17일에는 4.0.x OSS 지원이 끝났고 4.1.4·4.2.1이 정식 발표됐습니다. Spring의 전환 안내는 센터의 Framework 7·Servlet 6.1 조합 지원 확인과 별개입니다. |

## 지원표 변경 확인

2026-12-29 [Spring Boot 지원표](https://spring.io/projects/spring-boot#support)의 [공개 JSON](https://spring.io/page-data/projects/spring-boot/page-data.json)을 `--online --strict`로 대조한 결과 아래 네 계열의 일정은 모두 일치했습니다(`unchanged`). 종료 **월**만으로 특정 날짜까지 지원된다고 추정하지 않습니다. 예를 들어 4.0.x는 12월 말이 아니라 12월 17일에 종료가 발표됐습니다.

| 계열 | 최초 공개 | OSS 종료 | Enterprise 종료 |
| --- | --- | --- | --- |
| 3.5.x | 2025-05 | 2026-06 | 2032-06 |
| 4.0.x | 2025-11 | 2026-12 | 2027-12 |
| 4.1.x | 2026-06 | 2027-07 | 2028-07 |
| 4.2.x | 2026-11 | 2027-12 | 2028-12 |

저장소 루트에서 둘 중 하나를 선택합니다. 오프라인 입력은 비교 결과가 아니라 위 링크에서 저장한 원본 `page-data.json`입니다.

```sh
python3 -m tools.boot_watch --json page-data.json --strict
python3 -m tools.boot_watch --online --strict
```

- `--online`만 Spring 공개 JSON을 조회합니다. 3.5.x 이상 계열의 추가·누락, 최초 공개 월 또는 지원 종료 월이 달라지면 `drift`에 기준값과 관측값을 표시합니다. `status`는 `unchanged`(일치), `changed`(차이), `unknown`(조회·해석 불가)입니다. `--strict`는 차이와 미확인 모두 종료 코드 1을 반환합니다.
- 차이가 있으면 [전환 조건](../reviews/boot.md)과 Spring의 계열별 발표를 다시 대조한 뒤 이 표와 [관측 기준](../tools/boot_watch.py)을 함께 검토합니다. `unknown`은 원자료의 접근 가능 여부와 표 형식부터 확인합니다. 날짜 경과, 정책 문구, 개별 수정판·권고, 센터 공지나 이슈 답변은 자동으로 비교하지 않습니다.

## 게시 판단

[수정한 댓글 초안](issue-505.md)의 SHA-256은 `fff59fb932ab35b96f85879202857bdb9d81cf48df5734b4641da16ccb0fe083`입니다. [원문 고정값](../tools/submission.py)만 갱신했습니다. 이 문안에 대한 [결정 기록](document-reviews.csv)이 없어 `pending`입니다. [두 댓글 대조 명령](source-review.md)으로 원문과 검토 상태를 확인합니다.

- **중단:** 두 질문이 모두 해소됐거나 센터가 다른 논의로 통합했다면 #505에 게시하지 않습니다. 새 이슈로 반복하지 않습니다.
- **보류:** [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)가 닫히거나 잠겼을 때, 센터 공지·FAQ·답변을 확인할 수 없을 때, 지원표·발표·권고 또는 대상 릴리스의 변경을 아직 대조하지 못했을 때는 게시하지 않습니다. 한쪽만 해소됐다면 그 질문과 불필요한 배경을 삭제하고 다시 검토합니다.
- **게시 가능 조건:** 제출 직전 이슈가 열려 있고 잠기지 않았으며 공식 안내를 대조해도 질문이 남아 있어야 합니다. [원문 대조 절차](package.md)를 거쳐 `python3 -m tools.document_reviews check contribution/issue-505.md --require-approved`로 **최종 원문의 내부 동의**를 확인합니다. 제출자가 같은 SHA-256의 최종 문안과 공개 대상 `eGovFramework/egovframe-runtime#505` 댓글 한 건을 [별도로 승인](approval.md)하고 게시 직전 미리보기까지 일치할 때만 게시합니다.

### 2026-12-30 미착수 그룹 재실행

공개 상태를 다시 조회했다. 열림이고 공식 댓글 0건이다. 저장소에서 센터 문의의 접수·회신 근거를 찾지 못한 상태는 그대로다.
