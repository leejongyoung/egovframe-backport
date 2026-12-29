# 센터 검토용 종합 기술보고서와 내부 인계 묶음

**2026-12-29 KST · 미승인·미발송.** [센터 문의문](center-letter.md)은 Spring MVC 한 좌표에 관한 질문 두 건입니다. [문서별 이력](document-reviews.csv)에 이 문의문의 결정이 없어 `pending`입니다. [#503 의견](issue-503.md)과 질문이 겹치므로 두 문안을 함께 사용하지 않습니다.

`center-technical.pdf`는 [소스 조회 한 쪽 안내](../tools/center_report.py)와 달리 배포 근거, 정상 기능 시험과 재빌드의 차이, 공급자에게 확인할 사항을 A4 세 쪽에 담은 별도 초안입니다. 문의문은 어느 ZIP에도 넣지 않으며 두 ZIP 모두 외부로 보내지 않습니다.

## 1. 보고서 인쇄

저장소 루트에서 Python 3.12 이상, Chrome 또는 Chromium, 한글 글꼴을 사용합니다. 브라우저를 찾지 못하면 `report`에 `--chrome`으로 실행 파일을 지정합니다. [인쇄 도구](../tools/report_pdf.py)는 임시 프로필을 사용합니다. 원문 조회나 Java 시험을 다시 실행하지 않습니다.

```sh
python3 -m tools.review_packet report --output build/phase6/center-technical.pdf
```

- **1쪽 · 배포 근거:** [잠금 명세](../artifacts/integrity.md)를 대조하고 관리 좌표와 파일별 관측값에서 범위와 SHA-256을 읽습니다. [소스 조회 예시](source-review.md)의 두 JAR이 바뀌었다면 이전 문안을 그대로 쓰지 않습니다.
- **2쪽 · 검증 범위:** 2026-12-29에 확인한 [한 실행의 결과](../verification/summary.md)와 [공통 시험 JAR 대조](../verification/parity.md)를 인용한 기록입니다. 13개 조합 211건은 반복 실행을 포함하며 이후 실행으로 자동 갱신하지 않습니다. [4.3.2 부분 빌드](../artifacts/build-environment.md)의 차이는 별도 관측입니다. 다른 실행을 인용하려면 같은 실행의 시험·영수증·의존성 근거를 다시 확인하고 문안도 함께 바꿉니다.
- **3쪽 · 확인 요청:** [공지·FAQ](../history/reconciliation.md)의 차이를 다시 대조하고 [공급자 질문](supplier.md) 중 소스·권리, 검증 모듈 조립, 적용 계열과 Boot 지원 범위를 구분합니다. [README 제안](readme-pr.md)은 소스 조회 예시만 다룹니다.

`center-technical.pdf.json`은 인쇄에 사용한 문안과 PDF 각각의 크기 및 SHA-256을 적은 **로컬 대조 기록**입니다. PDF와 함께 신뢰할 수 있는 위치에 보관합니다. 인쇄 시각·브라우저·글꼴 등에 따라 PDF 바이트가 달라질 수 있습니다. 다시 인쇄하면 이전 기록을 대체하므로 다른 판본은 별도 디렉터리에 둡니다.

## 2. 문의문과 세 쪽 보고서 대조

[문의문](center-letter.md)과 [보고서 원문](../tools/review_packet.py)·인쇄본은 같은 좌표의 조회 방법과 두 질문의 취지를 공유하지만 **서로 대신할 수 없습니다.** 보고서는 문의문의 첨부물이 아닙니다. 특히 [실행환경 자체 MVC `egovframe-rte-ptl-mvc:5.1.0`의 빌드 커밋](supplier.md)은 두 문서 모두에서 묻지 않습니다.

| 대조한 항목 | 일치하는 내용과 차이 |
| --- | --- |
| 제목과 근거 계열 | 제목의 5.1은 계열입니다. [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503) 본문의 `5.1.0` 전체가 아니라, 문의문 본문과 1쪽 예시 모두 `v5.1.0-Beta-2`의 `org.springframework:spring-webmvc:6.2.19-egov.2` 한 건입니다. 실행환경 태그는 Spring 자체 빌드의 소스 태그가 아닙니다. |
| 버전과 파일 | 문의문의 [루트 POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)은 가져오기 선언입니다. 실제 [버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)은 1쪽에 따로 있습니다. [BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) → [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom) → [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)과 [기본 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar) 순으로 구분합니다. 기존 [저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L215)과 #503까지 문의문 링크 7개 모두 1쪽에 있습니다. |
| 근거의 차이 | 문의문의 SCM 주소는 [모듈 POM 기록](../artifacts/poms.csv)의 [Spring 원본](https://github.com/spring-projects/spring-framework)입니다. 1쪽은 두 JAR의 SHA-256과 `DispatcherServlet` 파일 대응, 매니페스트에서 소스 커밋을 찾지 못한 점을 다룹니다. 네 Maven 파일은 별도 HTTPS GET에서 모두 200이었고 SHA-256은 POM·[소스](../upstream/sources.csv)·[기본 JAR](../artifacts/checksums.csv) 기록과 일치했습니다. 같은 빌드에서 나온 파일이라는 증명은 아닙니다. |
| 미해결 ① · 3쪽 01 | 소스 JAR이 실제 빌드에 쓰인 소스인가? 기준 태그와 수정 커밋 또는 패치 목록의 공개 주소는 어디인가? **자료가 없을 때 소스 JAR을 어디까지 인용할 수 있는지**는 문의문만 묻습니다. 패치 순서·생성 소스·도구·결과 해시와 수정분 재배포 조건은 보고서만 묻습니다. |
| 미해결 ② · 1쪽 제안과 3쪽 01 | [버전 표](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L127-L154) 아래에 관리 버전과 소스 조회 방법만 추가하는 문서 PR을 제안해도 되는가? 문의문은 가능하다면 #503에서 대상 브랜치와 문서 확인 방법을 먼저 협의하겠다는 뜻입니다. [적용 시험](readme-change.md)은 이 협의를 대신하지 않습니다. 저장소 설정 반복, 코드·의존성 변경, #503 전체 해결을 제안하지 않습니다. |

**보고서에만 있는 숫자와 질문**은 다음처럼 읽습니다. 문의문에 옮기지 않습니다.

- **1쪽:** 태그 4개의 중복을 뺀 관리 좌표 334개 = POM 전용 BOM 12개 + JAR 쌍을 확인한 모듈 322개입니다. 설치 수가 아닙니다.
- **2쪽:** 한 실행의 조합 `7 + 2 + 2 + 2 = 13`, 반복 포함 시험 `7×27 + 2×3 + 2×6 + 2×2 = 211`입니다. 두 계열의 공통 시험 JAR은 조합당 23개·25개이며 Maven과 Gradle 대조는 다섯 쌍입니다. 배포 근거 대조는 각각 17개·19개로 나머지 각 6개는 범위 밖입니다. 이 산술 대조는 원시 시험 재집계가 아닙니다.
- **2쪽과 3쪽 02:** 4.3.2의 `spring-modules-validation 0.9` 부분 빌드에서 `FieldChecks.class`가 없었던 차이입니다. 센터의 원본 입력·파서 생성·조립 명령을 확인해야 하며 소스 누락으로 단정하지 않습니다.
- **3쪽 03·04:** 11월 추가 조치의 실행환경·CVE 쌍은 [공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 74행, [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944) 75행입니다. `CVE-2026-40984`는 4.3.2에서는 양쪽에, 5.1.0-Beta-2에서는 FAQ에만 있습니다. 적용 차수·모듈은 미확인입니다. Boot 3.5.16 유지 시 `CVE-2026-59411`·`CVE-2026-59414` 각각의 적용 조건과 4.x 전환 시 지원 조합은 [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505)의 별도 질문입니다.

### 기술 문의를 나누는 기준

**4.3.2 빌드를 막는 질문은 검증 모듈의 조립 방법입니다.** `RteFieldChecks`는 이 모듈을 사용하는 쪽입니다. 이름에 MVC가 들어가더라도 아래 세 건은 빌드 입력과 답변을 확인할 담당이 다릅니다. [질문별 요청 자료와 판독 기준](supplier.md)을 먼저 적용합니다.

| 확인할 대상 | 기존 문서가 다루는 범위 | 미해결일 때 검토할 경로 |
| --- | --- | --- |
| 4.3.2 `org.egovframe.rte:spring-modules-validation:0.9` | 종합보고서 2쪽의 부분 빌드와 3쪽 02의 조립 질문뿐입니다. [공개 소스 재컴파일과 센터 클래스 보충의 차이](../verification/runtime/recovery/README.md)는 별도 근거입니다. | [묻고 답하기](https://www.egovframe.go.kr/home/sub.do?menuNo=69)에서 `spring-modules-validation`, `FieldChecks`와 계열로 기존 답변부터 찾습니다. 별도 문의가 필요하면 **4.3.2 검증 모듈의 클래스 입력과 조립 절차**로 한정하고 실행환경 빌드 담당 확인을 요청합니다. |
| 실행환경 `org.egovframe.rte:egovframe-rte-ptl-mvc:5.1.0` | 문의문·종합보고서 모두 이 JAR의 게시 이력을 묻지 않습니다. 2쪽의 4.3.2 MVC 의존성 링크는 이 배포본의 근거가 아닙니다. | [센터 적용지원](https://www.egovframe.go.kr/home/content/contentRead.do?menuNo=67&contentId=25) 절차에서 별건으로 **게시 파일별 빌드 커밋**을 배포 담당에게 확인합니다. Beta 이름 대신 파일 해시로 특정합니다. |
| Spring `org.springframework:spring-webmvc:6.2.19-egov.2` | 문의문 두 질문과 종합보고서 1쪽·3쪽 01의 공통 사례입니다. [한 쪽 안내](../tools/center_report.py)와 [README 제안](readme-pr.md)은 조회용입니다. | 기존 [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503)을 먼저 확인합니다. 소스 조회와 실제 수정 이력을 구분하며, 별도 센터 문의와 중복하지 않습니다. |

첫 두 건은 **외부 문안이 없는 내부 질문**입니다. 기존 [문서별 검토 대상](reviews.md) 일곱 건의 결정으로 대신할 수 없습니다. 해당 문의를 새로 검토할 때는 공개 근거와 남은 질문만으로 문안을 따로 확정하고 검토 대상에 포함하기 전까지 중단합니다. 세 쪽 보고서나 이 표를 그대로 보내지 않습니다.

### 발송 전 중단 조건과 결정 기록

[실행환경 문의 안내](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#문의)와 [센터 적용지원 안내](https://www.egovframe.go.kr/home/content/contentRead.do?menuNo=67&contentId=25)를 기준으로 합니다. 대조일에 [#503 상태](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503)는 열림·댓글 0건이었습니다. 전체 FAQ나 다른 경로에도 답이 없다는 뜻은 아닙니다.

1. **질문별로 중복을 거릅니다.** [#503 본문과 댓글](https://github.com/eGovFramework/egovframe-runtime/issues/503), [최신 README](https://github.com/eGovFramework/egovframe-runtime/blob/main/README.md), 센터 공지와 [FAQ](https://www.egovframe.go.kr/home/sub.do?menuNo=68)를 다시 읽습니다. [답변 기준](supplier.md)에 따라 해결된 부분과 이미 답변을 기다리는 질문을 뺍니다. 조회 예시가 이미 있으면 ②도 뺍니다. 남은 질문이 없으면 중단합니다.
2. **경로를 하나만 고릅니다.** 공개 논의는 [#503 의견](issue-503.md)으로, 별도 센터 문의가 필요한 경우에만 [묻고 답하기](https://www.egovframe.go.kr/home/sub.do?menuNo=69) 등 [문의 절차](proposal.md) 한 곳에서 검토합니다. 적용지원 안내의 `egovframesupport@gmail.com`은 대표문의메일이지 비공개 보장 채널이 아닙니다. 내부 자료·JAR을 첨부하지 않으며 PDF는 수신처와 최종 파일을 별도 심사합니다.
3. **선택한 문안의 근거를 다시 확인합니다.** 문의문 링크 7개를 로그인 없이 열고 최종 목적지를 확인합니다. Maven 네 파일의 SHA-256을 [BOM·모듈 POM 기록](../artifacts/poms.csv)과 [두 JAR의 기록](proposal.md)에 대조하고 [소스 안의 예시 경로](source-review.md)도 확인합니다. 조회 실패나 내용·해시 차이가 있으면 중단합니다. 과거의 HTTP 200이나 오프라인 검사 통과로 대신하지 않습니다.
4. **결정을 구분합니다.** 질문을 줄여도 새 문안입니다. [문서별 검토](reviews.md)에서 해당 경로·SHA-256의 최신 결정이 `approved`가 아니거나 [최종 승인](approval.md)이 없으면 보내지 않습니다. 제출자는 UTC 시각·결정자·수신처와 공개 범위·대상 경로와 전체 해시·결정과 이유를 비공개로 남기고 실제 전달 결과와 구분합니다. 문안·근거·수신처가 달라지거나 승인이 철회되면 중단하고 다시 검토합니다.

### 오프라인으로 판본 확인

```sh
python3 -m tools.letter_review
python3 -m tools.letter_review --pdf build/phase6/center-technical.pdf
python3 -m tools.document_reviews history contribution/center-letter.md
python3 -m tools.document_reviews check contribution/center-letter.md --require-approved
```

[대조 도구](../tools/letter_review.py)는 문의문의 문구·좌표·링크 역할, 문의 절차의 주소와 중단 조건, 보고서 1·3쪽의 공통 근거와 질문을 검사합니다. 문의문 SHA-256은 `ee09d71d4aa3c33be8f4f6f82c2a80e80c465c3da114055247e5ca9fc518569b`입니다. 문의문 또는 보고서 HTML의 값이 다르면 기준값만 바꾸지 말고 변경된 주장과 근거부터 다시 검토합니다. 마지막 명령은 미승인 상태에서 종료 코드 1을 반환합니다. 판본 대조와 달리 **내부 결정**을 확인하는 명령입니다.

첫 명령은 PDF를 읽지 않습니다. `--pdf`는 인쇄 기록과 Chromium이 직접 적은 ASCII URI를 추가로 대조합니다. 대조한 PDF의 SHA-256은 `50cde2fe3dff5f8c0f549fb06a1542cbb20e1b9bd8c4f24c25f2ccc599d2060e`입니다. 링크 주석 33개에 중복을 뺀 목적지 28개가 있었습니다. 같은 링크가 줄바꿈으로 나뉠 수 있으므로 재인쇄본의 주석 수를 고정하지 않습니다. 다른 PDF 구조는 판독하지 못할 수 있습니다. URI 대조만으로 화면의 클릭 영역·본문·숨은 동작을 검증할 수 없습니다. 위 네 명령 모두 웹 조회·승인 기록 변경·발송을 하지 않습니다.

### 보관본과 공식 주소 재대조 · 2026-12-29 KST

- 위 해시의 PDF를 PDFKit으로 읽어 1쪽의 Spring 좌표, 2쪽의 `FieldChecks.class`, 3쪽의 0.9 파서 생성·조립 질문을 확인했습니다. 쪽별 주석은 15·9·9개입니다. 본문에서 `egovframe-rte-ptl-mvc`는 찾지 못했습니다. 문의문 해시도 위 값과 같았습니다.
- PDF의 서로 다른 URI 28개를 로그인 없이 HTTPS GET으로 조회했습니다. 줄 번호 등 `#` 뒤 부분은 서버에 보내지 않았습니다. **27개는 200, 1쪽의 [Maven 루트](https://maven.egovframe.go.kr/maven/)는 403**이었습니다. 저장소 설정 주소를 파일 목록 조회 링크로 안내하지 않습니다. PDF는 이 링크의 용도와 표시를 다시 검토하기 전까지 전달하지 않습니다. 문의문 링크 7개는 모두 200인 쪽에 포함됩니다.
- PDF의 고정 Maven 파일 7개(검증 모듈 3개·Spring 4개)와 PDF 밖의 [실행환경 MVC POM](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.pom)·[소스](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0-sources.jar)·[기본 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/egovframe-rte-ptl-mvc/5.1.0/egovframe-rte-ptl-mvc-5.1.0.jar)은 모두 200이었고 SHA-256이 [실행환경 파일 원장](../artifacts/build-inputs.json)과 위 Spring 파일별 기록에 각각 일치했습니다. 루트의 403과 구분합니다.
- 별도로 적용지원·FAQ 목록·묻고 답하기는 각 포털 페이지 제목과 200 응답을 확인했습니다. 최신 README와 #503 API도 200이었습니다. **주소가 열린다는 확인이지 질문 접수·답변·승인이 아닙니다.**

## 3. 내부 검토 묶음 만들기

[기존 검토용 ZIP](package.md)이 이미 있다면 첫 명령을 생략합니다. 원문 다섯 건과 `SHA256SUMS`로 구성한 기존 ZIP은 바꾸지 않습니다.

```sh
python3 -m tools.submission --output build/phase5/submission.zip
python3 -m tools.review_packet pack --submission build/phase5/submission.zip \
  --pdf build/phase6/center-technical.pdf --output build/phase6/review-packet.zip
```

| 내부 묶음의 전체 목록 | 대조 기준 |
| --- | --- |
| `submission.zip` | [공개 범위 검사](../tools/publication.py)와 기존 ZIP 전체 바이트 대조를 통과한 원본 |
| `readme-pr.md` | ZIP 밖의 [PR 문안](readme-pr.md). 공개 범위와 [인계 도구](../tools/review_packet.py)에 고정한 별도 SHA-256 대조 |
| `center-technical.pdf` | 현재 문안 및 보관한 인쇄 기록과 일치하는 종합보고서 |
| `manifest.json` | 내부 검토 용도, 위 세 파일의 역할·바이트 수·SHA-256 |

같은 입력 바이트라면 순서·이름·시각·권한까지 같은 묶음이 만들어집니다. 검토 이력, 로컬 경로, 인쇄 기록, 원본 JAR, 시험 로그, 인증 정보는 넣지 않습니다. 문의문은 공개 범위만 함께 검사합니다. 문안이나 근거가 달라지면 기존 값을 덮어쓰지 말고 차이를 확인합니다. PR 문안은 공개할 범위와 최종 바이트를 다시 확인한 뒤에만 별도 기준값을 갱신합니다.

## 4. 받은 묶음 대조하기

검증할 때는 **다시 인쇄하거나 묶음을 새로 만들지 않습니다.** 동일 버전의 신뢰하는 작업 사본에서 원본 ZIP, 보관한 PDF와 인쇄 기록을 기준으로 사용합니다. 받은 묶음에서 기준 파일을 꺼내지 않습니다.

```sh
python3 -m tools.review_packet pack --submission build/phase5/submission.zip \
  --pdf build/phase6/center-technical.pdf --verify build/phase6/review-packet.zip
```

수신본을 풀거나 그 안의 목록을 신뢰하지 않고 다시 구성한 전체 바이트와 비교합니다. 원문·목록 동시 변경, 재압축, 추가 파일과 후행 데이터도 불일치입니다. 실패하면 사용을 중단하고 입력 판본부터 확인합니다. 기준 파일까지 함께 바뀌면 자체 대조만으로 진위를 판단할 수 없습니다.

**해시 일치는 서명이나 공개 동의가 아닙니다.** [문서별 검토](reviews.md)와 [최종 승인 점검](approval.md)을 대신하지 않습니다. PDF의 쪽 나눔·한글·표·링크 목적지, 문서 속성·숨은 첨부, 개인정보와 비공개 정보 유무는 최종 파일에서 사람이 확인합니다. 이 명령은 검토 상태를 바꾸거나 자료를 보내지 않습니다.
