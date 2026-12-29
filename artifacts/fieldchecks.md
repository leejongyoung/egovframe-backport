# 4.3.2 MVC에서 `FieldChecks`가 빠지는 경로

**2026-12-29 KST 기준.** `v4.3.2-Final`의 Git 모듈은 검증 라이브러리의 **리소스만** 조립한다. MVC가 상속하는 클래스는 센터 배포본에는 있지만, 같은 좌표를 루트에서 함께 빌드하면 그 클래스가 없는 JAR이 만들어진다. Git 이력에서 확인되는 변화는 `FieldChecks.java` 삭제가 아니라 **기존 의존성을 루트의 빌드 대상으로도 선택하기 시작한 것**이다. 배포본에 클래스를 넣은 실제 명령은 확인되지 않았다.

## 1. 어느 시점에 입력이 달라졌나

[모듈 경로 이력](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits?sha=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9&path=Presentation/spring-modules-validation&per_page=100)과 [루트 POM 이력](https://api.github.com/repos/eGovFramework/egovframe-runtime/commits?sha=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9&path=pom.xml&per_page=100)을 별도로 추적했다. 기준 커밋에 이르는 해당 경로의 공개 이력으로 한정한다.

| 시점 | Git에서 확인한 변경 |
|---|---|
| 2020-02-17 [초기 트리](https://github.com/eGovFramework/egovframe-runtime/tree/8e926238ac8f30de895c8f62e21d9356be84aa85/Presentation/spring-modules-validation) → 2020-11-24 [4.0.0 alpha](https://github.com/eGovFramework/egovframe-runtime/blob/ac34b9666a1b5dfbc154487a23c633c1b9de3856/Presentation/spring-modules-validation/pom.xml) | 처음부터 POM 1개와 리소스 10개다. 모듈의 groupId가 `egovframework.rte` → `org.egovframe.rte`로 바뀌었지만 [alpha MVC](https://github.com/eGovFramework/egovframe-runtime/blob/ac34b9666a1b5dfbc154487a23c633c1b9de3856/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L49-L53)는 `org.springmodules`를 참조했다. |
| 2022-03-02 [4.0.0 MVC](https://github.com/eGovFramework/egovframe-runtime/blob/ab5bef1981abbff9ebd31929602e6f44b98d8932/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L64-L68) → 2023-04-24 [4.1.0 MVC](https://github.com/eGovFramework/egovframe-runtime/blob/1da6c027548dd9049c1f47a5cebcf62f18488359/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L64-L68) | `org.egovframe.rte:spring-modules-validation:0.9`를 참조한다. [4.1.0 루트](https://github.com/eGovFramework/egovframe-runtime/blob/1da6c027548dd9049c1f47a5cebcf62f18488359/pom.xml#L36-L46)는 Presentation에서 MVC만 선택한다. |
| 2025-03-07 [4.3.0 직전](https://github.com/eGovFramework/egovframe-runtime/blob/2581c652a8d5577b026fa508f3d206faaf44b469/pom.xml#L36-L46) → [4.3.0 루트](https://github.com/eGovFramework/egovframe-runtime/blob/08cb9724f30caa75a19a8c31bac5c4cf24c97b85/pom.xml#L43-L46) | 루트에 `Presentation/spring-modules-validation`이 추가됐다. [MVC 좌표](https://github.com/eGovFramework/egovframe-runtime/blob/08cb9724f30caa75a19a8c31bac5c4cf24c97b85/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L65-L69)는 그대로다. 모듈 디렉터리의 변경 이력만 보면 놓치는 전환점이다. |
| 2026-11-17 [4.3.1](https://github.com/eGovFramework/egovframe-runtime/tree/5454aa0501e17b2683617d5f80e60d9ece67e0c3/Presentation/spring-modules-validation) → [4.3.2](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation) | 4.3.1에서 POM 들여쓰기와 리소스 6개의 바이트가 바뀌고, 4.3.2에서 POM에 UTF-8 속성이 추가됐다. 네 번의 모듈 변경 모두 `.java`·`.class`는 0개다. |

전체 이력이 있는 공식 [실행환경 저장소](https://github.com/eGovFramework/egovframe-runtime)의 루트에서 다음과 같이 대조할 수 있다. 얕은 복제본에서는 위 API의 커밋 목록과 각 커밋의 트리를 사용한다.

```sh
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
mod=Presentation/spring-modules-validation
for c in $(git log --format=%H "$rev" -- "$mod"); do
  git log -1 --format='%cs %H %s' "$c"
  git ls-tree -r "$c" -- "$mod"
done
git log -p -S'<module>Presentation/spring-modules-validation</module>' "$rev" -- pom.xml
```

## 2. Git의 조립 단계와 끊기는 지점

1. [루트의 모듈 목록](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L43-L46)과 [관리 버전](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L315-L319)에 더해 [MVC의 실제 의존성](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/pom.xml#L38-L41)이 있다. [Maven 3의 `-am`](https://maven.apache.org/guides/mini/guide-multiple-modules.html)은 이 관계를 따라 같은 빌드 안의 0.9를 MVC보다 먼저 만든다. 저장소에 같은 좌표의 다른 JAR이 있다고 해서 두 JAR의 내용이 합쳐지지 않는다.
2. [모듈 POM](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/pom.xml)은 루트를 부모로 두지 않는다. 별도 의존성, 소스 추가, 다른 JAR 풀기, 파서 생성 설정도 없다. `Fixed JBoss tld loading problem`은 설명이지 조립 지시가 아니다. [리소스 트리](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main/resources)의 `ValidWhenParser.g`와 `valang.jj`도 파일로 복사된다. 이 문법의 대상은 각각 `ValidWhenParser`, `ValangParser`이며 `FieldChecks`가 아니다.
3. [기존 JDK 8·Maven 3.9.16 부분 빌드](build-environment.md)에서 Resources 3.4.0이 10개 복사 → Compiler 3.15.0이 `No sources to compile` → JAR 3.5.0이 21,000바이트, 클래스 0개인 JAR 생성 → Install 3.1.4가 로컬 저장소에 설치했다. **0.9 자체는 성공**했으나 MVC Compiler 3.14.0은 [RteFieldChecks.java 21행의 import와 43행의 상속](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/org.egovframe.rte.ptl.mvc/src/main/java/org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.java#L18-L43)에서 실패했다. `org.apache.commons.validator.Field`와 누락된 `org.springmodules.validation.commons.FieldChecks`는 다른 클래스다.

[공식 빌드 안내](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/README.md#L288-L311)의 `mvn clean install`과 [contribution 브랜치 CI](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/.github/workflows/mavenBuild.yml#L11-L43)의 `mvn -B package --file pom.xml`에는 별도 클래스 공급 단계가 보이지 않는다. [`.gitignore`](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/.gitignore#L1-L34)가 `*.class`, `*.jar`, `target/`을 제외하지만, 어떤 파일을 실제로 그곳에 두고 빌드했는지까지 증명하지는 않는다.

## 3. 공개 배포물로 좁힐 수 있는 범위

[센터의 과거 사용 안내](https://www.egovframe.go.kr/docs/archive/egovframework/%EC%8B%A4%ED%96%89%ED%99%98%EA%B2%BD/rte3.9/ptl/security/jakarta_commons_validator.html)는 Spring Modules 0.9에서 검증 JAR을 사용하고 `FieldChecks`를 규칙에 연결한다. 빌드 절차가 아니라 소비 방법이다. 아래는 **현재 조회한 파일**을 디렉터리 제외, 상대 경로별 압축 해제 바이트로 비교한 결과다. 당시 게시 시점이나 변경 이력은 이 비교만으로 알 수 없다.

| 배포 경로 (`spring-modules-validation` 공통) | 관측 결과 |
|---|---|
| 센터 [egovframework/rte 0.9](https://maven.egovframe.go.kr/maven/egovframework/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | 475,084바이트. 내장 POM과 리소스 10개가 초기 Git 트리와 일치한다. |
| 센터 [org/springmodules 0.9](https://maven.egovframe.go.kr/maven/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | 475,015바이트. 경로와 달리 [POM](https://maven.egovframe.go.kr/maven/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)과 내장 POM의 groupId는 `org.egovframe.rte`다. 내장 POM과 리소스 10개는 alpha 트리와 일치한다. 원저자의 독립 배포본으로 세지 않는다. |
| 센터 [org/egovframe/rte 0.9](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9.jar) | 475,072바이트. 내장 POM과 리소스 10개는 4.3.2 Git과 일치한다. 위 두 센터 JAR과 **클래스 418개 전부가 경로·바이트 일치**한다. `org/springmodules` 경로의 JAR과 다른 파일은 매니페스트, 내장 POM, 리소스 6개(TLD 2개, `spring.schemas`, XSD 2개, JS 1개)다. |
| Maven Central [org.springmodules 0.8a](https://repo.maven.apache.org/maven2/org/springmodules/spring-modules-validation/0.8a/) | 459,893바이트. 407개 클래스 경로가 모두 센터 0.9에 있고 그중 395개는 바이트까지 동일하다. 12개는 다르고 센터에만 11개가 있다. 소스도 244개 중 233개가 동일하며 센터는 총 314개다. `FieldChecks.class`와 `FieldChecks.java`는 각각 일치한다. |

[Central 공개 목록](https://repo.maven.apache.org/maven2/org/springmodules/spring-modules-validation/)에서 이 groupId의 0.9는 확인되지 않아 0.8a를 비교에만 썼다. [0.8a POM](https://repo.maven.apache.org/maven2/org/springmodules/spring-modules-validation/0.8a/spring-modules-validation-0.8a.pom)은 Spring, Commons Validator, ANTLR 등 의존성을 명시하며 기본 JAR의 `Ant-Version`은 `Apache Ant 1.6.5`다. 센터 0.9의 `Created-By: Maven JAR Plugin 3.4.1`, `Build-Jdk-Spec: 17`은 포장 정보다. 클래스 파일의 major는 47(350개)과 49(68개)로 나뉜다. **같은 클래스가 오래된 패키지에도 있다는 사실은 어떤 JAR을 풀었는지, 어느 JDK로 소스를 컴파일했는지의 증거가 아니다.**

[센터 소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)은 [이전 경로의 소스 JAR](https://maven.egovframe.go.kr/maven/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)과 파일 전체가 같다. `FieldChecks.java`는 `ValidWhenLexer`와 `ValidWhenParser`를 가져오며, `ValidWhenParser.java`에는 ANTLR 2.7.5, `ValangParser.java`에는 JavaCC 생성 표시가 있다. 생성본 사용과 재생성 중 어느 쪽이었는지는 알 수 없다. 원본 조립을 확정하려면 **클래스 입력의 출처와 해시**, 소스에서 만들었다면 **컴파일 의존성·파서 입력과 옵션**, 마지막으로 **리소스 중복 시 우선순위와 패키징 명령**이 필요하다.

### 배포물 대조 재현

아래 Python 3 표준 라이브러리 예시는 공개 파일을 메모리에서만 읽는다. 클래스나 소스를 프로젝트에 넣거나 실행하지 않는다. 센터 현재 경로의 기준 SHA-256은 [기록된 입력](build-inputs.json)과 대조한다. 결과 순서는 경로 수 두 개, 공통 경로 수, 바이트 일치 수, `FieldChecks`의 SHA-256이다.

```python
from hashlib import sha256
from io import BytesIO
from urllib.request import Request, urlopen
from zipfile import ZipFile

center = 'https://maven.egovframe.go.kr/maven/'
central = 'https://repo.maven.apache.org/maven2/'

def archive(root, group, version, classifier=''):
    name = 'spring-modules-validation'
    url = f'{root}{group}/{name}/{version}/{name}-{version}{classifier}.jar'
    with urlopen(Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (release evidence cache)'}), timeout=30) as response:
        data = response.read()
    print(url, len(data), sha256(data).hexdigest())
    with ZipFile(BytesIO(data)) as jar:
        return {f.filename: sha256(jar.read(f)).hexdigest() for f in jar.infolist() if not f.is_dir()}

for suffix, ext in [('', '.class'), ('-sources', '.java')]:
    current = archive(center, 'org/egovframe/rte', '0.9', suffix)
    others = [(center, 'org/springmodules', '0.9'), (central, 'org/springmodules', '0.8a')]
    if not suffix:
        others.append((center, 'egovframework/rte', '0.9'))
    for root, group, version in others:
        other = archive(root, group, version, suffix)
        a, b = ({p for p in files if p.endswith(ext)} for files in (other, current))
        print(len(a), len(b), len(a & b), sum(other[p] == current[p] for p in a & b),
              other['org/springmodules/validation/commons/FieldChecks' + ext])
        if version == '0.9':
            print(sorted(p for p in other.keys() | current.keys() if other.get(p) != current.get(p)))
```

## 4. 대조군: 센터 0.9를 의존성으로만 소비

**2026-12-29 KST 대조 결과:** 두 개의 새 Git 아카이브와 분리된 캐시로 아래 A/B를 실행했다. A는 validation JAR에 클래스 0개, MVC에서 `FieldChecks` 참조 실패였다. B는 센터 0.9 해시가 일치했고 의존 JAR의 `FieldChecks.class`와 빌드된 MVC의 `RteFieldChecks.class`를 모두 확인했다. [전체 모듈과 별도 MVC 시험](../verification/runtime/line43.md)의 대조 결과와 같다.

아래는 **재현 절차와 판정 기준**이다. 2절의 기존 관측과 구분한다. 공식 Git 루트에서 Bash, JDK 8, Maven 3.9.16과 동일한 저장소 설정을 사용한다. 두 번 모두 새 트리와 별도 로컬 저장소를 사용한다. 원본 POM이나 소스를 바꾸지 않고, 0.8a·과거 JAR·소스 JAR을 빌드에 넣지 않는다.

```bash
set -euo pipefail
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
work=$(mktemp -d)
echo "$work"
for side in git dep; do
  mkdir "$work/$side"
  git archive "$rev" | tar -xf - -C "$work/$side"
done
opts=(-B -ntp -DskipTests -Dmaven.javadoc.skip=true -Dmaven.source.skip=true)
mvc=org.egovframe.rte.ptl.mvc
validation=spring-modules-validation
field=org/springmodules/validation/commons/FieldChecks.class

# A: Git 모듈까지 선택. 실패 원인이 다르면 이 대조가 성립하지 않는다.
if (cd "$work/git" && mvn "${opts[@]}" -Dmaven.repo.local="$work/repo-git" \
    -pl ":$mvc" -am clean package) >"$work/git.log" 2>&1; then
  echo 'Git 빌드가 성공했으므로 기존 실패 조건과 다름' >&2; exit 1
fi
grep -F 'RteFieldChecks.java' "$work/git.log"
grep -F 'class FieldChecks' "$work/git.log"
jar tf "$work/git/Presentation/$validation/target/$validation-0.9.jar" >"$work/git.entries"
if grep -F '.class' "$work/git.entries"; then exit 1; fi

# B: 같은 MVC와 선행 모듈만 명시하고 -am을 쓰지 않는다.
(cd "$work/dep" && mvn "${opts[@]}" -Dmaven.repo.local="$work/repo-dep" \
    -pl ":org.egovframe.rte.root,:org.egovframe.rte.fdl.logging,:org.egovframe.rte.fdl.cmmn,:$mvc" \
    clean package) >"$work/dep.log" 2>&1
test ! -d "$work/dep/Presentation/$validation/target"
jar0="$work/repo-dep/org/egovframe/rte/$validation/0.9/$validation-0.9.jar"
printf '%s  %s\n' 0a777ae009f79810998f9ea98e1cef662c6e3625fc595874a5e6a532c6acac9e "$jar0" | shasum -a 256 -c -
jar tf "$jar0" | grep -Fx "$field"
jar tf "$work/dep/Presentation/$mvc/target/$mvc-4.3.2.jar" | grep -Fx 'org/egovframe/rte/ptl/mvc/validation/RteFieldChecks.class'
```

A가 해당 누락으로 실패하고 B의 해시·클래스·MVC 패키징이 모두 맞을 때만 **센터 의존성을 사용한 MVC 부분 빌드**로 판정한다. 내려받기 실패나 다른 컴파일 오류는 별개다. `clean`은 로컬 Maven 저장소를 비우지 않으므로 기존 `install` 결과를 B에 재사용하지 않는다. B의 성공도 검증 라이브러리 자체의 소스 재빌드, 테스트 통과, 전체 실행환경 재현 또는 센터 조립 방식의 확인을 뜻하지 않는다.
