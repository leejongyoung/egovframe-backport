# 실행환경 #503 소스 위치 대조

2026-12-29 KST · 내부 검토용, 미승인·미제출. **소스 JAR을 찾는 방법은 안내할 수 있습니다. 이 소스로 배포 바이너리를 만들었다는 근거는 확인하지 못했습니다.**

**중복 판단:** 새 이슈나 센터 문의 대신 [기존 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503) 한 곳에서 조회 예시를 제안하는 안을 남깁니다. 저장소 주소 추가 요청은 이미 충족됐습니다. 변경 내역과 포크 공개를 다시 요청하기보다, 배포 JAR 한 건에 대응하는 공개 기록이 있는지만 묻습니다. [의견 초안](issue-503.md)은 게시하지 않았습니다.

- [이슈 API](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503)의 `updated_at`은 `2026-12-20T14:37:37Z`이며 열림·잠금 없음·댓글 0건입니다. [댓글 목록](https://api.github.com/repos/eGovFramework/egovframe-runtime/issues/503/comments)도 빈 배열이었습니다. 아래 센터 공지와 FAQ는 이슈 답변이 아닙니다.
- [공식 main](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits/main)은 `89b47b26edfc57d2033fe04412ddd9e45960fd31`입니다. [현재 README 원문](https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/main/README.md)의 SHA-256은 [적용 시험 원문](readme-change.md)과 같은 `1f25609aa863bc4afd5a4f7dd173c4cb45b4f0dda236595a22b1d17510714235`였습니다. 모듈 설명에 `spring-webmvc`가 나오지만 `-sources.jar`를 찾는 예시는 없었습니다.

| 요청 | 확인한 범위 |
| --- | --- |
| 자체 빌드별 변경 내역 | [센터 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 [목록 대조](../history/reconciliation.md)에 따르면 본문의 `CVE-2026-47884`·`CVE-2026-47890`은 모두 `5.1.0-Beta-2`의 Spring Framework `egov.2` 조치 목록에 있습니다. 이 계열별 발표만으로는 각 수정 커밋과 개별 모듈 JAR의 대응을 알 수 없습니다. |
| 포크나 패치 위치 | 소스 JAR에서 파일을 열어 볼 수 있지만, 자체 빌드의 포크·패치 위치나 빌드에 사용한 커밋을 알려 주지는 않습니다. |
| README에 Maven 주소 기재 | [main의 버전 표](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L135-L137)와 [저장소 설정](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/README.md#L202-L213)에 버전과 주소가 이미 있습니다. 주소를 반복하지 않고 관리 버전에서 소스 JAR까지 찾아가는 예시를 제안합니다. |

## 한 파일로 구분하기: `DispatcherServlet.java`

본문의 `5.1.0`은 실행환경 [루트 POM 버전](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml#L7)입니다. 이 POM의 [Spring 버전](https://github.com/eGovFramework/egovframe-runtime/blob/89b47b26edfc57d2033fe04412ddd9e45960fd31/pom.xml#L73)도 아래 [의견 초안](issue-503.md)의 기준인 [실행환경 v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/tree/v5.1.0-Beta-2)와 같습니다. 실행환경 태그는 Spring 자체 빌드의 소스 태그가 아닙니다.

1. 루트 POM의 [버전 속성](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73)과 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)를 따라가면 [Spring Framework BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom)이 `org.springframework:spring-webmvc:6.2.19-egov.2`를 관리합니다. [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom)의 좌표도 같습니다. SCM 주소는 [Spring 원본 저장소](https://github.com/spring-projects/spring-framework)를 가리킵니다.
2. [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar)에는 `org/springframework/web/servlet/DispatcherServlet.java`가, [바이너리 JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.jar)에는 같은 경로의 `DispatcherServlet.class`가 있습니다. 바이너리의 `Implementation-Version`은 `6.2.19-egov.2`이지만 두 JAR의 매니페스트에는 소스 커밋이 없습니다. 파일명과 버전 일치만으로 이 소스에서 해당 바이너리를 빌드했다고 판단하지 않습니다.

3. 비교점으로 Spring의 [v6.2.19 태그](https://api.github.com/repos/spring-projects/spring-framework/git/ref/tags/v6.2.19)가 가리키는 [고정 커밋의 원문](https://raw.githubusercontent.com/spring-projects/spring-framework/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/spring-webmvc/src/main/java/org/springframework/web/servlet/DispatcherServlet.java)을 골랐습니다. 아래처럼 `.java` 하나만 꺼내 비교하면 두 파일은 줄바꿈 변환 없이 **63,346바이트가 모두 같고** SHA-256은 `9693a9bfa5d4bf8725336553654a227525bcd044ef9ae641dd2fb30c5b43b6b9`입니다. 이는 JAR 전체의 해시가 아닙니다.

## 다른 프로젝트에서 찾는 방법

1. 프로젝트의 의존성 트리에서 실제로 선택된 모듈과 버전을 먼저 확인합니다. 예를 들어 해당 Maven 모듈에서 `mvn dependency:tree -Dincludes=org.springframework:spring-webmvc`를 실행합니다. BOM은 버전을 관리할 뿐 모듈을 추가하지 않습니다. 결과가 비면 이 예시의 버전을 대신 쓰지 않습니다. WAR 배포본을 확인할 때는 `WEB-INF/lib`와 서버 제공 라이브러리도 별도로 봅니다.
2. README의 저장소 주소 뒤에 `groupId의 점을 /로 바꾼 경로/artifactId/version/`을 붙입니다. 이 예시는 `org/springframework/spring-webmvc/6.2.19-egov.2/`입니다. 그 아래에서 `artifactId-version.pom`, `artifactId-version.jar`, `artifactId-version-sources.jar`를 찾습니다. `sources`는 분류자이며 버전의 `-egov.2`를 지우지 않습니다.
3. 소스 JAR을 열어 패키지 경로 아래의 `.java`를 읽습니다. 클래스 이름이 같아도 패키지가 다르면 다른 파일입니다. 소스 JAR이 없으면 해당 좌표에서 조회하지 못한 것으로 기록합니다. 다른 버전의 소스를 대신 연결하지 않습니다.

## 의견 초안의 네 링크 재검사

저장소 루트에서 Python 3.12로 실행합니다. 아래 예시는 초안의 링크를 좌표에서 만든 주소와 먼저 대조합니다. 센터에는 직접 HTTPS GET만 보내며 리디렉션을 따라가지 않습니다. 파일을 저장하거나 Maven 캐시를 사용하지 않습니다.

```sh
python3 - <<'PY'
import csv
import hashlib
import http.client
import io
import re
import zipfile
from pathlib import Path

host = "maven.egovframe.go.kr"
version = "6.2.19-egov.2"
module = "spring-webmvc"
draft = Path("contribution/issue-503.md").read_text(encoding="utf-8")
links = re.findall(r"\]\((https://maven\.egovframe\.go\.kr/[^)]+)\)", draft)
files = [
    ("artifacts/poms.csv", "spring-framework-bom", ".pom"),
    ("artifacts/poms.csv", module, ".pom"),
    ("upstream/sources.csv", module, "-sources.jar"),
    ("artifacts/checksums.csv", module, ".jar"),
]
if len(links) != len(files):
    raise SystemExit("초안의 Maven 링크 수 변경")
entry = "org/springframework/web/servlet/DispatcherServlet"
for url, (index, artifact, suffix) in zip(links, files, strict=True):
    name = f"{artifact}-{version}{suffix}"
    path = f"/maven/org/springframework/{artifact}/{version}/{name}"
    if url != f"https://{host}{path}":
        raise SystemExit(f"초안의 주소 또는 순서 변경: {name}")
    with open(index, newline="", encoding="utf-8") as f:
        row, = (r for r in csv.DictReader(f) if r["url"] == url)
    conn = http.client.HTTPSConnection(host, timeout=20)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            raise SystemExit(f"{name}: HTTP {response.status}")
        data = response.read()
    finally:
        conn.close()
    digest = hashlib.sha256(data).hexdigest()
    if digest != row["sha256"]:
        raise SystemExit(f"{name}: SHA-256 불일치 {digest}")
    if suffix.endswith(".jar"):
        with zipfile.ZipFile(io.BytesIO(data)) as jar:
            if suffix == "-sources.jar":
                source = jar.read(entry + ".java")
                if hashlib.sha256(source).hexdigest() != "9693a9bfa5d4bf8725336553654a227525bcd044ef9ae641dd2fb30c5b43b6b9":
                    raise SystemExit("예시 Java 파일 불일치")
            else:
                jar.getinfo(entry + ".class")
    print(name, len(data), digest)
PY
```

직접 조회한 크기는 위 순서대로 **6,007 · 3,012 · 856,341 · 1,095,341바이트**입니다. 네 줄이 모두 출력되고 정상 종료해야 합니다. 비교 대상은 내부 기록과 예시 파일이며 공급자의 서명이나 빌드 증명은 아닙니다. Spring 원문과 다시 비교할 때는 위 고정 커밋 링크에서 받은 파일에 `shasum -a 256 DispatcherServlet.java`를 실행합니다.

한 파일이 같아도 `v6.2.19`에서 빌드했다거나 다른 파일에 변경이 없다는 뜻은 아닙니다. 모듈 POM에는 `scm/tag`가 없고 [리비전 대조](../upstream/origins.csv)도 `insufficient-evidence`입니다. 이 비교로 두 CVE의 반영·미반영을 판정하지 않습니다.

**공개 자료 대조:** 센터 Maven 네 파일을 직접 HTTPS GET으로 다시 받아 모두 HTTP 200과 보관본 SHA-256 일치를 확인했습니다. [POM 기록](../artifacts/poms.csv)·[소스 기록](../upstream/sources.csv)·[바이너리 기록](../artifacts/checksums.csv)과 [공지·FAQ 대조](../history/reconciliation.md)를 함께 확인합니다. 센터 공지·FAQ 두 페이지도 직접 조회됐습니다. 파일을 받을 수 있다는 사실은 자체 빌드의 출처를 확인했다는 뜻이 아닙니다.

## #503 의견을 게시하기 전 확인할 조건

- **필요한 답:** `org.springframework:spring-webmvc:6.2.19-egov.2`의 배포 JAR을 만든 기준 Spring 커밋과 센터 수정본(포크 커밋 또는 순서가 있는 패치), 함께 게시된 소스 JAR과의 관계를 확인할 공개 기록은 어디인가요? 두 공지 항목별로 어느 수정이 어느 모듈에 들어갔는지도 구분해야 합니다. [공급자 답변 대조 기준](supplier.md)에 따라 확인된 범위만 기록합니다.
- **중복 확인:** #503 본문·댓글, 최신 README, 센터 공지와 FAQ를 다시 읽습니다. 빌드 기록이 공개됐다면 해당 질문을 빼고, 조회 예시가 추가됐다면 README 제안을 뺍니다. 둘 다 해결됐거나 이미 답변을 기다리는 내용뿐이면 게시하지 않습니다. 이슈가 닫히거나 잠기면 다른 경로로 자동 전환하지 않습니다. [센터 문의](packet.md)와 같은 질문은 한 곳에서만 다룹니다. 문안을 바꾸면 기존 검토 결과를 승계하지 않습니다.
- **링크 확인:** [의견 초안](issue-503.md)의 Maven 네 링크에서 직접 받은 파일의 SHA-256을 위 기록과 대조하고 소스 JAR에서 예시 경로를 확인합니다. 조회 실패나 해시 차이가 있으면 게시를 보류합니다.
- **제안 범위:** [문안과 대상에 대한 별도 승인](approval.md)을 받은 뒤에만 기존 #503에 의견을 남깁니다. [README 예시](readme-change.md)는 독자가 버전 표에서 BOM 관리 버전을 거쳐 같은 좌표의 `-sources.jar`를 찾을 수 있으면 충분합니다. 대상 브랜치와 문서 시험 방법은 PR 전에 협의하며, 이 예시로 #503을 닫지 않습니다.
