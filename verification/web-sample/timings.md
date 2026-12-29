# 실행환경 4.3.2 · Servlet API 중복 포장 전후의 기동·메모리·응답 시간

[웹 예제 v4.3.0의 파생 빌드](line43.md)와 **같은 WAR에서 `javaee-api-8.0.1.jar`, `servlet-api-2.5.jar`만 뺀 비교본**을 쓴다. 같은 초기 목록이 나오는지 확인하고 첫 응답까지의 기동 시간, Tomcat의 상주 메모리(RSS), 이후 목록 응답 시간을 기록한다. 빠르거나 메모리를 적게 써야 통과하는 시험은 아니다.

## 기동·RSS·응답 실측 · 2026-12-29 13:18 KST

macOS arm64 · Java 1.8.0_514 · Tomcat 9.0.125. 각각 새 JVM에서 준비 요청과 이어진 5회가 모두 HTTP 200이었고, 첫 10행의 6개 열과 정렬 순서가 같았다. RSS는 준비 직후와 측정 직후의 프로세스 값이지 최대치나 힙 크기가 아니다.

| 순서 | 기동 (ms) | 준비 후 RSS (KiB) | 측정 5회 후 RSS (KiB) |
| --- | ---: | ---: | ---: |
| 기준 | 2556.932 | 634032 | 636064 |
| 두 JAR 제외 | 2560.590 | 625776 | 629872 |

| 순서 | 측정 순서대로 (ms) | 최솟값 | 중앙값 | 최댓값 | WAR SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| 기준 | 7.034, 5.180, 5.343, 4.672, 4.438 | 4.438 | 5.180 | 7.034 | `18bfcce986179b2c8096dcca020b36160a2ed48922907d91a799c587aa0e20e2` |
| 두 JAR 제외 | 6.959, 5.081, 4.928, 4.673, 4.447 | 4.447 | 4.928 | 6.959 | `a1161ecbb27bcf59b79f2bee2be62cc5bd7df02aa46488cc9d23198b89c4e3d4` |

측정 순서를 바꾸지 않았고 JIT·파일 캐시·다른 작업의 영향을 분리하지 않았다. 짧은 관측에서 나온 수치로 성능 우열을 판정하지 않는다.
## 이전 관측 · 2026-12-29 (HTTP 응답 시간만 측정)

macOS arm64, Zulu 8u514, Tomcat 9.0.125에서 각각 한 번 예열하고 다섯 번씩 측정했다. 매 응답이 HTTP 200이었고 첫 페이지 열 행의 여섯 열이 모두 같았다. 중앙값의 차이는 이번 실행의 관측치일 뿐이다. **처리량이나 성능 개선을 입증하지 않는다.**

| 순서 | 측정 순서대로 (ms) | 최솟값 | 중앙값 | 최댓값 | WAR SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| 기준 | 6.891, 5.561, 5.336, 13.373, 4.615 | 4.615 | 5.561 | 13.373 | `18bfcce986179b2c8096dcca020b36160a2ed48922907d91a799c587aa0e20e2` |
| 두 JAR 제외 | 6.726, 5.083, 5.133, 4.738, 5.033 | 4.738 | 5.083 | 6.726 | `a1161ecbb27bcf59b79f2bee2be62cc5bd7df02aa46488cc9d23198b89c4e3d4` |

## 실행

