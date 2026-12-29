# 실행환경 4.3.2 파생 게시판을 Chrome으로 검증하기

2026-12-29 기준 대상은 [웹 예제 v4.3.0 소스](https://github.com/eGovFramework/egovframe-web-sample/tree/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9)에 **실행환경 4.3.2와 Spring 5.3.39-egov.2**를 적용한 [비공식 파생본](line43.md)이다. 웹 예제 4.3.2 태그도, 5.1.0 개발본의 화면도 아니다. [이전 WebKit 수동 확인](line43.md#관측-결과와-브라우저-재현)과 별개로 아래 명령은 설치된 Google Chrome을 사용한다.

## 2026-12-29 · Chrome 실행 화면

Tomcat 9.0.125와 JDK 8에서 기준본과 [Servlet API 두 JAR 제외본](servlet.md)을 각각 새 내장 DB로 검증했다. 양쪽 모두 `SAMPLE-00115`를 등록하고 같은 글을 다시 열어 수정·삭제했다. 삭제 후 Name·ID 검색은 각각 0건이었다. 보고서별로 원본 PNG 5장의 해시를 대조했다. 아래는 기준본의 빈 바깥 여백만 자른 열람용 화면이며, 실행 기록의 해시는 자르기 전 PNG 기준이다.

![검색 전 기존 목록](screens/chrome43-list.png)

![등록 직전 한글 입력값](screens/chrome43-create.png)

![한 건을 찾아 발급 ID와 등록자를 확인](screens/chrome43-detail.png)

![같은 ID를 다시 열어 수정한 이름·설명과 No를 확인](screens/chrome43-updated.png)

![삭제 후 ID 검색 결과가 빈 목록](screens/chrome43-deleted.png)

## 기준 WAR 실행

저장소 루트에서 Bash, Python 3.12, JDK 8, [Maven 3.9.16](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/), Google Chrome과 한글 글꼴을 준비한다. [빌드 스크립트](build43.sh)는 새 작업 공간에서 `clean package` 후 `tools.web43 --check`로 고정 소스·시험·센터 JAR·WAR를 대조한다. 이미 [독립 빌드](line43.md#독립-빌드와-오프라인-대조)를 마쳤다면 `war=$(bash …)` 대신 `war="$run/v4.3.0/target/web-example-1.0.0.war"`를 쓴다. **`127.0.0.1:18085`를 비워 두고 별도 서버를 기동하지 않는다.**

```bash
set -euo pipefail
JAVA_HOME=$(python3 -m tools.jdks --home 8)
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
war=$(bash verification/web-sample/build43.sh)
run=${war%/v4.3.0/target/web-example-1.0.0.war}
mkdir -p build/phase7
work=$(mktemp -d "$PWD/build/phase7/board43.XXXXXXXX")
home="$work/apache-tomcat-9.0.125"
(
  cd "$work"
  file=apache-tomcat-9.0.125.tar.gz
  curl -fsSL "https://archive.apache.org/dist/tomcat/tomcat-9/v9.0.125/bin/$file" -o "$file"
  printf '%s  %s\n' 8ade0e83353f9b96ba3780c03c74f3f077b09602e3c3a2071f8e64214a55434a4374e6457443a9a84d8d8427fa184cd956383c7003aae0562839d7994e785f31 "$file" | shasum -a 512 -c -
  tar -xzf "$file"
)
python3 -m venv "$work/venv"
source "$work/venv/bin/activate"
python3 -m pip install 'playwright==1.66.1'
python3 -m tools.board_ci --line line43 --home "$home" --war "$war" --screenshots "$work/screens43"
python3 -m tools.board_report --line line43 --screenshots "$work/screens43" --output "$work/board43.html"
printf '기준 보고서: %s\n' "$work/board43.html"
```

두 명령 모두 `--line line43`이 필요하다. 생략하면 [5.1.0 개발본](weekly.md)으로 처리한다. [실행 도구](../../tools/board_ci.py)는 `JAVA_HOME`의 `java`·`javac`와 Tomcat 계열을 확인한다. 배포할 복사본의 파생 POM, `index.jsp`, `WEB-INF` 원본, [내장 HSQL 설정](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/spring/context-datasource.xml#L8-L10)과 [초기 SQL](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/db/sampledb.sql)을 고정 ZIP에서 다시 대조한다. 브라우저는 이번 임시 Tomcat의 `http://127.0.0.1:18085/sample/`만 사용하며 목록·폼·저장 응답의 서버 식별자를 확인한다. 임의의 WAR나 외부 DB를 검사하는 용도가 아니다.

## 다섯 화면의 통과 조건

[Chrome 자동화](board43.py)는 [목록](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleList.jsp)과 [등록·수정 폼](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/webapp/WEB-INF/jsp/egovframework/example/sample/egovSampleRegister.jsp)의 링크를 직접 누른다. [검색 SQL](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/resources/egovframework/sqlmap/example/mappers/EgovSample_Sample_SQL.xml)의 `Name`은 등록자가 아니라 **카테고리명 부분 일치**다. 매번 새 10자리 16진수 표식을 카테고리명에 넣고 등록자에도 같은 값을 쓴다.

| 파일 | 확인하는 값 |
| --- | --- |
| `list.png` | 초기 목록에 데이터가 있다. 등록하기 전 새 표식으로 `Name`을 검색해 0건인지 확인한다. |
| `create.png` | 한글 카테고리명·설명, `Yes`, 표식과 같은 등록자를 입력한 등록 직전 화면이다. |
| `detail.png` | 등록 후 새 목록에서 표식으로 한 건을 찾고 발급 ID로 다시 한 건을 찾는다. ID 링크를 열어 ID·이름·설명·사용 여부·등록자 모두를 대조한다. |
| `updated.png` | 이름·설명을 바꾸고 `No`로 수정한다. 두 검색과 상세 조회를 반복해 같은 ID·등록자와 변경한 세 값을 확인한 경우에만 그 행을 삭제한다. |
| `deleted.png` | 삭제 후 첫 페이지부터 표식과 ID를 따로 검색한다. 둘 다 0건이어야 하며 마지막 ID 검색 화면을 저장한다. |

[컨트롤러](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/src/main/java/egovframework/example/sample/web/EgovSampleController.java)의 등록·수정·삭제는 POST 후 목록으로 리디렉션해야 한다. 화면은 1440×1000 뷰포트에서 전체 페이지를 찍는다. 성공하면 전용 폴더에 PNG 다섯 장과 `result.json`을 남긴다. `sample`은 v4.3.0 커밋, `war_sha256`은 실제 배포 복사본의 해시다. [보고서](report.md)가 화면별 해시를 다시 확인한다. 실패하면 기존 화면을 섞지 말고 원인을 고친 뒤 전체 과정을 다시 실행한다.

## Servlet API 두 JAR 제외 실험

기준 실행을 마친 같은 셸에서 [비교 도구](../../tools/servlet_trial.py)로 새 WAR를 만든다. `--baseline-war`에는 **제외 전** WAR를 주고, `--war`에는 **제외 후** WAR를 준다. `WEB-INF/lib/javaee-api-8.0.1.jar`와 `WEB-INF/lib/servlet-api-2.5.jar` 두 항목만 없어야 하며, 남은 항목의 이름과 내용이 하나라도 다르면 기동하지 않는다.

```bash
variant="$work/without-servlet-api.war"
python3 -m tools.servlet_trial --run "$run" --output "$variant"
python3 -m tools.board_ci --line line43 --home "$home" --war "$variant" \
  --baseline-war "$war" --screenshots "$work/screens43-trial"
python3 -m tools.board_report --line line43 --screenshots "$work/screens43-trial" --output "$work/board43-trial.html"
```

두 결과는 소스 커밋이 같으므로 폴더와 WAR 해시로 구별한다. 두 실행 모두 통과하더라도 해당 Tomcat·Chrome·내장 DB에서 확인한 게시판 동작에 한정된다. 다른 컨테이너에서의 클래스 로딩, 운영 DB, 보안 조치 효과까지 입증하지 않는다.
