# GitHub Actions에서 확인한 웹 예제 5.1.0

2026-12-29 12:23:10 KST에 비공개 저장소 `leejongyoung/egovframe-backport`의 `main`에서 [Web sample verification #1](https://github.com/leejongyoung/egovframe-backport/actions/runs/52440505610)을 **수동으로 한 번 실행해 성공**했다. [board 작업](https://github.com/leejongyoung/egovframe-backport/actions/runs/52440505610/job/162222113189)은 12:23:14~12:25:17 KST(2분 3초)였다. `workflow_dispatch`, 시도 1, `gh run watch --exit-status` 종료값 0, 작업 주석 0건이다.

실행 전 비공개 여부, `main`의 커밋 `bd7b8c6a4d9f9de5345d288cd20da78e20464024`와 [해당 시점의 워크플로](https://github.com/leejongyoung/egovframe-backport/blob/bd7b8c6a4d9f9de5345d288cd20da78e20464024/.github/workflows/web-sample.yml)를 확인했다. 실행 기록의 `headSha`도 같았다. 저장소 권한은 `contents: read`이고 체크아웃 인증 정보를 남기지 않는다. 성공 시 비공개 Actions에 보고서만 보관하며 릴리스·패키지 게시나 외부 배포 단계는 없었다.

## 작업 로그와 보고서 대조

- Ubuntu 24.04, CPython 3.12.16, Temurin 17.0.21-2, Chrome 158.0.8127.88, Playwright 1.66.1에서 실행했다. Maven 3.9.16과 Tomcat 10.1.63 배포 압축 파일은 각각 SHA-512 대조를 통과했다.
- [웹 예제 개발본 `6e2493d4`](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5)의 `clean package`에서 **39/39건 통과**(실패·오류·생략 0). Surefire 시험 클래스 14개의 공통 경로에 있던 Servlet API·EL API/구현체·Spring Test는 WAR의 `WEB-INF/lib` 61개에 없었다. [센터 기준](https://github.com/leejongyoung/egovframe-backport/blob/bd7b8c6a4d9f9de5345d288cd20da78e20464024/verification/web-sample/center.csv)과 POM 3개, 시험·WAR 실행환경 JAR 9개 및 WAR의 `-egov.N` JAR 해시가 일치했다.
- 러너 내부 Tomcat과 내장 HSQLDB에서 Chrome으로 `SAMPLE-00115`를 등록·조회·수정·재조회·삭제했다. 삭제 뒤 카테고리명과 ID로 각각 검색한 결과는 모두 0건이었다. [화면 보고서](report.md)에 표시된 예제 커밋은 위 원본과 같았다.

## 내려받은 파일 확인

[web-sample-board](https://github.com/leejongyoung/egovframe-backport/actions/runs/52440505610/artifacts/18111950419) 한 묶음만 있었다. 실행·파일 링크는 저장소 접근 권한이 필요하다. 보관 설정은 14일, 당시 API의 만료 예정 시각은 **2027-01-12 12:25:12 KST**다.

| 대상 | 확인 방법 | SHA-256 |
| --- | --- | --- |
| ZIP 224,603바이트 | 내려받은 파일과 업로드 로그·Actions API 값 일치 | `a3d0c09a70224b07290d0039ae9aad62ce820385e85be33f63e8e19d5325c8bd` |
| `board.html` 347,884바이트 | 압축 내부 유일한 파일을 풀어 계산 | `6e05f5ea214d2845a2e09ec0ce3707075961366d45edd7a7aa87657761d39abf` |
| 실행한 WAR | 보고서에 기재된 값. WAR 자체는 업로드되지 않아 별도 재계산하지 않음 | `9041bd022a487ffd7f4473fd2e85ffe52cb79c3cddc59b5ae52e4ab75b2ada9f` |

HTML에 포함된 `list.png`, `create.png`, `detail.png`, `updated.png`, `deleted.png`를 각각 Base64로 디코딩했다. 다섯 장 모두 PNG 헤더의 크기가 1440×1000이고, 직접 계산한 SHA-256이 화면별 표기와 일치했다. 해시 대조는 픽셀 내용의 정확성이나 다른 환경의 동일 화면을 보장하지 않는다.

이 커밋에는 실행 계열을 고르는 입력이 없었다. [현재 주간 검증](weekly.md)의 예약 실행이나 `line43` 수동 경로, 실행환경 자체의 소스 빌드, 운영 환경·외부 DB, 보안 조치나 배포 승인을 확인한 결과가 아니다.
