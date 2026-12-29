# Tomcat 9 · JSP 전달과 세션별 언어 확인

[웹 예제 v4.3.0에 실행환경 4.3.2를 적용한 WAR](line43.md)를 JDK 8·Tomcat 9.0.125·내장 HSQLDB에서 확인한다. [Chrome 등록·수정·삭제 시험](board43.md)과 달리 초기 데이터만 읽는다. 목록의 언어를 한 세션에서 바꾼 뒤, 다른 세션에도 그 선택이 남는지 구별한다.

## 실행

[독립 빌드와 Tomcat 준비](line43.md#관측-결과와-브라우저-재현)를 마친 뒤 저장소 루트에서 실행한다. 첫 터미널의 `run`은 빌드 경로, `jdk8`은 JDK 8 경로다. 이미 이 WAR를 같은 명령으로 기동했다면 다시 시작하지 않는다.

```sh
JAVA_HOME="$jdk8" python3 -m tools.web_container --line line43 \
  --home "$run/apache-tomcat-9.0.125" --war "$run/v4.3.0/target/web-example-1.0.0.war"
```

배포 완료 후 두 번째 터미널에서 Python 3.12로 [HTTP 검사](../../tools/tomcat9_check.py)를 실행한다. 종료 코드는 통과 시 0, 실패 시 1이다. 확인 후 첫 터미널에서 `Ctrl+C`로 임시 서버를 종료한다.

```sh
python3 -m tools.tomcat9_check
```

단독 명령은 `http://127.0.0.1:18085/sample/`에 직접 접속한다. 별도 서버를 띄우지 않는 [게시판 자동 실행](board43.md#기준-war-실행)에서는 `probe(server_id)`가 각 응답의 `Server` 값도 이번 임시 Connector의 식별자와 대조한다. 단독 실행에는 이 식별자가 없다.

## 통과 조건

모두 `Accept-Language: ko`를 보내며 리디렉션을 따르지 않는다. 세 응답 모두 HTTP 200, `text/html`과 UTF-8 선언, 실제 UTF-8 해석이 필요하다. 아래 값은 기대값이다.

| 순서 | GET 경로와 쿠키 | 목록 제목 / 이름 열 |
| --- | --- | --- |
| 1 | `/sample/egovSampleList.do?language=en&pageIndex=12` · 쿠키 없음 | `Default BBS List` / `Category Name` · 경로가 `/sample`인 `JSESSIONID` 발급 |
| 2 | `/sample/?pageIndex=12` · 1의 `JSESSIONID`만 전송 | 언어를 다시 지정하지 않아도 `Default BBS List` / `Category Name` |
| 3 | `/sample/?pageIndex=12` · 쿠키 없음 | `기본 게시판 목록` / `카테고리명` |

[시작 JSP](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/index.jsp)는 목록으로 전달한다. [MVC 설정](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/config/egovframework/springmvc/dispatcher-servlet.xml)은 `language` 매개변수와 `SessionLocaleResolver`를 사용한다. [목록 JSP](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleList.jsp)에서 렌더링한 현재 쪽은 세 번 모두 **12**여야 한다. [초기 114건](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/db/sampledb.sql)을 [ID 내림차순](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml)으로 10건씩 나눈 마지막 네 행의 링크가 `SAMPLE-00004` → `SAMPLE-00003` → `SAMPLE-00002` → `SAMPLE-00001` 순서인지 확인한다. 이 시험은 세션별 화면 동작을 확인하며 보안 조치의 효과를 판정하지 않는다.
