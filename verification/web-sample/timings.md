# 실행환경 4.3.2 · Servlet API 중복 포장 전후의 HTTP 목록 대조

2026-12-29 기준 [웹 예제 v4.3.0의 파생 빌드](line43.md)와 **같은 WAR에서 `javaee-api-8.0.1.jar`, `servlet-api-2.5.jar`만 뺀 비교본**을 쓴다. 두 실행에서 같은 초기 카테고리를 읽는지 확인하고, 그때 클라이언트가 기다린 시간을 기록한다. 속도가 빨라져야 통과하는 시험은 아니다.

## 관측 · 2026-12-29

macOS arm64, Zulu 8u514, Tomcat 9.0.125에서 각각 한 번 예열하고 다섯 번씩 측정했다. 매 응답이 HTTP 200이었고 첫 페이지 열 행의 여섯 열이 모두 같았다. 중앙값의 차이는 이번 실행의 관측치일 뿐이다. **처리량이나 성능 개선을 입증하지 않는다.**

| 순서 | 측정 순서대로 (ms) | 최솟값 | 중앙값 | 최댓값 | WAR SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| 기준 | 6.891, 5.561, 5.336, 13.373, 4.615 | 4.615 | 5.561 | 13.373 | `18bfcce986179b2c8096dcca020b36160a2ed48922907d91a799c587aa0e20e2` |
| 두 JAR 제외 | 6.726, 5.083, 5.133, 4.738, 5.033 | 4.738 | 5.083 | 6.726 | `a1161ecbb27bcf59b79f2bee2be62cc5bd7df02aa46488cc9d23198b89c4e3d4` |

## 실행

[두 WAR 만들기](servlet.md#같은-빌드에서-두-war-만들기)에서 확인한 `base`, `trial`과 고정 소스 ZIP을 유지한다. 저장소 루트에서 Python 3.12, `JAVA_HOME`에 JDK 8, `home`에 압축을 푼 공식 Tomcat 9.0 경로를 지정한다. 게시판 시험과 같은 포트를 사용하므로 동시에 실행하지 않는다.

```sh
set -eu
python3 -m tools.web_timings --home "$home" --before "$base" --after "$trial" \
  --output build/phase7/24/list.md
```

[측정 도구](../../tools/web_timings.py)는 두 배포 복사본의 차이가 위 두 JAR뿐인지, 기준본의 파생 POM·JSP·메모리 HSQLDB 설정과 초기 자료가 맞는지 기동 전에 검사한다. 입력 WAR를 고치지 않는다. 두 실행이 모두 통과해야 새 Markdown 파일을 만든다. 다시 실행할 때는 다른 결과 경로를 지정한다. 보고서의 WAR SHA-256 두 개를 비교본 생성 시 출력과 대조한다.

## 무엇을 확인하는가

- 기준본을 먼저, 비교본을 나중에 기동한다. 같은 Tomcat 배포판을 사용하지만 JVM, `CATALINA_BASE`, 메모리 DB와 Connector 식별자는 매번 새로 만든다. 포트가 사용 중이면 기존 서비스에 요청하지 않고 중단한다.
- 대상은 `GET http://127.0.0.1:18085/sample/egovSampleList.do` 하나다. 프록시·리디렉션·쿠키 재사용 없이 한 번에 한 요청만 보낸다. 첫 TCP 연결 거부 시에만 최대 90초 기다린다. 각 WAR에서 준비 1회와 측정 5회, 두 WAR를 합쳐 최대 12회다. HTTP 요청을 재시도하지 않는다.
- 준비 응답도 이번 Connector의 `Server` 식별자, HTTP 200, UTF-8 HTML, 본문 256 KiB 이하와 목록 내용을 확인한다. 측정 요청의 소켓 제한 시간은 10초다. 실패하면 중단하고 임시 Tomcat과 배포 폴더를 정리한다.
- [초기 SQL](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/db/sampledb.sql), [목록 조회 순서](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml#L56-L74), [목록 JSP](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleList.jsp#L111-L121)에 따라 첫 페이지 **10행의 6개 열**을 매번 검사한다. 번호 114 → 105, ID `SAMPLE-00114` → `SAMPLE-00105`, 이름 `Runtime Environment`, 사용 `Y`, 설명 `Integration Layer`, 등록자 `eGov`가 모두 맞아야 한다. 셀 양끝의 공백은 제외한다. 세션별 URL이나 문서 전체 바이트가 같다는 뜻은 아니다.

## 시간 해석

`time.perf_counter_ns()`로 각 GET 직전부터 응답 본문을 모두 읽을 때까지 잰다. 새 TCP 연결과 HTTP 처리는 포함하고 기동·첫 준비 요청·표 해석·자원 정리는 뺀다. 보고서에는 실행 순서대로 5개 값, 최솟값·중앙값·최댓값을 밀리초로 남긴다. 준비 요청 한 번으로 JIT나 파일 캐시가 안정됐다고 볼 수 없고, 실행 순서와 다른 프로세스의 영향도 분리하지 않는다. 이 자료로 성능 우열·처리량·운영 지연을 판정하지 않는다. 화면 표시와 등록·수정·삭제는 [브라우저 게시판 시험](board43.md)에서 별도로 확인한다.
