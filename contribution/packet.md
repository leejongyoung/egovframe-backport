# 센터 검토용 종합 기술보고서와 내부 인계 묶음

**미제출 초안입니다. 두 ZIP 모두 외부로 보내지 않습니다.** 센터 검토용으로 작성한 문서는 `center-technical.pdf` 한 건입니다. [소스 조회 한 쪽 안내](../tools/center_report.py)와 달리 배포 근거, 정상 기능 시험과 재빌드의 차이, 공급자에게 확인할 사항을 A4 세 쪽에 담습니다. [문의문](center-letter.md)은 별도 문안이며 어느 묶음에도 넣지 않습니다.

## 1. 보고서 인쇄

저장소 루트에서 Python 3.12 이상, Chrome 또는 Chromium, 한글 글꼴을 사용합니다. 브라우저를 찾지 못하면 `report`에 `--chrome`으로 실행 파일을 지정합니다. [인쇄 도구](../tools/report_pdf.py)는 임시 프로필을 사용합니다. 원문 조회나 Java 시험을 다시 실행하지 않습니다.

```sh
python3 -m tools.review_packet report --output build/phase6/center-technical.pdf
```

- **1쪽 · 배포 근거:** [잠금 명세](../artifacts/integrity.md)를 대조하고 관리 좌표와 파일별 관측값에서 범위와 SHA-256을 읽습니다. [소스 조회 예시](source-review.md)의 두 JAR이 바뀌었다면 이전 문안을 그대로 쓰지 않습니다.
- **2쪽 · 검증 범위:** 2026-12-29에 확인한 [한 실행의 결과](../verification/summary.md)와 [공통 시험 JAR 대조](../verification/parity.md)를 인용한 기록입니다. 13개 조합 211건은 반복 실행을 포함하며 이후 실행으로 자동 갱신하지 않습니다. [4.3.2 부분 빌드](../artifacts/build-environment.md)의 차이는 별도 관측입니다. 다른 실행을 인용하려면 같은 실행의 시험·영수증·의존성 근거를 다시 확인하고 문안도 함께 바꿉니다.
- **3쪽 · 확인 요청:** [공지·FAQ](../history/reconciliation.md)의 차이를 다시 대조하고 [공급자 질문](supplier.md) 중 소스·권리, 검증 모듈 조립, 적용 계열과 Boot 지원 범위를 구분합니다. [README 제안](readme-pr.md)은 소스 조회 예시만 다룹니다.

`center-technical.pdf.json`은 인쇄에 사용한 문안과 PDF 각각의 크기 및 SHA-256을 적은 **로컬 대조 기록**입니다. PDF와 함께 신뢰할 수 있는 위치에 보관합니다. 인쇄 시각·브라우저·글꼴 등에 따라 PDF 바이트가 달라질 수 있습니다. 다시 인쇄하면 이전 기록을 대체하므로 다른 판본은 별도 디렉터리에 둡니다.

## 2. 내부 검토 묶음 만들기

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

## 3. 받은 묶음 대조하기

검증할 때는 **다시 인쇄하거나 묶음을 새로 만들지 않습니다.** 동일 버전의 신뢰하는 작업 사본에서 원본 ZIP, 보관한 PDF와 인쇄 기록을 기준으로 사용합니다. 받은 묶음에서 기준 파일을 꺼내지 않습니다.

```sh
python3 -m tools.review_packet pack --submission build/phase5/submission.zip \
  --pdf build/phase6/center-technical.pdf --verify build/phase6/review-packet.zip
```

수신본을 풀거나 그 안의 목록을 신뢰하지 않고 다시 구성한 전체 바이트와 비교합니다. 원문·목록 동시 변경, 재압축, 추가 파일과 후행 데이터도 불일치입니다. 실패하면 사용을 중단하고 입력 판본부터 확인합니다. 기준 파일까지 함께 바뀌면 자체 대조만으로 진위를 판단할 수 없습니다.

**해시 일치는 서명이나 공개 동의가 아닙니다.** [문서별 검토](reviews.md)와 [최종 승인 점검](approval.md)을 대신하지 않습니다. PDF의 쪽 나눔·한글·표·링크 목적지, 문서 속성·숨은 첨부, 개인정보와 비공개 정보 유무는 최종 파일에서 사람이 확인합니다. 이 명령은 검토 상태를 바꾸거나 자료를 보내지 않습니다.
