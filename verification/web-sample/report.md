# 심플 게시판 실행 보고서

[주간 웹 검증](weekly.md)이 성공하면 해당 실행의 **Artifacts → web-sample-board**를 내려받아 압축을 풀고 `board.html`을 연다. [워크플로](../../.github/workflows/web-sample.yml)는 보고서만 14일간 보관한다. PNG 다섯 장이 HTML에 들어 있어 서버나 인터넷 연결 없이 읽을 수 있다.

상단에서 단계를 선택하면 해당 화면으로 이동한다. 작은 화면에서는 **원본 크기**를 선택하고 그림 안에서 스크롤한다. 인쇄할 때는 선택 상태와 관계없이 각 화면이 A4 용지 폭에 맞춰진다. 파일 경로가 인쇄되지 않도록 브라우저의 **머리글과 바닥글** 옵션을 끈다.

내장 HSQLDB를 사용하는 경우 [실행 도구](../../tools/board_ci.py)가 Chrome을 열기 전 같은 Tomcat의 JSP·세션 응답도 확인한다. [Tomcat 9](tomcat9.md)는 마지막 쪽의 네 ID와 세션별 언어를, [Tomcat 10.1](tomcat10.md)은 첫 쪽 열 행·CSS와 JS 원문·ID 검색·세션별 언어를 점검한다. 임시 서버 DB는 초기 데이터가 다르므로 고정 목록 검사를 대신해 DB가 직접 남긴 변경 이력을 확인한다.
## 한 건의 글을 따라 읽기

[웹 예제 개발본 5.1.0](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5)의 [게시판 시험](board.py)은 실행마다 새 표식을 정한다. `Name`은 등록자가 아니라 **카테고리명** 검색이다. [화면별 조작법](screens/README.md)의 예시와 ID나 표식이 달라도 된다.

| 단계 | 보고서에 담긴 화면 | 시험에서 확인한 내용 |
| --- | --- | --- |
| 목록 | 검색 전 목록 | 표식으로 검색한 기존 글 0건 |
| 등록 | 저장 버튼을 누르기 전 입력값 | 등록 요청 뒤 목록으로 복귀 |
| 조회 | 저장한 글을 다시 연 수정 화면 | 표식 검색 1건, 발급된 ID와 입력값 확인 |
| 수정 | 수정 후 다시 검색해 연 화면 | 같은 ID와 등록자, 바뀐 카테고리명·설명·사용여부(예 → 아니오) |
| 삭제 | ID 검색 결과 | 삭제 후 표식과 ID로 각각 검색해 모두 0건 |

**CRUD 통과**는 로컬 Tomcat에서 Chrome으로 이 순서를 확인했다는 뜻이다. 기본은 내장 HSQLDB다. [5.1 개발본 서버 DB 시험](../database/README.md#웹-게시판에서-서버-db-검증)은 임시 PostgreSQL 또는 MariaDB를 보고서에 표시한다. 운영 환경이나 다른 버전의 시험, 보안 조치의 증거가 아니다. 화면만으로 DB의 변경이나 성공을 판정하지 않는다.

## 4.3.2 파생본의 결과 읽기

[4.3 계열 시험](board43.md)은 `v4.3.0` 예제에 4.3.2 실행환경을 적용한 결과다. 공식 `v4.3.2` 예제 태그가 아니다. 4.3과 5.1의 실행 기록을 서로 바꿔 넣으면 보고서 생성이 중단된다. 4.3 보고서에는 `servlet_api_removed` 기록에 따라 **기준 WAR** 또는 **Servlet API 2종 제외**가 표시된다. [비교 실험](servlet.md)의 두 결과는 별도 폴더에 보관하고 WAR SHA-256도 함께 확인한다.

```sh
python3 -m tools.board_report --line line43 --screenshots build/phase7/screens43 --output build/phase7/board43.html
```

## 로컬 결과로 다시 만들기

[로컬 실행 순서](weekly.md#로컬에서-같은-순서로-실행하기)에서 준비한 `home`과 `war`를 유지하고 저장소 루트에서 실행한다. 이미 이번 실행의 `build/phase6/screens`가 있다면 마지막 명령만 실행한다. 첫 명령은 전용 폴더의 이전 결과를 지운다.

```sh
set -eu
python3 -m tools.board_ci --home "$home" --war "$war" --screenshots build/phase6/screens
python3 -m tools.board_report --screenshots build/phase6/screens --output build/phase6/board.html
```

[실행 도구](../../tools/board_ci.py)가 시험 성공 후 남긴 `result.json`과 `list.png`, `create.png`, `detail.png`, `updated.png`, `deleted.png`가 한 폴더에 있어야 한다. [보고서 도구](../../tools/board_report.py)는 고정 커밋(`sample`), WAR 해시 형식(`war_sha256`), 화면별 SHA-256(`screens`)과 실제 PNG를 대조한다. 내장 DB의 기록은 `schema: 1`, 서버 DB의 기록은 `schema: 2`이며 서버 DB는 엔진과 JDBC 드라이버 해시도 대조한다. 누락·중복·해시 불일치가 있으면 다른 실행의 화면을 보충하거나 기록을 고치지 말고 전체 시험을 다시 실행한다. 생성 실패 시 기존 HTML이 남아 있어도 이번 실행의 결과가 아니다.

화면 해시는 파일이 실행 기록과 일치하는지 확인하는 값이다. 보고서 생성 시 WAR를 다시 읽거나 기록의 발급자를 인증하지 않는다. 기록과 화면을 함께 바꾸면 해시만으로 원본임을 보장할 수 없으므로 출처를 확인한 실행의 결과만 사용한다.
