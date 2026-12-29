# Chrome에서 저장하지 않은 수정과 한글 검색 확인하기

기존 등록·조회·수정·삭제 시험에서 **처음 등록한 한 건**을 그대로 쓴다. 별도 글을 만들지 않는다. [5.1.0 개발본](weekly.md#로컬에서-같은-순서로-실행하기)과 [4.3.2 파생본](board43.md#기준-war-실행)의 준비 절차에 따라 계열별 `JAVA_HOME`, `home`(Tomcat), `war`, Chrome과 Playwright를 준비한다. 저장소 루트에서 각 환경에 맞는 명령을 하나씩 실행한다. [실행 도구](../../tools/board_ci.py)가 `127.0.0.1:18085`에 임시 서버를 띄우므로 먼저 기동하지 않는다.

```sh
# JDK 17 · Tomcat 10.1 · 내장 HSQLDB
python3 -m tools.board_ci --line line51 --home "$home" --war "$war" --screenshots build/phase8/23/line51

# JDK 8 · Tomcat 9 · 내장 HSQLDB
python3 -m tools.board_ci --line line43 --home "$home" --war "$war" --screenshots build/phase8/23/line43
```

## 통과 조건

[공통 검사](journeys.py)는 수정 화면에서 카테고리명만 지우고 **수정**을 누른다. 카테고리명이 필수라는 경고가 뜨고, 닫으면 해당 입력란에 포커스가 있어야 한다. 이어서 임시 이름과 설명을 입력하고 사용 여부를 `N`으로 바꾼다.

| 대상 | 저장하지 않고 돌아가는 방법과 기대값 |
| --- | --- |
| [5.1 개발본](board.py) | [수정 확인창](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleRegister.jsp)에서 **취소**한다. 임시 이름이 남아 있어야 한다. **재설정**하면 원래 이름·설명·사용 여부 `Y`와 설명 글자 수가 돌아온다. |
| [4.3 파생본](board43.py) | [수정 확인창이 없다](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleRegister.jsp). **재설정**으로 세 값을 복원한 뒤 이름만 다시 바꾸고 **목록**을 누른다. 직전 ID 검색 조건과 저장된 원래 이름이 보여야 한다. |

두 계열 모두 새 목록의 `Name`에 **원래 한글 카테고리명 전체와 표식**을 입력해 한 건을 찾는다. 같은 ID·등록자와 저장한 세 값을 다시 확인한 뒤 실제로 수정한다. 이전 이름 검색은 이제 0건이어야 한다. 표식으로 다시 찾아 같은 ID와 변경 내용을 확인한 글만 삭제한다. 삭제 후 표식·ID 검색이 모두 0건이어야 한다.

추가 검사의 통과 여부는 명령의 종료 상태와 출력으로 확인한다. [보고서](report.md)의 PNG 다섯 장과 `result.json` 형식은 그대로다. 화면만으로 경고나 취소 동작을 판정할 수 없다. [서버 DB 검증](../database/README.md#웹-게시판에서-서버-db-검증)에서 `tools.board_ci --database postgresql` 또는 `--database mariadb`를 쓰면 실행기가 `board.py`에 `--crud-only`를 전달해 기존 등록·수정·삭제를 한 번씩만 수행한다. 이 경로는 위 추가 검사를 실행하지 않는다.
