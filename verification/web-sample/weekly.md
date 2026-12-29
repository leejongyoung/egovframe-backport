# 개발본 5.1.0 주간 웹 검증

[Web sample verification](../../.github/workflows/web-sample.yml)은 매주 월요일 09:47 KST에 예약 실행한다. 수동으로는 Actions에서 같은 이름의 **Run workflow**를 선택한다. PR·푸시로는 실행하지 않는다. 저장소 권한은 `contents: read`이며 한 Ubuntu 24.04 작업에서 빌드한 WAR를 그대로 브라우저 시험에 쓴다.

수동 실행에서만 **line43**을 고르면 [4.3.2 파생 WAR](line43.md)를 [별도 스크립트](build43.sh)로 새로 빌드하고 JDK 8·Tomcat 9.0.125에서 [게시판](board43.md)을 확인한다. 결과는 `web-sample-board-43/board.html` 한 파일이다. Servlet API를 뺀 실험본이 아니다. 수동 기본값과 기존 예약 실행은 **line51** 그대로다. [실제 호스팅 실행 기록](hosted.md)은 해당 커밋에서 수행한 범위만 나타낸다.

## line51에서 확인하는 내용

1. [웹 예제 ZIP `6e2493d4`](https://codeload.github.com/eGovFramework/egovframe-web-sample/zip/6e2493d4854118c4e36887424a53c361cc6a77f5)을 [고정 크기·SHA-256·커밋](../../tools/web_sample.py)과 대조한다. 기본 브랜치 최신본을 내려받지 않는다.
2. [빌드 스크립트](build-dev.sh)는 매번 새 `run-…/maven`에 [저장소 설정](settings.xml)으로 의존성을 받는다. [원본 POM](https://github.com/eGovFramework/egovframe-web-sample/blob/6e2493d4854118c4e36887424a53c361cc6a77f5/pom.xml)으로 `clean package`한 뒤 WAR 압축과 [원본 소스·시험 39건·클래스 경로·WAR](../../tools/web_compatibility.py)를 확인한다. 이때 [센터 Maven](https://maven.egovframe.go.kr/maven/)의 POM 3개와 실행환경 JAR 9개를 [기준 해시](center.csv)와 대조한다. [실행환경 소스 빌드](README.md#소스-빌드와-구분하기)로 대체하지 않는다.
3. Tomcat 10.1.63과 내장 HSQLDB에서 [게시판 시험](board.py)이 글을 등록·조회·수정하고 같은 글을 다시 찾아 삭제한다. 삭제 뒤 카테고리명과 ID로 검색해 모두 0건인지 확인한다. 성공한 실행의 `web-sample-board`에는 [다섯 화면](report.md)을 담은 `board.html`만 14일간 보관한다. 소스·캐시·WAR·로그·시험 XML·별도 PNG는 올리지 않는다.

2026-12-29 로컬에서 센터 배포 파일로 `clean package`와 원본 시험 **39/39**가 통과했다. WAR의 `WEB-INF/lib` 61개에 Servlet API·EL API/구현체·Spring Test는 포함되지 않았다. 주간 작업의 실제 수행 여부는 [Actions 실행 기록](../weekly.md)과 구별한다.

## 로컬에서 같은 순서로 실행하기

저장소 루트에서 Bash, Python 3.12, JDK 17, [Maven 3.9.16](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.tar.gz), Google Chrome과 한글 글꼴을 준비한다. CI는 [Ubuntu 이미지](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)의 Chrome 버전을 출력하고 `fonts-noto-cjk`를 설치한다. [Playwright 1.66.1](https://pypi.org/project/playwright/1.66.1/)은 설치된 [Chrome 채널](https://playwright.dev/python/docs/browsers#google-chrome--microsoft-edge)을 사용한다. 브라우저 버전 자체는 고정하지 않는다.

```bash
set -euo pipefail
JAVA_HOME=$(python3 -m tools.jdks --home 17)
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
war=$(bash verification/web-sample/build-dev.sh)
mkdir -p build/phase6
work=$(mktemp -d "$PWD/build/phase6/web.XXXXXXXX")
home="$work/apache-tomcat-10.1.63"
(
  cd "$work"
  file=apache-tomcat-10.1.63.tar.gz
  curl -fsSL "https://archive.apache.org/dist/tomcat/tomcat-10/v10.1.63/bin/$file" -o "$file"
  printf '%s  %s\n' 389f995f6b4abd81a5862b11ab3f239dcd22a158cd62ef97020aed6b1d6780a286f451a75db955d75495185217151373234970ddaf0de91ab3ed29cb0ded3ec3 "$file" | shasum -a 512 -c -
  tar -xzf "$file"
)
python3 -m venv "$work/venv"
source "$work/venv/bin/activate"
python3 -m pip install 'playwright==1.66.1'
python3 -m tools.board_ci --home "$home" --war "$war" --screenshots "$work/screens"
python3 -m tools.board_report --screenshots "$work/screens" --output "$work/board.html"
printf '화면 보고서: %s\n' "$work/board.html"
```

`127.0.0.1:18085`를 비워 둔다. 별도 서버를 먼저 띄우지 않는다. [Tomcat 배포본](https://archive.apache.org/dist/tomcat/tomcat-10/v10.1.63/bin/), Maven 의존성, 예제 ZIP을 받지 못한 경우와 해시 불일치, 시험 실패를 구분한다. 파일이 달라지면 원본과 출처부터 확인하고 기준을 자동 갱신하지 않는다. 성공해도 이 조합의 정상 기능을 확인한 것이며, 전체 의존성의 재현성이나 보안 조치 완료를 뜻하지 않는다.
