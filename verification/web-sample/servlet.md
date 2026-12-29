# 실행환경 4.3.2 웹 예제에서 Servlet API 중복 포장 분리하기

[웹 예제 v4.3.0의 파생 빌드](line43.md) 한 개를 기준으로 삼는다. **기준 WAR는 보존**하고 `WEB-INF/lib/`에서 아래 두 JAR만 뺀 비교본을 만든다. 원본 소스, 파생 POM, Maven 캐시와 컨테이너 라이브러리는 바꾸지 않는다. 공식 패치나 배포용 WAR가 아니다.

2026-12-29 기준 빌드의 원본 시험은 3/3 통과, WAR SHA-256은 `18bfcce986179b2c8096dcca020b36160a2ed48922907d91a799c587aa0e20e2`였다. 전체 WAR 해시는 이 빌드의 식별값이지 새 빌드의 고정값이 아니다. `javax.servlet:javax.servlet-api:4.0.1`은 `provided`로 빠졌지만 **다른 좌표** 두 개가 각각 `javax/servlet/Servlet.class`를 담고 있다.

| [예제 POM](https://github.com/eGovFramework/egovframe-web-sample/blob/d5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9/pom.xml#L66-L91)의 직접 의존성 → 제외 후보 | 기준 WAR에서 뺄 JAR | SHA-256 |
| --- | --- | --- |
| [org.egovframe.rte:org.egovframe.rte.psl.dataaccess:4.3.2](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.dataaccess/4.3.2/org.egovframe.rte.psl.dataaccess-4.3.2.pom) → `javax:javaee-api` | [javaee-api-8.0.1.jar](https://repo.maven.apache.org/maven2/javax/javaee-api/8.0.1/javaee-api-8.0.1.jar) | `8c81515555e9be70f3760af53075dcc4fbbf4ca5f882fb1cb28fa113437d977d` |
| [javax.servlet.jsp.jstl:jstl-api:1.2](https://repo.maven.apache.org/maven2/javax/servlet/jsp/jstl/jstl-api/1.2/jstl-api-1.2.pom) → `javax.servlet:servlet-api` | [servlet-api-2.5.jar](https://repo.maven.apache.org/maven2/javax/servlet/servlet-api/2.5/servlet-api-2.5.jar) | `c658ea360a70faeeadb66fb3c90a702e4142a0ab7768f9ae9828678e0d9ad4dc` |

## 2026-12-29 · 실제 결과

기준 WAR 24,578,736바이트에서 비교본 22,783,582바이트로 줄었다. 비교본 SHA-256은 `a1161ecbb27bcf59b79f2bee2be62cc5bd7df02aa46488cc9d23198b89c4e3d4`다. 제외한 두 JAR 외 148개 항목의 내용이 같았고, 라이브러리는 61개에서 59개로, Servlet 클래스를 제공하는 WAR 내부 JAR은 2개에서 0개로 바뀌었다.

두 WAR 모두 [등록부터 삭제까지](board43.md) 통과했다. 아래는 비교본에서 수정한 글을 다시 연 화면이다. 여백만 잘랐다. 이 실험은 Tomcat이 Servlet API를 제공하는 조건에서의 기능 대조다. Maven 의존성 변경이나 모든 Java EE 기능의 호환성 판정으로 확대하지 않는다. [응답 시간 측정](timings.md)은 분리한다.

![Servlet API 두 JAR을 제외한 WAR에서 한글 수정 내용과 사용여부 No를 다시 확인한 화면](screens/chrome43-trial.png)

## 같은 빌드에서 두 WAR 만들기

저장소 루트에서 Python 3.12로 실행한다. [기준 빌드](line43.md#독립-빌드와-오프라인-대조)가 출력한 `run`을 그대로 쓴다. `RUN/maven`과 고정 ZIP, 시험 결과가 남아 있어야 한다. `--output`은 작업 공간 밖의 **새 파일**이어야 한다. 재시험 때는 새 경로를 쓴다.

```sh
set -eu
base="$run/v4.3.0/target/web-example-1.0.0.war"
work=build/phase7/19
trial="$work/control.war"
python3 -m tools.servlet_trial --run "$run" --output "$trial"
```

[생성 도구](../../tools/servlet_trial.py)는 다운로드나 재빌드 없이 [기준 검증](../../tools/web43.py)과 두 JAR의 해시 검사를 수행한다. 새 WAR를 다시 열어 중복 경로를 거부하고, 두 경로 외에는 항목의 추가·삭제나 압축을 푼 바이트의 차이가 없는지 확인한다. 이번 입력은 디렉터리를 포함해 150개 항목이므로 **148개 일치, JAR 61 → 59개, Servlet 제공 JAR 2 → 0개**가 통과 조건이다. `WEB-INF/classes`의 직접 클래스와 나머지 JAR의 루트 및 `META-INF/versions/<번호>/`도 검사한다. ZIP 압축 바이트나 헤더가 같다는 뜻은 아니다. 검사를 통과한 파일만 출력 경로에 연결하므로 하드 링크를 지원하는 로컬 파일 시스템을 쓴다.

## 두 번의 게시판 시험과 원복

[4.3 게시판 시험](board43.md)의 JDK 8·Chrome·Playwright 환경에서 `home`을 같은 Tomcat 9.0.125 경로로 둔다. 같은 포트를 쓰므로 순차 실행한다. 매번 임시 배포 디렉터리와 메모리 DB를 새로 만든다.

```sh
python3 -m tools.board_ci --line line43 --home "$home" --war "$base" \
  --screenshots "$work/base-screens"
python3 -m tools.board_ci --line line43 --home "$home" --war "$trial" \
  --baseline-war "$base" --screenshots "$work/trial-screens"
for side in base trial; do
  python3 -m tools.board_report --line line43 --screenshots "$work/$side-screens" \
    --output "$work/$side.html"
done
```

[두 보고서](report.md)의 WAR SHA-256을 생성 도구 출력과 각각 대조한다. 각 실행에서 등록·조회·수정·재조회가 같은 글인지, 삭제 후 이름과 ID 검색이 모두 0건인지 확인한다. 화면이나 결과 파일을 섞지 않는다. 한쪽이라도 실패하면 그 조합은 통과가 아니다. **원복은 기준 WAR로 첫 번째 명령을 다시 실행**하면 된다. JAR을 다시 삽입하거나 캐시를 복구할 필요가 없다. 실행 시간 한 쌍만으로 성능 개선을 판단하지 않는다.

## Maven 변경을 검토한다면

표의 각 직접 의존성 안에 해당 행 오른쪽 좌표의 `groupId`와 `artifactId`를 [개별 `exclusions/exclusion`으로 지정](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html#dependency-exclusions)하는 안이다. 직접 선언한 `javax.servlet-api:4.0.1`의 `provided`는 유지한다. 이번 실험에서는 적용하지 않았다.

- WAR에서 두 파일만 빼는 것과 Maven 의존성 그래프 변경은 다르다. [Java EE POM](https://repo.maven.apache.org/maven2/javax/javaee-api/8.0.1/javaee-api-8.0.1.pom)의 `com.sun.mail:javax.mail:1.6.2`와 [그 하위 의존성](https://repo.maven.apache.org/maven2/com/sun/mail/javax.mail/1.6.2/javax.mail-1.6.2.pom) `activation`은 비교본에 남는다. Maven 제외 시에는 다른 경로가 없다면 함께 빠진다. 별도 빌드에서 `dependency:tree -Dverbose`, 시험 클래스 경로와 WAR 전체 목록을 전후 대조하고 원본 시험과 게시판 시험을 모두 다시 수행해야 한다.
- `javaee-api`에는 `javax.persistence.EntityManager`, `javax.transaction.UserTransaction`, `javax.jms.JMSContext`도 들어 있다. [Tomcat 9의 클래스 로딩 규칙](https://tomcat.apache.org/tomcat-9.0-doc/class-loader-howto.html)만으로 이들 API의 공급까지 보장하지 않는다. `jsp-api-2.1.jar`, JSTL, EL 관련 JAR도 이번 정리 대상이 아니다. 이 검사는 `Servlet.class`의 포장 여부만 판정하며 실제 로딩 출처, 모든 API 중복 해소, 다른 기능이나 운영 환경의 호환성을 입증하지 않는다.
