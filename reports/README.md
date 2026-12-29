# 오프라인 공개 권고 검토 화면

저장소 루트에서 Python 3.12 이상으로 실행한 뒤 `build/reports/index.html`을 브라우저로 연다. 별도 서버나 패키지가 필요 없다.

```sh
python3 -m tools.report --output build/reports/index.html
python3 -m tools.report --summary
```

첫 명령은 [신규 권고](../advisories/egov.3.csv)와 [이전 권고](../advisories/prior.csv)를 [카탈로그 검사](../tools/catalog.py)에 통과시킨 후 [계열별 근거와 검토 상태](../reviews/README.md)를 대조해 단일 HTML을 만든다. 검색과 필터는 브라우저 안에서 동작한다. 자바스크립트를 꺼도 검토 현황·전체 목록·상세 근거를 읽을 수 있다. 폰트나 스크립트를 내려받지 않으며, 외부 근거 링크를 직접 열 때만 인터넷 연결이 필요하다. 새 권고 대기열이나 실제 배포 시스템을 조회하지 않는다.

두 번째 명령은 실행환경·제품별 집계와 상태별 검토 건수를 Markdown으로 표준 출력에 쓴다. [Catalog 작업](../.github/workflows/catalog.yml)은 두 옵션을 함께 사용해 작업 요약을 남기고, HTML과 [담당 범위·검토 대기열](../reviews/README.md#담당자별로-나눠-보기), [관리 목록 SBOM](../sbom/README.md)을 `catalog-review` 산출물로 14일간 보관한다. 사이트로 게시하거나 저장소에 다시 쓰지 않는다.

## 소스·라이선스 근거 현황판

공개 권고와 별도로 [모듈 출처](../upstream/origins.md)와 [고지 자료](../upstream/attribution.md)를 좌표별로 확인한다. [원본 캐시](../upstream/cache.md)를 `--all`로 준비했으면 저장소 루트에서 다음 명령을 실행한다.

```sh
python3 -m tools.attribution --repository build/phase3/maven --output build/phase4/attribution.csv
python3 -m tools.evidence_board --attribution build/phase4/attribution.csv \
  --output build/phase5/evidence.html --rights-output build/phase6/rights.csv
```

`build/phase5/evidence.html`을 열어 태그, 리비전 근거, POM 선언과 고지 파일 구분을 조합한다. 예를 들어 `v5.1.0-Beta-2`를 고르고 `spring-webmvc`를 검색한 뒤 항목을 열면 모듈 좌표와 출처를 대조할 수 있다. ‘양쪽 모두 미발견’은 바이너리와 소스 JAR 모두에서 `LICENSE`·`NOTICE` 파일명이 발견되지 않았다는 뜻이다. 조사 실패나 라이선스 위반 판정과는 다르다. [수동 수집 작업](../.github/workflows/evidence.yml)도 `release-evidence`에 이 HTML을 포함한다.

`--rights-output`을 지정하면 같은 근거로 [모듈별 재배포 검토표](../upstream/rights.md)를 함께 만든다. 개인별 승인 여부나 법적 결론을 나타내는 자료는 아니다.

![공식 모듈 322개의 리비전·POM·JAR 고지 대조 화면](evidence.png)

검증 프로젝트의 시험 의존성이 어떻게 바뀌었는지는 [SBOM 시점 비교 화면](../sbom/history.md#브라우저에서-시점-비교)에서 확인한다.

## 핵심 후보 검토 현황

상단의 두 진행 막대와 제품별 현황은 필터와 관계없이 **전체 핵심 후보**를 보여 준다. 같은 CVE라도 두 계열이 모두 후보이면 각각 검토하므로, 고유 CVE 38개에서 `4.3.2`의 31건과 `5.1.0-Beta-2`의 38건을 더한 **69건**이 분모다. [Framework](../reviews/framework.md) 35건, [Security](../reviews/security.md) 8건, [Integration](../reviews/integration.md) 26건이다. 제품별 대기·검토 중·확인 필요·검토 완료·보류도 이 검토 단위로 센다.

- **조건·확인 사항 정리**: 해당 계열에 공개 권고의 사용 조건과 담당자가 확인할 자료를 적은 건수다. 근거가 누락되거나 계열이 맞지 않으면 보고서 생성이 중단된다.
- **담당자 검토 완료**: [상태 기록](../reviews/decisions.csv) 중 `reviewed`만 센다. 상태 행이 없으면 **대기**다. 조건 69건이 모두 정리돼도 상태 기록이 비어 있으면 검토 완료는 0건이다. 검토 중·확인 필요·보류는 기록에는 포함하지만 완료가 아니다. 문서 검토 완료는 패치 적용이나 공급자 조치 완료를 뜻하지 않는다.

### 대기 건을 담당자에게 넘기기

1. 상단에서 **대기** 건수를 누르면 기존 조건을 지우고 대기 중인 핵심 후보만 표시한다. 제품 안의 대기 건수를 누르면 해당 제품으로 좁힌다. 대기가 0건이면 숫자만 표시한다.
2. **실행환경**을 고르고 권고를 펼친다. **검토 대상**은 현재 집계에 들어간 계열이다. **비교용**은 후보가 아니거나 선택한 실행환경·상태와 다른 계열이다. 제목 아래 Spring 원문과 계열별 **버전 근거**를 열어 사용 조건과 담당자 확인 사항을 대조한다. 상태 기록이 있으면 **상태 사유**와 **검토 근거**도 확인한다.
3. 추천 역할을 참고해 `review-scope.csv`에서 해당 CVE를 찾고 `review-queue.csv`에서 **CVE와 실행환경이 모두 같은 행**을 인계한다. 필요한 경우 결과만 PDF로 저장한다. 추천 역할은 실제 배정이 아니다. 화면에서 상태를 바꿀 수 없으며 담당자가 [기록 기준](../reviews/README.md#사람이-상태를-기록할-때)에 따라 근거와 사유를 남긴 뒤 HTML을 다시 만들어야 반영된다.

## 필터와 판정 읽기

제목 옆의 색상 막대는 **신규 권고 전체**의 Spring 발표 등급 분포다. 구분별 건수는 검색어·제품·실행환경·등급·검토 상태 조건을 동시에 적용한 결과다. **제품**은 신규·이전 권고에서 제품명이 정확히 일치하는 항목만 찾는다. 같은 CVE를 두 계열에서 검토해도 목록에서는 한 번만 센다.

| 구분 | 실행환경 전체 | 실행환경 하나 선택 |
| --- | --- | --- |
| 핵심 후보 | 한쪽 이상에서 Framework·Security·Integration 기존 BOM 백포팅 후보 | 선택한 계열의 후보만 표시 |
| 그 외 신규 | 나머지 신규 권고. 버전 범위 밖·기준 버전 미확인도 보존 | 선택한 계열의 별도 검토 대상만 표시 |
| 이전 재검토 | 공지일까지 공개된 권고 중 별도 선별한 표본 | 해당 계열에서 반영 여부를 다시 확인할 항목만 표시 |

**검토 상태**를 지정하면 핵심 후보만 남는다. 실행환경 전체에서는 한 계열이라도 상태가 일치하면 표시하고, 실행환경을 지정하면 그 계열의 상태만 비교한다. 예를 들어 4.3.2에서 검토 완료, 5.1.0-Beta-2에서 대기라면 5.1.0-Beta-2와 검토 완료를 함께 선택한 결과에는 나오지 않는다. 그 외 신규나 이전 재검토는 대기에 포함하지 않는다.

검색은 대소문자를 구분하지 않는 부분 문자열 검색이다. CVE·제품·제목뿐 아니라 접힌 근거의 모듈과 조건도 포함한다. 실행환경을 하나 선택해도 비교를 위해 두 계열의 판정을 함께 표시한다. 항목을 누르거나 키보드로 선택 후 Enter를 눌러 Spring 권고 원문과 계열별 버전 근거·대조 모듈·범위·수정판을 확인한다. 핵심 후보 계열에는 사용 조건과 담당자 확인 사항이 있고, 상태를 기록한 경우 사유와 검토 근거 링크도 있다. **초기화**는 검색어와 필터를 모두 지운다.

**검토 목록** 옆의 등급별 건수는 선택한 구분까지 적용한 고유 CVE 수다. 이전 재검토도 선택한 범위에 있으면 포함한다. 바로 아래 **핵심 후보 · 계열별** 건수에는 표시된 CVE 중 실행환경과 검토 상태가 모두 일치하는 후보 계열만 센다. 예를 들어 두 계열 중 한쪽만 검토 완료이면 완료 필터에서 목록 1건, 계열별 1건이다. 비교를 위해 표시한 반대쪽의 대기는 합산하지 않는다.

`egov.3`는 비공식 검토 차수다. 후보 여부는 실제 노출이나 패치 효과를 뜻하지 않는다. `enterprise`는 상용 지원 수정판이고, 공개 수정판은 다른 계열도 포함하므로 바로 교체할 버전이 아니다. 빈 근거는 미기록으로 표시한다. [검토 구분과 근거 해설](../advisories/README.md)을 함께 읽는다.

## 인쇄와 PDF 저장

**결과 인쇄 / PDF 저장** 또는 브라우저의 인쇄 명령은 현재 결과만 인쇄한다. 필터가 걸린 상태에서 **전체 인쇄**를 누르면 조건을 지우지 않고 모든 권고를 인쇄한다. 인쇄 창을 닫으면 기존 검색어·필터와 펼친 항목이 유지된다. PDF로 보관할 때는 대상을 **PDF로 저장**으로 정하고 A4 세로, 기본 배율, 브라우저 머리글·바닥글 끄기를 권장한다. 파일 경로나 인쇄 날짜가 문서에 덧붙지 않는지 확인한다.

첫 페이지에는 선택 조건과 결과 집계가 나온다. 검색어도 표시되므로 공유 전에 확인한다. 접어 둔 항목도 두 계열의 판정과 상세 근거까지 인쇄한다. 결과가 없으면 조건과 0건 안내만 남고 전체 목록으로 바뀌지 않는다. 상단의 전체 진행률·신규 권고 그래프와 조작 버튼은 인쇄하지 않는다.

### 명령으로 PDF 만들기

Python 외에 로컬 Chrome 또는 Chromium과 한글 글꼴이 필요하다. 페이지 번호를 포함하려면 Chromium 131 이상을 권장한다. [PDF 생성기](../tools/report_pdf.py)는 별도 HTML을 준비하지 않아도 같은 CSV를 검사하고 같은 화면의 필터로 인쇄한다. 서버나 외부 웹 페이지 접속은 필요 없다.

```sh
# 전체
python3 -m tools.report_pdf --output build/reports/all.pdf

# 5.1 계열에서 검토 대기 중인 HIGH 핵심 후보
python3 -m tools.report_pdf --scope core --line 5.1.0-Beta-2 --severity HIGH \
  --status pending --output build/reports/core-51.pdf

# 한 건의 이전 권고와 두 계열의 판정 대조
python3 -m tools.report_pdf --scope prior --line 4.3.2 --search CVE-2026-59270 \
  --output build/reports/prior-43.pdf
```

`--scope`는 `all`(기본값)·`core`·`other`·`prior` 중 하나다. `--line`, `--severity`, `--status`는 아래 선택값과 같고 생략하면 전체다. `--search`에 공백이 있으면 따옴표로 감싼다. 제품명 일치 조건으로 인쇄하려면 HTML의 **제품** 필터를 사용한다. 브라우저를 찾지 못하면 `--chrome "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`처럼 실행 파일을 지정한다.

기존 브라우저 프로필 대신 임시 프로필을 사용한다. 한글이 깨지면 운영체제에 한글 글꼴(예: Noto Sans CJK KR)이 있는지 확인한다. 브라우저 버전과 글꼴에 따라 페이지 나눔이 달라질 수 있다. PDF는 로컬 검토용이며 저장소나 자동 산출물에 포함하지 않는다.

## 브라우저에서 결과 확인

- 구분 버튼은 `.tabs button[data-scope="all"]`, `core`, `other`, `prior`다. 선택한 버튼은 `aria-pressed="true"`가 된다. `#line`의 값은 빈 문자열·`4.3.2`·`5.1.0-Beta-2`, `#severity`는 빈 문자열·`CRITICAL`·`HIGH`·`MEDIUM`·`LOW`다.
- `#status`는 빈 문자열(전체)·`pending`·`reviewing`·`needs-confirmation`·`reviewed`·`deferred`다. 상태 기록이 비어 있을 때 대기를 선택하면 38건, 실행환경을 4.3.2로 좁히면 31건이다. 검토 완료를 선택하면 0건이다. `#evidence-progress`와 `#reviewed-progress`는 그대로다. `#reset`으로 필터를 지운다.
- 상태 기록이 비어 있을 때 `[data-pending="Spring Framework"]`를 누르면 `#product`는 `Spring Framework`, `#status`는 `pending`, `#count`는 `19건`, `#matched`는 계열별 35건이다. `#line`에서 `4.3.2`를 고르면 고유 CVE 16개·계열별 16건이다. 항목을 열어 `.compare .pair-label`의 검토 대상·비교용 구분을 확인한다. `#pending`을 누르면 전체 제품의 대기 69건으로 돌아간다.
- `#reset` 후 `#search`에 `CVE-2026-59270`을 입력하고 이전 재검토를 선택한다. `4.3.2`에서는 `#count`가 `1건`이며 `.record:not([hidden]) > summary`를 열면 5.1 계열의 공식 목록 포함 기록도 보인다. `5.1.0-Beta-2`에서는 `0건`과 `#empty`가 표시된다.
- `#reset`으로 초기화한 뒤 핵심 후보·`HIGH`와 `CVE-2026-59497`을 조합한다. 이번에는 `4.3.2`에서 0건, `5.1.0-Beta-2`에서 1건이다. 펼친 항목의 `.record[open] .evidence a`에서 원문과 기준 버전 출처를 확인할 수 있다.
- 이때 `#distribution [data-grade="HIGH"]`는 1, `#matched`는 계열별 1건이다. `#print`의 미리보기에서 `#criteria`의 검색어·구분·제품·실행환경·등급·상태와 두 계열의 근거를 확인한다. `#print-all`의 미리보기에는 전체 건수와 전체 조건이 나온다. 취소한 뒤에는 `#count`와 펼침 상태가 원래대로인지 확인한다.
