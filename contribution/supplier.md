# 공급자에게 확인할 사항과 필요한 근거

**2026-12-29 KST · Phase 13-51 · 내부 검토용 · 미승인·미발송.** `egov.3` 후보와 4.3.2·5.1.0-Beta-2 두 계열 모두 보류(HOLD)입니다. 기술 담당자에게는 **어떻게 만든 어느 게시본인지**, [권리 담당자에게는](rights-request.md) **그 파일을 어떤 조건으로 전달할 수 있는지** 따로 확인합니다.

## Phase 14 · 57 · 2026-12-29 KST 회신과 다음 결정

**공개 이슈에는 답변이 없고, 비공개 회신 여부는 미확인입니다.** 22:50 KST 기준 [#503](source-review.md)·[#505](boot-review.md)의 공개 댓글은 각각 0건입니다. 두 이슈의 이력에도 직접 답변은 없습니다. 이 결과를 다른 문의 경로에 적용하지 않습니다.

- **저장소에서 확인한 범위:** [기존 센터 문의문 점검 기록](packet.md)은 미발송, [최종 승인 점검표](approval.md)는 미전달 상태입니다. [문서별 결정 이력](document-reviews.csv)은 헤더만 있어 두 댓글과 기존 문의문은 `pending`입니다. 이 이력은 내부 문안 검토용이지 발송·접수·회신 대장이 아닙니다. 아래 기술 문의와 [권리 문의](rights-request.md)도 초안이며, 이 자료에서 해당 질문에 대한 센터 회신 원문이나 접수 기록은 찾지 못했습니다. 메일함이나 비공개 문의 내역은 열람하지 않았습니다.
- **결정:** 새 댓글이나 문의를 보내지 않습니다. 담당자가 인용 가능한 회신 근거를 제공하면 발행 주체·일시·대상 게시본·질문별 답변 범위를 먼저 대조합니다. 4.3.2의 validation 조립·MVC 컴파일 입력과 5.1.0의 차수별 MVC 게시 이력은 아래 기준으로, 권리 조건은 별도로 검토합니다. 해결됐거나 이미 접수된 질문은 제외하고, 남은 문안도 별도 승인 전에는 보류합니다. 두 계열과 `egov.3` 모두 **HOLD**입니다.

## 실행환경 기술 문의 본문

**수신: 표준프레임워크센터 실행환경 빌드·배포 담당자님**

**제목: 실행환경 4.3.2의 validation 조립과 5.1.0 MVC 게시 이력 확인 요청**

안녕하세요. 공개된 실행환경 소스로 Maven 배포본을 다시 만들 때 사용할 입력을 확인하고 싶습니다. 아래 두 건은 실행환경 자체 모듈에 관한 질문입니다.

1. **4.3.2** — [실행환경 MVC](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41)가 참조하는 `org.egovframe.rte:spring-modules-validation:0.9`의 [게시 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)은 기존 클래스와 직접 컴파일한 클래스를 각각 어디에서 가져와 어떤 순서로 리소스와 합쳤나요? 한 방식만 사용했다면 그 방식만 설명해 주세요. `org.egovframe.rte:org.egovframe.rte.ptl.mvc:4.3.2`의 `RteFieldChecks`를 컴파일할 때 실제로 읽은 `FieldChecks.class`가 이 JAR의 것인지, 다른 입력이라면 어느 파일인지도 확인 부탁드립니다.
2. **5.1.0** — 첫 Beta와 Beta-2 모두 Maven 버전이 `5.1.0`입니다. `org.egovframe.rte:egovframe-rte-ptl-mvc:5.1.0`의 [POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.pom)·소스 JAR·기본 JAR은 각각 어느 차수에 게시됐나요? 각 차수의 게시 여부와 시각(시간대 포함), 실제 빌드 커밋을 부탁드립니다. 같은 주소에서 파일을 교체했다면 교체 전후 해시와 사유, 그대로 둔 파일을 구분해 주세요.

각 건에 대해 게시 파일별 SHA-256과 해당 입력·조립·컴파일·포장 명령을 연결하는 공개 기록의 고정 주소가 있으면 부탁드립니다. 일부만 공개할 수 있다면 확인 가능한 파일과 인용 범위만 알려 주셔도 됩니다. 감사합니다.

## 기술 회신에서 확인할 것 · 내부용

[12차 후보 검토](candidate.md)의 실행환경 대조와 [복원 실험](phase12.md)을 구분합니다. 아래 수치는 센터 회신이 아니라 질문을 고른 근거입니다.

| 대상 | 12차 관측 | 회신으로 연결할 근거 |
| --- | --- | --- |
| 4.3.2 · V43 → M43 | 원본 대상 28개 중 27개 대조, 전체 JAR 일치 0/27. 별도 [Ant와 `javac -g` 대조](../verification/runtime/validation/ant/inputs.md)에서 센터와 다른 209/418개 클래스의 경로가 같았습니다. [디버그 표만 다른 것은 14개](../verification/runtime/validation/options.md)입니다. | 원본 클래스 또는 컴파일 입력·도구 → validation 조립 순서와 결과 해시 → MVC가 선택한 클래스 경로와 해시. 조립 설명만 받으면 MVC 입력은 미확인입니다. |
| 5.1.0-Beta-2 · M51 | 31개 대조, 전체 JAR 일치 0/31. 버전 문자열로는 첫 Beta와 구별할 수 없습니다. | 게시 시점별 파일 해시 → 빌드 식별자·전체 커밋 → 명령과 포장 설정. 태그나 릴리스 날짜만 받으면 Maven 게시 이력은 미확인입니다. |

[기술 문의 본문](#실행환경-기술-문의-본문)에 Spring 자체 빌드 출처·README 제안([#503](source-review.md)), Boot 유지·전환 정책([#505](boot-review.md)), 고지·허가 질문을 합치지 않습니다. 아래 **기존 센터 문의문**은 #503과 겹치는 Spring MVC 사례로, 위 실행환경 두 건과 다른 문서입니다. 이후의 1–3순위는 반입·재빌드, 조치 이력·지원 안내, 배포 감시 확대 전에 각각 확인할 내부 목록이지 발송 순서가 아닙니다.

[공개 범위 검사](package.md)와 `tools.letter_review`는 위 본문과 권리 문의를 공개 대상으로 검증하지 않습니다. 기존 문의문의 결정이나 해시도 두 본문에 적용되지 않습니다. 최신 공지·문의 이력에서 해결됐거나 답변을 기다리는 항목은 제외합니다. 남은 질문이 없거나 경로를 확인할 수 없으면 중단합니다. 기술·권리 각각 **본문 한 건과 수신처 한 곳**의 공개 범위·최종 해시를 별도로 검토하고 [승인](approval.md)받기 전에는 전달하지 않습니다. 내부 표와 파일은 첨부하지 않습니다.

## 센터 문의문 사전 점검 · 2026-12-29 KST

**보류(HOLD) · 미승인·미발송.** 검토 대상은 [문의문](center-letter.md) 한 건입니다. SHA-256은 `ee09d71d4aa3c33be8f4f6f82c2a80e80c465c3da114055247e5ca9fc518569b`입니다. [#503 의견](issue-503.md)과 겹치므로 별도 문의를 진행하지 않습니다. 이 표와 아래의 다른 질문은 첨부물이 아닙니다.

### 이미 안내된 것과 남은 두 질문

[실행환경 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 [상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503)는 열림·잠금 없음, [댓글](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503/comments)은 0건이었습니다. [현재 README](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/main/README.md)에 [저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)이 있으므로 주소를 다시 묻지 않습니다. [공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)는 두 권고에 관한 계열별 발표입니다. 이 자료와 [관련 FAQ 0942](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000942)에서 아래 한 좌표의 빌드 기록이나 문서 제안에 대한 답은 확인하지 못했습니다. 모든 채널을 조사한 결과는 아닙니다.

1. **출처:** 게시 소스가 실제 컴파일 입력에 해당하나요? 기준 태그와 수정 커밋·패치 목록의 공개 주소가 있나요? 없다면 어디까지 인용할 수 있나요? 파일 위치만 안내받으면 출처는 계속 미확인입니다.
2. **문서 제안:** [버전 표](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L127-L154) 아래에 관리 버전에서 소스 JAR까지 찾는 예시만 제안해도 되나요? 제안이 가능해도 [기여 절차](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#기여하기)에 따라 대상 브랜치와 문서 확인 방법부터 논의합니다.

### 문의문 링크 7개와 대조할 파일

문의문의 GitHub 링크는 위 #503, [루트 POM의 BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514), 위 저장소 설정입니다. 세 주소 모두 HTTP 200이었고 행 번호는 고정 커밋의 원문에서 확인했습니다. `v5.1.0-Beta-2`의 [버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)은 추가 근거입니다. 아래 네 파일은 `org.springframework:spring-webmvc:6.2.19-egov.2`의 관리 버전과 배포본을 확인하는 순서입니다.

| 문의문 링크 | 파일 전체 SHA-256 |
| --- | --- |
| [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) | `693bb56729633747ea306f7e14bdd86596257c3dcfd02f018e37b9787b8a8195` |
| [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom) | `8d332953b7ab32b6e86079474d1d484bb8dfb70d9120fb0a19152350a51ee209` |
| [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar) | `e183b8fb7f70c0f74bd93e85c30401c7237053503c88d681f1301ecc6fd6d068` |
| [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar) | `9cc5a6646ba8d25bdf2f96c85e21c9c59cc5d7ebe0ac8a52ec912412f98bbc76` |

Python `http.client`의 비로그인 HTTPS GET에서 네 파일은 모두 리디렉션 없이 200이었고 위 해시와 일치했습니다. 기본 `curl`에서는 네 주소 모두 400이었습니다. [저장소 루트](https://maven.egovframe.go.kr/maven/)는 전자에서 200이어도 저장소 이름만 표시했고 [이전 대조](packet.md)에서는 403이었습니다. 루트를 목록이나 파일 존재의 근거로 쓰지 않습니다. BOM의 관리 항목, 모듈 POM의 Spring 원본 SCM 주소(`scm/tag` 없음), 두 JAR의 [DispatcherServlet 경로](source-review.md)는 확인했지만 어느 커밋으로 만들었는지는 알 수 없습니다.

### 재검토할 때의 중단 기준

- [ ] **중복:** [공지](https://egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6)·[FAQ](https://www.egovframe.go.kr/home/sub.do?menuNo=68)·[묻고 답하기](https://www.egovframe.go.kr/home/sub.do?menuNo=69), #503 답변과 최신 README를 다시 확인합니다. 해결됐거나 이미 답변을 기다리는 질문을 제외합니다. 남은 질문이 없으면 중단하고, 하나만 남아도 기존 두 질문 문안을 사용하지 않습니다.
- [ ] **경로:** [적용지원 안내](https://www.egovframe.go.kr/home/content/contentRead.do?menuNo=67&contentId=25)의 1차 지원은 FAQ와 묻고 답하기입니다. 세 페이지의 제목과 200 응답을 확인했습니다. FAQ는 조회용이고 대표문의메일은 비공개 보장 경로가 아닙니다. [문의 절차](proposal.md)에 따라 기존 #503과 별도 문의 중 한 곳만 검토합니다.
- [ ] **증빙:** `python3 -m tools.letter_review`로 문의문·보고서 원문과 위 표·[제안서](proposal.md)의 파일별 주소·해시를 오프라인 대조합니다. 별도로 일시·조회 환경·최종 주소·응답 상태와 [네 파일의 재조회 결과](source-review.md)를 기록합니다. 링크 오류·해시 변경·답변 범위 불명확 시 중단합니다.
- [ ] **결정:** `python3 -m tools.document_reviews check contribution/center-letter.md --require-approved`로 해당 판본의 [내부 결정](reviews.md)을 확인합니다. 미승인·철회·대상 변경 또는 [최종 승인](approval.md) 부재 시 중단합니다. 수신처·공개 범위와 최종 문안의 경로·해시를 다시 확인하고 PDF·ZIP·JAR·로그는 첨부하지 않습니다. 두 명령 모두 승인하거나 발송하지 않습니다.

## 1순위 — 어떤 소스로 만들었고 무엇을 다시 배포할 수 있나?

### 47 · 계열별 실제 빌드 입력 확인 · 두 계열 모두 보류(HOLD)

**4.3.2는 validation을 어떻게 조립해 MVC 컴파일에 넘겼는지, Beta-2는 같은 `5.1.0` 주소에 언제 어느 커밋의 결과를 게시했는지**가 먼저입니다. 아래는 내부 질문과 회신 기록 양식입니다. 발송 문안이나 첨부물이 아닙니다. [센터 문의문](center-letter.md)은 아래 S51의 Spring MVC 출처와 README 제안만 다룹니다.

#### 4.3.2 · 실행환경 빌드 담당에게 확인할 순서

비교 기준은 [v4.3.2-Final `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)입니다. 아래 값은 **센터 게시 파일 전체의 SHA-256**입니다. 태그가 곧 빌드 입력이라는 뜻은 아닙니다.

| 대상 | 원본 파일 | SHA-256 |
| --- | --- | --- |
| 실행환경 | [루트 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.root/4.3.2/org.egovframe.rte.root-4.3.2.pom) | `b27544cfdecd73b18422b8bdaae34601542f90ad40f1d9dbdba3b38b024efbe3` |
| V43 | [validation POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom) | `fe28d4e1a54b4c2472bec18014d5d0c2e2ef64948f87f4e360d41c2cf3e49df2` |
| V43 | [소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar) | `8d7be5db6905c216bccaf24043fcd8124e4652d8c9c548a5cc57d336c16b5c33` |
| V43 | [기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | `0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e` |
| M43 | [MVC POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2.pom) | `ffc6463990cd4d954931ade0a20c6245c83fe31938a42537d5bec7f2c58b7bb1` |
| M43 | [소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2-sources.jar) | `3890f3f08292a52bbaf2b193bf28923d9787d3654563b810e6b1a0cfc56fe444` |
| M43 | [기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.ptl.mvc/4.3.2/org.egovframe.rte.ptl.mvc-4.3.2.jar) | `400383d531467c826bf5a411a273fae92d0180e276f5734056952f8d6610882b` |

1. **V43 · `org.egovframe.rte:spring-modules-validation:0.9`** — Git에는 리소스만 있습니다. 기본 JAR의 클래스 418개를 기존 파일에서 가져왔나요, 직접 컴파일했나요, 두 방식을 섞었나요? 아래 ①–③에 따라 클래스와 리소스의 출처·조립 순서를 확인합니다.
2. **M43 · `org.egovframe.rte:org.egovframe.rte.ptl.mvc:4.3.2`** — `RteFieldChecks`를 컴파일할 때 같은 빌드에서 만든 0.9를 읽었나요, 별도 설치본을 읽었나요? 실제 모듈 선택·선행 설치 명령과 클래스 경로 순서, 선택된 JAR의 SHA-256 또는 클래스 디렉터리의 상대 경로별 SHA-256을 요청합니다. 같은 이름이 여러 곳에 있으면 **실제로 읽은** `org/springmodules/validation/commons/FieldChecks.class`의 출처와 해시를 확인합니다. [V43 안의 이 클래스](../artifacts/validation-inputs.md)는 `6d2c7b35fe57670dbb19986d5b762f3f03a8249a8c2dd7da5450b7c3fc9c8f82`입니다. 이 한 파일이 같아도 V43 전체를 사용했다고 보지 않습니다.

#### Beta-2 · 실행환경 배포 담당에게 확인할 게시 이력

**M51 · `org.egovframe.rte:egovframe-rte-ptl-mvc:5.1.0`** — 아래 관측본을 게시한 시각과 빌드에 사용한 전체 커밋은 무엇인가요? 첫 Beta와 Beta-2 각각에 대해 Maven 게시 여부를 확인합니다. 동일 주소에 다시 게시했다면 교체 전후의 파일별 해시·시각·사유와 빌드 기록의 고정 주소를 요청합니다. 일부 파일만 바꿨다면 유지한 파일과 그 최초 게시 건도 구분합니다.

| 대상 | 원본 파일 | SHA-256 |
| --- | --- | --- |
| 실행환경 | [루트 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-root/5.1.0/egovframe-rte-root-5.1.0.pom) | `f687c2a674d0436f02fe762e0d9034251d6c7894a0bd7d96870a78b0c78bc907` |
| M51 | [MVC POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.pom) | `ad9fa32acf4e56aaa13ea685afb0f9fb4a4c934663d13d893fceb84e25926df6` |
| M51 | [소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0-sources.jar) | `48a05a195f7ac9f763bae54de3486a0f54c1325e3a78aabb23e2971e9ed079b8` |
| M51 | [기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.jar) | `6b7bd0bbfd2a32aea4eba0a1e229873bbb4ac378b41b2e8fac408eb94449f512` |

- [첫 Beta `cd9938f5471a0f17afc8fbb234b15703f1d8f918`](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml)와 [Beta-2 `617153f5854ed707b93a3783f2b95743035460b1`](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml)의 Maven 버전은 모두 `5.1.0`입니다. [관측한 두 POM](../artifacts/build-environment.md)은 첫 Beta와 다르고 Beta-2와 같습니다. 그러나 [당시 main `89b47b26edfc57d2033fe04412ddd9e45960fd31`](../upstream/runtime.md)도 Beta-2와 트리가 같습니다. GitHub 릴리스 시각을 Maven 게시 시각으로 쓰거나 POM 일치로 커밋·재게시·정식 출시를 추정하지 않습니다.
- [MVC 소스 37개](../artifacts/source-comparison.md)는 Beta-2와 같습니다. [같은 컴파일 출력으로 두 번 포장](../artifacts/reproduction51.md)한 결과도 서로는 31/31 일치했지만 센터와는 각각 0/31입니다. 실제 JAR 플러그인·보관 도구 버전, 항목별 시각의 출처와 시간대, 파일 권한·열거 순서·압축 설정을 확인합니다. 센터 JAR의 값을 베껴 넣는 절차를 요청하지 않습니다.

#### Spring 빌드 담당 · 실행환경 MVC와 별개인 두 파일

**S43 · `org.springframework:spring-webmvc:5.3.39-egov.2`** — 다음 소스 JAR과 실제 컴파일 입력은 어떻게 다른가요? 5.3 기준 커밋부터 적용한 변경 순서와 빌드 명령을 확인합니다. `-egov.1`에서 시작했다면 이전 이력도 연결합니다.

| 원본 파일 | SHA-256 |
| --- | --- |
| [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.2/spring-framework-bom-5.3.39-egov.2.pom) | `b7955c0f50db65ceb32940e1a657c38a5e7e53f1d12788ed24dead9ab63fbe68` |
| [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/5.3.39-egov.2/spring-webmvc-5.3.39-egov.2.pom) | `3db1a242f45654c2fca2d91903c19447eacbaf8365a9bd1fa7edf60b93655eca` |
| [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/5.3.39-egov.2/spring-webmvc-5.3.39-egov.2-sources.jar) | `65117a20cf6273adfd37909fb029039ed95d567eb9b9545fe33b10140946535d` |
| [기본 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/5.3.39-egov.2/spring-webmvc-5.3.39-egov.2.jar) | `f912ee2aefef70621b718f01dd6a4cd57251060139dc3d0f16e52ba6985b1298` |

**S51 · `org.springframework:spring-webmvc:6.2.19-egov.2`** — 위 사전 점검의 네 파일과 실제 입력·6.2 수정 이력을 연결하는 기록이 있나요? [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)에서 다루는 출처 질문을 센터에 다시 보내지 않습니다. 두 계열의 BOM은 관리 버전 근거이지 실행환경 빌드에서 실제 읽은 의존성 목록이 아닙니다.

#### 중복을 뺀 회신 기록 양식 · 한 게시 건, 한 좌표씩

[문의 경로](packet.md)별 기존 답변과 대기 항목을 **좌표 + 파일 종류·해시 + 질문 항목**으로 먼저 대조합니다. 게시 이력은 시점도 구분합니다. 문서명이 달라도 같은 질문이면 한 곳에만 남깁니다. [고지·권리 요청](rights-request.md)의 소스 대응과도 겹치면 같은 근거를 참조합니다. 해결·대기 중인 부분을 빼고, 일부만 답한 경우에는 기존 경로에서 빠진 항목만 검토합니다. 남은 것이 없으면 중단합니다. V43·M43·M51을 #503이나 기존 문의문에 덧붙이지 않습니다. 새 문안은 [문서별 검토](reviews.md)와 [최종 승인](approval.md) 전까지 보류합니다.

```text
대상: V43 / M43 / M51 / S43 / S51 중 하나, 계열, group:artifact:version
게시: 최초 / 재게시 / 미게시 / 미확인, 일시·시간대, 이전 게시 건과 변경 사유
파일별: 역할(루트·BOM·모듈 POM·소스·기본 JAR), URL, 바이트 수, SHA-256, 빌드 식별자
소스: 저장소·기준 태그와 전체 커밋 → 적용 순서별 수정 커밋 또는 패치 URL·SHA-256 → 최종 입력
차이: 게시 소스에서 제외·교체·추가한 경로, 생성 입력 → 도구·옵션 → 출력 해시
빌드: 작업 시작 위치, 스크립트 판본, 준비·생성·컴파일·포장 명령(모듈·프로필·속성 포함)
환경: OS·아키텍처, 실행 JDK와 컴파일러, 빌드 도구·플러그인, 부모·BOM·실제 의존성의 버전과 해시
대상별: V43 조립 ①–③ / M43 선택된 클래스 경로 / M51 게시별 커밋·포장 설정 / S43·S51 수정별 대상 모듈·공지
근거: 발행 주체·회신일·공개 고정 주소, 인용·사용 가능 범위, 미확인 항목
```

같은 빌드 기록은 한 번만 적고 적용 파일과 예외를 명시합니다. 해당 없음·확인 불가·비공개를 구분합니다. 수정 목록 부재는 무수정이라는 답이 아닙니다. 공개 자료가 없다면 대체 근거와 인용 범위만 확인합니다. 비공개 소스·로그·인증 정보는 요청하지 않습니다.

#### 실행환경 기술 회신의 오프라인 대조

**제공된 회신 파일 없음 · 0/9 · HOLD.** 비공개 경로의 수신 여부는 알 수 없습니다. 원장에 보관한 두 루트 POM은 비교 기준이고, 회신으로 확인할 파일은 V43·M43·M51의 모듈 POM·소스 JAR·기본 JAR 각 3개입니다. 공급자가 확인한 내용만 아래 형식으로 옮깁니다. 태그·관측 시각·로컬 명령으로 빈칸을 채우지 않습니다.

```sh
mise exec python@3.12.16 -- python -B -m tools.supplier_reply
# 인용 가능한 회신을 받은 뒤에만 해당 JSON 경로를 지정
mise exec python@3.12.16 -- python -B -m tools.supplier_reply --input "$REPLY"
```

첫 명령은 미제공으로 종료 1입니다. 두 번째 명령도 부분 회신·불일치·중복 키·정해진 항목 외의 입력은 종료 1입니다. 종료 0은 아래 기록의 연결과 최종 파일 9개의 URL·크기·SHA-256이 원장과 맞는다는 뜻입니다. 링크에 접속하거나 명령을 실행하지 않습니다. 발행 주체·커밋·이전 게시본의 진위, 명령의 충분성, 재현 및 사용 권한은 따로 확인하므로 **종료 0도 HOLD**입니다.

| JSON 위치 | 필수 기록 |
| --- | --- |
| 최상위 | `issuer` 발행 주체, `origin` 회신 고정 주소, `replied_at` 회신 시각, `builds` 빌드별 객체, `files` 파일별 객체. 시각은 `2026-01-01T10:00:00+09:00`처럼 초와 시간대(`Z` 또는 명시적 오프셋)를 포함합니다. 주소는 계정·쿼리가 없는 공개 HTTPS 경로를 씁니다. |
| `builds`의 각 빌드 식별자 | `origin` 빌드 기록 고정 주소, `repository` 소스 저장소 주소, `commit` 실제 전체 커밋(소문자 16진수 40자리), `cwd` 작업 시작 위치, `commands` 순서대로 적은 명령 문자열 배열. 게시 건이 참조한 빌드만 기록합니다. |
| `files`의 각 원장 URL | V43·M43은 `4.3.2`, M51은 `Beta`와 `Beta-2`를 키로 둡니다. 값은 시간순 게시 건 배열입니다. 첫 Beta 미게시가 확인되면 `Beta`에 문자열 `unpublished`, 첫 Beta 파일을 교체 없이 유지했다면 `Beta-2`에 `retained`를 적습니다. 미확인이나 빈 배열은 어느 쪽도 아닙니다. |
| 게시 건 | `action` 최초 `initial` 또는 이후 `repost`, `published_at` 게시 시각, `bytes` 양의 정수, `sha256` 파일 전체 해시(소문자 16진수 64자리), `build` 빌드 식별자. 재게시에는 직전 건의 `previous_sha256`과 `reason` 사유를 추가합니다. 파일마다 차수를 이어서 대조하며 회신보다 늦은 게시나 시각 역전·중복은 허용하지 않습니다. |

#### 회신 후 검증 순서

회신 전에도 [게시 파일 11개 대조](../artifacts/changes.md#실행환경-기술-문의의-게시-파일-대조)로 V43·M43·M51과 두 루트 POM의 보관본을 공식 저장소와 비교할 수 있습니다. 관측 기록은 공급자 회신이나 재배포 승인으로 쓰지 않습니다.

1. **게시본 식별.** 실행환경은 [원장의 `runtime_comparisons`](../artifacts/build-inputs.json)에서 정확한 URL로, Spring은 [POM·BOM](../artifacts/poms.csv)·[소스](../upstream/sources.csv)·[기본 JAR](../artifacts/checksums.csv)에서 같은 좌표의 `found` 행으로 대조합니다. 당시 파일과 현재 파일을 섞지 않습니다. 해시 누락·불일치 시 기존 값을 보존하고 그 연결은 미확인으로 둡니다. `tools.letter_review`는 사전 점검의 S51 네 파일과 기술 표의 11개 파일(두 루트 POM 포함)을 오프라인으로 대조합니다. 공급자 회신을 검증하는 명령은 아닙니다.
2. **입력 확인.** 해당 게시본과 커밋·수정·명령을 연결한 답은 그 범위만 공급자 설명으로 기록합니다. 열람·인용과 내려받기·수정·빌드 권한을 나눕니다. 구독 자료 등 사용 권한이나 입력이 불명확하면 중단합니다. [재배포 판단](../artifacts/boundary.md)은 별도입니다.
3. **독립 재빌드.** [격리 절차](../artifacts/build-environment.md)에 따라 빈 작업 트리·전용 저장소 두 벌 A·B에서 각각 준비부터 포장까지 실행합니다. 기존 출력·센터 비교본을 결과에 섞지 않습니다. V43의 조립을 먼저 대조하고 M43이 실제 읽은 입력과 연결해 [원본에서 누락된 MVC](candidate.md)를 다시 만듭니다. M51은 게시 시점별로 저장소를 분리합니다. S43·S51은 실행환경 태그 대신 각각의 Spring 빌드 기록을 사용합니다.
4. **파일별 판정.** 클래스·리소스의 경로와 비압축 바이트, 매니페스트·내장 POM, ZIP 시각·권한·순서와 압축 차이를 구분합니다. POM·소스·기본 JAR 각각에서 **원본 = A = B**로 크기와 전체 SHA-256이 일치할 때만 해당 파일 재현으로 기록합니다. A = B만으로는 반복 일치입니다. 재포장·내용 일치나 일부 모듈의 재현으로 [전체 후보 보류](candidate-board.md)를 해제하지 않습니다.

### 별도 고지 확인

[MongoDB의 양쪽 고지 미발견](../upstream/notices.md)과 [SFTP의 JSch 사본](../upstream/notice-audit.md)은 [권리 문의 내부 선별표](rights-request.md)의 04·05·06에서만 다룹니다. [귀속 점검표](../upstream/attribution.md)의 빈칸을 빌드 설명이나 파일명으로 채우지 않습니다.

### 검증 모듈 0.9 — 어떤 입력을 어떤 순서로 합쳤나?

확인 대상은 [센터 POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)과 함께 게시된 **기본 JAR 475,072바이트, SHA-256 `0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e`**입니다. [4.3.2의 MVC 의존성](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41)을 따라 같은 빌드에서 만든 0.9에는 리소스 10개만 있어 `RteFieldChecks`의 상위 클래스가 없습니다. 센터 JAR을 의존성으로 쓰는 방법이 아니라 **그 JAR을 만드는 절차**가 질문입니다.

- [공개 포크의 `release-0_9`](../artifacts/validation-sources.md)와 센터 소스 JAR의 Java 314개는 줄바꿈을 맞추면 같습니다. [PavLab 보관본](../artifacts/fieldchecks.md)과 센터 기본 JAR은 클래스 418개가 바이트까지 같습니다. 서로 다른 두 비교로 어느 쪽이 실제 입력인지 고를 수 없습니다.
- [재컴파일 실험](../verification/runtime/recovery/README.md)에서 제공된 파서 소스를 쓰고 Git 리소스에 클래스를 보충하면 패키징이 원본 30/31에서 31/31로 바뀝니다. 클래스 경로·major는 418/418, 바이트는 **209/418**만 일치하고 `FieldChecks.class`도 다릅니다. 센터 클래스를 그대로 보충한 418/418은 재컴파일 결과가 아닙니다.

| 먼저 확인할 질문 | 요청할 공개 자료와 대조 방법 |
| --- | --- |
| ① 기존 클래스를 사용했나요? | 사용했다면 원본 저장소 URL·좌표·파일명·SHA-256과 추출 대상, 제외·교체한 경로 목록을 요청합니다. [클래스별 대조](../artifacts/fieldchecks.md)로 추가·삭제·변경을 구분합니다. 일부만 컴파일했다면 그 경로에만 ②를 적용합니다. |
| ② 직접 컴파일한 부분은 어떤 입력인가요? | 원본 전체 커밋 또는 소스 묶음의 해시, 게시 소스 JAR과의 차이, 적용 순서가 있는 수정 목록, 컴파일러·JDK·부트 클래스 경로·의존성 버전과 해시, 소스 묶음별 옵션과 명령을 요청합니다. `ValidWhenParser.g`와 `valang.jj` 각각에 대해 생성했다면 ANTLR·JavaCC 버전과 명령, 생성하지 않았다면 사용한 생성 Java의 위치와 해시를 확인합니다. 클래스 major 47·49와 포장 JDK 표기를 구분합니다. |
| ③ 어느 리소스를 마지막에 넣었나요? | 위 두 경로 모두 작업 시작 디렉터리, 복사·덮어쓰기 순서와 조립 스크립트 판본, 실제 실행 명령, 매니페스트·내장 POM·ZIP 시각과 권한 설정, 게시일과 결과 해시를 요청합니다. [리소스 10개](../artifacts/validation-inputs.md) 전부를 대조합니다. 특히 `META-INF/valang.tld`의 `codebase` 본문 선언은 소스 JAR의 `None`이 아니라 Git·기본 JAR의 `empty`입니다. |

**V43 → M43 대조:** [조립 영수증과 MVC 호출 확인](../verification/runtime/fieldchecks/README.md)처럼 조립한 JAR, 그 안의 클래스별 해시, MVC 컴파일 입력과 `RteFieldChecks`·`RteGenericValidator` 출력을 순서대로 연결합니다. 이전 조립본 `b3c06ac97846a959057ab1ae196ee5f534ff9f7acb5a3f2373a351b4bc9f50a8`은 V43과 다릅니다. 상속·호출 성공은 호환성 관측일 뿐입니다. 기존 클래스 재사용이 확인돼도 조립 재현과 그 클래스의 소스 재컴파일은 따로 기록합니다.

### [#503 사례](source-review.md) 답변을 판독하는 기준

- Maven 경로나 `DispatcherServlet.java` 일치만 확인되면 **소스 조회**에만 사용합니다. [Spring 원본 태그](../upstream/framework.md)는 비교 기준이지 센터가 사용한 기준 태그라는 증거가 아닙니다. `6.2.19-egov.2`의 [소스 JAR](../upstream/sources.csv)과 [배포 JAR](../artifacts/checksums.csv)은 [각각의 SHA-256](proposal.md)으로 식별합니다. 공개 이력이 없다면 답변에서 허용한 인용 범위만 기록하고 생성 파일·추가 입력과 재배포 권한은 별도로 확인합니다.
- **README 제안**은 위 출처 질문과 따로 처리합니다. 조회 예시를 제안해도 된다는 답변은 빌드 근거도 PR 제출 승인도 아닙니다. [대상 브랜치와 문서 확인 방법](readme-change.md)은 #503에서 먼저 협의합니다.
- 계열별 조치 목록은 **센터 발표**로 기록합니다. 본문의 `CVE-2026-47884`와 `CVE-2026-47890` 각각에 대해 수정 커밋 또는 패치 → 대상 모듈 → 배포 버전이 연결돼야 해당 모듈의 변경 내역으로 인용합니다. 두 수정이 모두 `spring-webmvc`에 있다는 전제로 묻지 않습니다.
- #503·센터 공지·FAQ에서 답한 항목은 문의 대상에서 뺍니다. **같은 질문을 #503과 센터에 중복 발송하지 않습니다.** 답변 대기 중인 항목은 [별도 문의](center-letter.md)로 옮기지 않습니다.

MVC 답변을 다른 모듈에 일괄 적용하지 않습니다. 다음 대조 대상은 [관리 좌표](../artifacts/coordinates.csv)의 `spring-security-web`(5.8.16 / 6.5.11), `spring-integration-core`(5.5.20 / 6.5.10) 각 `-egov.2`입니다. 같은 빌드 기록을 쓰려면 대상 모듈과 결과 해시가 각각 명시돼야 합니다. [출처 단서](../upstream/origins.md)의 리비전 일치나 [세 파일 대조](../upstream/pairing.md)는 이 기록을 대신하지 않습니다.

## 2순위 — 어느 계열에 무엇을 안내할 수 있나?

- **Micrometer `CVE-2026-40984`** — [공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944) 양쪽에 있는 4.3.2와 달리, 5.1.0-Beta-2는 FAQ에만 있습니다. 이 행의 적용 계열·차수와 실제 대상 모듈은 무엇인가요? 계열과 CVE를 명시한 센터 정정 공지로 [74행과 75행의 차이](../history/reconciliation.md)를 다시 대조합니다. [micrometer-core 1.15.12-egov.2](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2.pom)의 관리 사실과 수정 반영은 별개입니다. 후자는 해당 수정과 배포 파일을 연결한 근거가 필요합니다. 정정 전에는 공지 기준을 유지하며 미조치로도 세지 않습니다.
- **Boot 3.5.16** — [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 [CVE-2026-59411](https://spring.io/security/cve-2026-59411/)과 [CVE-2026-59414](https://spring.io/security/cve-2026-59414/) 각각에 대해 센터 스타터의 적용 조건·대응 지침·반영 버전은 무엇인가요? [스타터 부모 대조](boot-review.md)와 별도로 권고별 센터 안내와 배포 좌표가 필요합니다. 4.x 전환은 실행환경·스타터·Boot·외부 WAS 지원 조합이 명시된 호환표로 확인합니다. 한 권고의 임시 대응이나 계획 일정을 다른 권고의 조치 근거로 쓰지 않습니다.

## 3순위 — 새 배포와 같은 좌표의 교체를 어떻게 구분하나?

[변경 감시 기록](../artifacts/changes.md)에서 [Framework](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/maven-metadata.xml)·[Security](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/maven-metadata.xml)·[Integration](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/maven-metadata.xml)·[Batch](https://maven.egovframe.go.kr/maven/org/springframework/batch/spring-batch-bom/maven-metadata.xml) BOM과 [spring-core](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/maven-metadata.xml)의 버전 목록은 404였지만 고정 POM 7개와 JAR 2개는 일치했습니다. **공식 버전 목록의 대체 주소와 동일 버전 재게시 정책은 무엇인가요?** 좌표·게시일이 있는 공식 목록과 파일별 공급자 체크섬 또는 서명, 교체 시 이전·이후 해시와 사유가 명시된 공지를 대조합니다. 목록 404는 개별 파일 부재나 신규 버전 없음의 근거가 아닙니다.

## 답변이 없거나 일부만 확인될 때

공개 답변의 날짜·영구 링크와 정확한 계열·좌표를 해당 [원본 근거](../artifacts/provenance.md) 또는 [권고별 검토](../reviews/README.md)에 연결합니다. 파일별 404·410과 조회 오류·캐시 누락은 [조회 기준](../artifacts/README.md)에 따라 구분하고 해시가 다르면 [기존 값](../artifacts/integrity.md)을 보존합니다. 원본이나 권리가 불명확하면 [반입과 재배포](../artifacts/boundary.md)를 보류합니다. 답변이 다루지 않은 범위는 미확인으로 남기며 이 문서에서 별도 판정이나 승인을 기록하지 않습니다.