[두 WAR 만들기](servlet.md#같은-빌드에서-두-war-만들기)에서 확인한 `base`, `trial`과 고정 소스 ZIP을 유지한다. macOS 또는 Linux에서 Python 3.12와 `ps`가 필요하다. `JAVA_HOME`에 JDK 8, `home`에 압축을 푼 공식 Tomcat 9.0 경로를 지정한다. 게시판 시험과 같은 포트를 사용하므로 동시에 실행하지 않는다.

```sh
set -eu
python3 -m tools.web_timings --home "$home" --before "$base" --after "$trial" \
  --output build/phase8/24/list.md
```

[측정 도구](../../tools/web_timings.py)는 두 배포 복사본의 차이가 위 두 JAR뿐인지, 기준본의 파생 POM·JSP·메모리 HSQLDB 설정과 초기 자료가 맞는지 기동 전에 검사한다. 입력 WAR를 고치지 않는다. 두 실행이 모두 통과해야 새 Markdown 파일을 만든다. 다시 실행할 때는 다른 결과 경로를 지정한다. 보고서의 WAR SHA-256 두 개를 비교본 생성 시 출력과 대조한다.

## 무엇을 확인하는가

- 기준본을 먼저, 비교본을 나중에 기동한다. 같은 Tomcat 배포판을 사용하지만 JVM, `CATALINA_BASE`, 메모리 DB와 Connector 식별자는 매번 새로 만든다. 포트가 사용 중이면 기존 서비스에 요청하지 않고 중단한다.
- 대상은 `GET http://127.0.0.1:18085/sample/egovSampleList.do` 하나다. 프록시·리디렉션·쿠키 재사용 없이 한 번에 한 요청만 보낸다. 첫 TCP 연결이 거부될 때만 250 ms 뒤에 다시 연결한다. 각 WAR에서 준비 1회와 측정 5회, 두 WAR를 합쳐 최대 12회다. HTTP 요청은 재시도하지 않는다.
- 준비 응답도 이번 Connector의 `Server` 식별자, HTTP 200, UTF-8 HTML, 본문 256 KiB 이하와 목록 내용을 확인한다. 측정 요청의 소켓 제한 시간은 10초다. 실패하면 중단하고 임시 Tomcat과 배포 폴더를 정리한다.
- [초기 SQL](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/db/sampledb.sql), [목록 조회 순서](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml#L56-L74), [목록 JSP](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleList.jsp#L111-L121)에 따라 첫 페이지 **10행의 6개 열**을 매번 검사한다. 번호 114 → 105, ID `SAMPLE-00114` → `SAMPLE-00105`, 이름 `Runtime Environment`, 사용 `Y`, 설명 `Integration Layer`, 등록자 `eGov`가 모두 맞아야 한다. 셀 양끝의 공백은 제외한다. 세션별 URL이나 문서 전체 바이트가 같다는 뜻은 아니다.

## 측정 구간과 한계

- **기동(ms)**: [Tomcat 실행](../../tools/web_container.py) 직전부터 준비 GET의 정상 본문을 모두 읽을 때까지 `time.perf_counter_ns()`로 잰다. WAR 복사·사전 검사는 제외하고 JVM 실행, 배포, 연결 확인 간격과 첫 요청 처리를 포함한다. Tomcat 내부 기동 로그의 시간과 다르다. 기동부터 준비 응답 확인까지 90초를 넘기면 중단한다.
- **RSS(KiB)**: 준비 목록 검증 직후와 다섯 번째 측정 목록 검증 직후에 `ps -p "$pid" -o rss=`로 한 번씩 읽는다(각 5초 제한). [공식 `catalina.sh run`](https://github.com/apache/tomcat/blob/9.0.125/bin/catalina.sh#L412-L440)이 `exec`로 JVM을 실행하므로 도구가 띄운 자식 PID 하나만 조회한다. 조회 실패·중복·0은 결과로 쓰지 않는다. 공유 페이지를 포함할 수 있는 프로세스 전체의 두 시점 값으로, Java 힙·최대 사용량·메모리 누수를 나타내지 않는다.
- **응답(ms)**: 준비 요청을 뺀 각 GET 직전부터 본문을 모두 읽을 때까지 같은 시계로 잰다. 새 TCP 연결은 포함하고 표 해석·RSS 조회·자원 정리는 뺀다. 실행 순서대로 5개 값과 최솟값·중앙값·최댓값을 남긴다.

WAR별 기동은 한 번뿐이다. JIT·GC·파일 캐시·실행 순서·다른 작업의 영향을 분리할 수 없으므로 성능 우열·처리량·운영 지연을 판정하지 않는다. 화면 표시와 등록·수정·삭제는 [브라우저 게시판 시험](board43.md)에서 별도로 확인한다.
