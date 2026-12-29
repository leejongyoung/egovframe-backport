# Chrome에서 쪽 이동·검색 조건 유지·저장 취소 확인하기

기존 등록·조회·수정·삭제 시험에서 **처음 등록한 한 건**을 그대로 쓴다. 별도 글을 만들지 않는다. [5.1.0 개발본](weekly.md#로컬에서-같은-순서로-실행하기)과 [4.3.2 파생본](board43.md#기준-war-실행)의 준비 절차에 따라 계열별 `JAVA_HOME`, `home`(Tomcat), `war`, Chrome과 Playwright를 준비한다. 저장소 루트에서 각 환경에 맞는 명령을 하나씩 실행한다. [실행 도구](../../tools/board_ci.py)가 `127.0.0.1:18085`에 임시 서버를 띄우므로 먼저 기동하지 않는다.

```sh
# JDK 17 · Tomcat 10.1 · 내장 HSQLDB
python3 -m tools.board_ci --line line51 --home "$home" --war "$war" --screenshots build/phase9/25/line51

# JDK 8 · Tomcat 9 · 내장 HSQLDB
python3 -m tools.board_ci --line line43 --home "$home" --war "$war" --screenshots build/phase9/25/line43
```

## 2026-12-29 실측

내장 DB 두 번과 서버 DB 네 번의 Chrome 실행에서 각 보고서의 PNG 다섯 장을 대조했다. 서버 DB에서는 같은 DB에 새 Tomcat을 두 번 기동했다. 화면 확인과 별개로 서버에서 직접 감사 이력과 최종 상태를 읽었다.

| 입력 | 확인한 동작 |
| --- | --- |
| Tomcat 9 · 4.3 파생본 | 15건 검색 후 2쪽 복귀, 필수 입력 경고와 저장 취소, 한글 검색, 삭제 후 이름·ID 각각 0건 |
| Tomcat 10.1 · 5.1 개발본 | 표시 건수 변경과 3쪽 복귀, 수정·삭제 취소 후 저장값 재조회, 실제 삭제 후 0건 |
| [PostgreSQL](../database/postgresql/README.md) | 글 번호 2·12 순서로 등록·수정·삭제, 다음 번호 22. UTF-8 길이 경계와 중복 키·길이 초과·롤백 확인 |
| [MariaDB](../database/mariadb/README.md) | 글 번호 115·125 순서로 등록·수정·삭제, 다음 번호 135. 초기 글 보존과 커밋된 이력 6건 확인 |

## 등록 전: 마지막 쪽에서 상세를 열고 목록으로 복귀

새 내장 HSQLDB에서 `ID`로 `SAMPLE-001`을 검색한다. [4.3 초기 자료](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/db/sampledb.sql)와 [5.1 초기 자료](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/DATABASE/hsql/all_sample_data_hsql.sql) 모두 15건이다. 첫 쪽은 `SAMPLE-00114`부터 `SAMPLE-00105`까지 10건, 두 번째 쪽은 `SAMPLE-00104`부터 `SAMPLE-00100`까지 5건이어야 한다. [공통 검사](journeys.py)는 이동할 때마다 ID 검색 조건·검색어·쪽 번호와 행별 ID 순서를 비교한다.

- **Tomcat 9**: 두 번째 쪽 첫 행의 ID를 눌러 `SAMPLE-00104`를 연다. **목록**으로 돌아가면 2쪽이 선택되고 같은 5건이 남아 있어야 한다.
- **Tomcat 10.1**: 두 번째 쪽에서 표시 건수를 5건으로 바꾸면 1쪽으로 돌아가고 `SAMPLE-00114`부터 `SAMPLE-00110`까지 보여야 한다. 3쪽에서 첫 행의 이름을 눌러 `SAMPLE-00104`를 연 뒤 **목록**으로 돌아간다. 3쪽의 같은 5건, 총 15건, 쪽당 5건과 비활성화된 **다음**을 확인한다.

초기 자료는 조회만 한다. 아래 등록부터는 별도 검색으로 이번 실행의 표식을 확인한다.

## 등록 후: 필수 입력·수정 취소·삭제 취소

수정 화면에서 카테고리명만 지우고 **수정**을 누른다. 이어서 임시 이름을 채우고 설명에 공백 세 칸만 입력해 다시 **수정**을 누른다. 각각 카테고리명과 설명의 필수 입력 경고가 뜨고, 닫으면 해당 입력란에 포커스가 있어야 한다. 두 번째 경고 뒤에도 임시 이름이 남아 있어야 한다. 임시 설명을 입력하고 사용 여부를 `N`으로 바꾼다.

| 대상 | 저장하지 않고 돌아가는 방법과 기대값 |
| --- | --- |
| [5.1 개발본](board.py) | [수정 확인창](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleRegister.jsp)에서 **취소**한다. 임시 이름이 남아 있어야 한다. **재설정**하면 원래 이름·설명·사용 여부 `Y`와 설명 글자 수가 돌아온다. |
| [4.3 파생본](board43.py) | [수정 확인창이 없다](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleRegister.jsp). **재설정**으로 세 값을 복원한 뒤 이름만 다시 바꾸고 **목록**을 누른다. 직전 ID 검색 조건과 저장된 원래 이름이 보여야 한다. |

두 계열 모두 새 목록의 `Name`에 **`서울+東京`과 표식을 포함한 원래 이름 전체**를 입력해 한 건을 찾는다. `+`가 공백으로 바뀌지 않고 한글과 한자가 그대로 보여야 한다. 같은 ID·등록자와 저장한 세 값을 다시 확인한 뒤 실제로 수정한다. 이전 이름 검색은 이제 0건이어야 한다.

표식으로 다시 찾아 같은 ID와 변경 내용을 확인한다. **5.1에서만** 삭제 확인창을 한 번 취소한다. 상세 화면에 같은 ID가 남아야 하며, 새 목록에서 수정한 이름 전체를 검색해 같은 ID·등록자·이름·설명·사용 여부 `N`을 다시 확인해야 한다. 4.3은 삭제 링크가 즉시 제출되므로 취소를 시도하지 않는다. 두 계열 모두 실제 삭제는 한 번만 하고 표식·ID 검색이 모두 0건인지 확인한다.

추가 검사의 통과 여부는 명령의 종료 상태와 출력으로 확인한다. [보고서](report.md)의 PNG 다섯 장과 `result.json` 형식은 그대로다. 화면만으로 경고나 취소 동작을 판정할 수 없다. [서버 DB 검증](../database/README.md#웹-게시판에서-서버-db-검증)에서 `tools.board_ci --database postgresql` 또는 `--database mariadb`를 쓰면 실행기가 `board.py`에 `--crud-only`를 전달해 기존 등록·수정·삭제를 한 번씩만 수행한다. 이 경로는 위 추가 검사를 실행하지 않는다.
