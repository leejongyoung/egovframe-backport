# Tomcat 10.1에서 개발본 게시판의 HTTP 응답 확인

대상은 JDK 17·Tomcat 10.1.63(Servlet 6.0)에 배포한 [웹 예제 5.1.0 개발본 `6e2493d4`](https://github.com/eGovFramework/egovframe-web-sample/tree/6e2493d4854118c4e36887424a53c361cc6a77f5) WAR와 초기 상태의 내장 HSQLDB다. [주간 검증](weekly.md)의 `line51`에서는 [브라우저로 글을 등록하기](board.py) 전에 확인한다. 외부 DB나 5.0.0 릴리스에는 이 초기값을 적용하지 않는다.

## 단독 실행

[개발본 빌드와 Tomcat 기동](README.md#tomcat-기동과-게시판-확인)에 따라 `tools.web_container`로 예제만 띄운다. 배포가 끝나면 다른 터미널의 저장소 루트에서 실행한다.

```sh
python3 -m tools.tomcat10_check
```

[검사 도구](../../tools/tomcat10_check.py)는 `http://127.0.0.1:18085/sample/`에 직접 연결한다. 리디렉션을 따라가지 않으며, CI에서는 응답마다 해당 실행의 Tomcat `Server` 표식도 대조한다. 아래 조건 중 하나라도 맞지 않으면 0이 아닌 상태로 종료한다. 단독 실행 후에는 기동 터미널에서 `Ctrl+C`로 종료한다.

## 기대값

- **목록:** `Accept-Language: ko`로 `GET /sample/?language=en`을 보낸다. [목록 JSP](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleList.jsp)에 영문 제목과 총 114건이 표시되어야 한다. PC 표의 첫 10행은 [초기 자료](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/DATABASE/hsql/all_sample_data_hsql.sql)의 `SAMPLE-00114`부터 `SAMPLE-00105`까지다. 각 행의 번호·ID·명칭·설명·사용 여부·등록자를 비교한다.
- **정적 파일:** 목록이 참조한 [egovframe.css](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/webapp/css/egovframe.css)와 [common.js](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/webapp/js/egovframework/common.js)를 받아 MIME 형식과 원문 SHA-256을 확인한다. CSS 적용이나 JavaScript 실행은 이 검사에 포함되지 않는다.
- **검색과 세션:** [목록 컨트롤러](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/java/egovframework/example/sample/web/EgovSampleController.java)에 `POST /sample/egovSampleList.do`로 `SAMPLE-00001`을 ID 검색한다. 두 번 모두 한국어 요청 헤더를 유지하고 `language`는 보내지 않는다. [세션 언어 설정](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/src/main/webapp/WEB-INF/config/egovframework/springmvc/dispatcher-servlet.xml)에 따라 첫 응답의 `JSESSIONID`를 보내면 영어, 쿠키를 빼면 한국어로 표시되어야 한다. 두 응답 모두 `Foundation Layer` 한 행이어야 한다. 글을 등록·변경·삭제하지 않는다.
