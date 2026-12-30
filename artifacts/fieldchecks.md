# 4.3.2 MVC에서 `FieldChecks`가 빠지는 경로

**2026-12-29 KST 기준.** `v4.3.2-Final`의 Git 모듈은 검증 라이브러리의 **리소스만** 조립한다. MVC가 상속하는 클래스는 센터 배포본에는 있지만, 같은 좌표를 루트에서 함께 빌드하면 그 클래스가 없는 JAR이 만들어진다. Git 이력에서 확인되는 변화는 `FieldChecks.java` 삭제가 아니라 **기존 의존성을 루트의 빌드 대상으로도 선택하기 시작한 것**이다.

센터 기본 JAR의 **클래스 418개 전부**가 [UBC PavLab에 보관된 Spring Modules 0.9](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/)와 경로·바이트까지 같다. 초기 Git 리소스와 이 보관본의 차이는 `valang.tld`의 값 하나다. **클래스 집합의 일치**는 확인했지만, 센터가 실제 사용한 원본 파일과 조립 명령은 확인되지 않았다.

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

### 센터 밖의 0.9와 대조

[Central 목록](https://repo.maven.apache.org/maven2/org/springmodules/spring-modules-validation/)에는 0.9가 없지만 [PavLab의 0.9 JAR](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar)은 475,758바이트, SHA-256 `511e5ec7e05eb615592bbc9fb6ef64167c50b6e790fa8fd82de9fa40d0db4040`이다. [저장소의 SHA-1](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.jar.sha1)과도 일치한다. 목록의 `2008-04-04`는 파일 수정일이고, 매니페스트의 공급자·버전은 `springmodules.dev.java.net`·`0.9-20080306135050`이다. [POM](https://maven2.pavlab.msl.ubc.ca/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9.pom)은 `org.springmodules` 좌표와 배포 상태만 담고 있다. 이 목록에는 소스 JAR이나 원저자 서명이 없다.

| 대조 | 확인한 차이 |
|---|---|
| Central 0.8a → PavLab 0.9 | `commons/` 아래 16개 클래스는 `FieldChecks`와 파서를 포함해 모두 동일하다. 변경 12개는 `bean/` 9개, `util/LibraryUtils` 1개, `valang/javascript/taglib/` 2개다. 추가 11개는 모두 `bean/` 아래다. 즉 이 차이는 센터에만 있는 변경이 아니다. |
| PavLab 0.9 → 센터 `egovframework/rte` 및 `org/springmodules` | 바뀐 파일은 `META-INF/MANIFEST.MF`와 `META-INF/valang.tld`, 추가된 파일은 Maven 내장 `pom.xml`·`pom.properties`뿐이다. 나머지 리소스 9개와 클래스 418개는 동일하다. |
| PavLab 0.9 → 센터 `org/egovframe/rte` | 클래스 변경·추가·삭제 0개. 리소스 10개 중 `spring.handlers`, `placeholder.txt`, 두 파서 문법은 동일하고 6개는 위 표와 같이 다르다. 매니페스트는 Ant 1.7.0·`1.5.0_13-119 (Apple Inc.)`에서 Maven JAR Plugin 3.4.1·JDK 17 표기로 달라졌고 Maven 메타데이터 2개가 추가됐다. |

클래스별 SHA-256과 경로를 정렬해 만든 목록의 SHA-256은 PavLab과 센터 세 경로 모두 `430a069d953e1420eb918870e36359982697354afcdeaf341a13548e10ebb50c`다. **기존 0.9 클래스에 Git 리소스를 결합했다는 가설**과 맞지만, JAR 전체의 일치나 특정 파일을 풀어 썼다는 증거는 아니다. 매니페스트만으로 클래스의 컴파일 JDK도 정할 수 없다.

### JBoss 설명과 실제 리소스 변경

PavLab의 `META-INF/valang.tld` 13행에서 `codebase` 태그의 `body-content` 값 `None`만 `empty`로 바꾸면 [초기 Git 파일](https://github.com/eGovFramework/egovframe-runtime/blob/8e926238ac8f30de895c8f62e21d9356be84aa85/Presentation/spring-modules-validation/src/main/resources/META-INF/valang.tld#L10-L13)과 위 두 과거 경로의 파일에 바이트까지 일치한다. [초기 POM](https://github.com/eGovFramework/egovframe-runtime/blob/8e926238ac8f30de895c8f62e21d9356be84aa85/Presentation/spring-modules-validation/pom.xml#L7)에 이미 JBoss 설명이 있다. [4.3.1](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/Presentation/spring-modules-validation/src/main/resources/META-INF/valang.tld#L13-L15)에서 줄 배치가 바뀌어도 [4.3.2의 값](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/src/main/resources/META-INF/valang.tld#L13-L15)은 여전히 `empty`다. 4.3.1에서 처음 고친 것이 아니다.

[JBoss AS 7.0.2.Final의 메타데이터 버전](https://github.com/jbossas/jboss-as/blob/6a5e47a88995a7c2e29584a18f9c8d2847b8f69b/pom.xml#L150)은 `7.0.0.Beta11`이다. 이 버전의 [TLD 파서](https://github.com/wildfly/metadata/blob/73c0b78746511eddbd467f9dcb4fd3638f6b4ef2/web/src/main/java/org/jboss/metadata/parser/jsp/TagMetaDataParser.java#L116-L118)는 값을 그대로 `BodyContentType.valueOf`에 넘긴다. [열거형](https://github.com/wildfly/metadata/blob/73c0b78746511eddbd467f9dcb4fd3638f6b4ef2/web/src/main/java/org/jboss/metadata/web/spec/BodyContentType.java#L30-L32)에 `empty`는 있고 `None`은 없다. 이 차이는 **배포 시 태그 설명자 처리**를 설명하며 MVC **컴파일 시 클래스 누락**과는 별개다. 센터가 사용한 JBoss 버전이나 실행 결과를 뜻하지 않는다.

[센터 소스 JAR](https://maven.egovframe.go.kr/maven/org/egovframe/rte/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)은 [이전 경로](https://maven.egovframe.go.kr/maven/org/springmodules/spring-modules-validation/0.9/spring-modules-validation-0.9-sources.jar)와 파일 전체가 같다. 리소스 10개는 CRLF를 LF로 바꾸면 모두 PavLab 0.9와 같다. 따라서 소스 JAR의 `None`을 그대로 쓰면 센터 기본 JAR과 달라진다. [파서 생성 표시와 클래스 대응](validation-inputs.md)만으로는 이 소스가 컴파일 입력이었다고 볼 수 없다. 원본 조립을 확정하려면 **클래스 입력의 출처와 해시**, 소스에서 만들었다면 **개정판·컴파일 의존성·파서 생성 여부와 옵션**, 마지막으로 **리소스 우선순위와 패키징 명령**이 필요하다.

### 배포물 대조 재현

아래 Python 3 예시는 공개 파일을 메모리에서만 읽는다. 센터 현재 경로는 [기록된 입력](build-inputs.json), PavLab은 위 SHA-256과 대조한다. 클래스 목록은 경로순으로 `SHA-256 소문자 16진수`, 공백 두 칸, 경로, LF를 이어 UTF-8로 계산한다. `변경·추가·삭제`는 첫 번째 JAR에서 두 번째 JAR로 갈 때의 경로다.

```python
from hashlib import sha256
from io import BytesIO
from urllib.request import Request, urlopen
from zipfile import ZipFile

center = 'https://maven.egovframe.go.kr/maven/'
central = 'https://repo.maven.apache.org/maven2/'
pavlab = 'https://maven2.pavlab.msl.ubc.ca/'
tld = 'META-INF/valang.tld'

def archive(root, group, version, classifier=''):
    name = 'spring-modules-validation'
    url = f'{root}{group}/{name}/{version}/{name}-{version}{classifier}.jar'
    with urlopen(Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (release evidence cache)'}), timeout=30) as response:
        data = response.read()
    print(url, len(data), sha256(data).hexdigest())
    with ZipFile(BytesIO(data)) as jar:
        return {f.filename: jar.read(f) for f in jar.infolist() if not f.is_dir()}

def compare(a, b, ext=''):
    x, y = ({p for p in files if p.endswith(ext)} for files in (a, b))
    changed = sorted(p for p in x & y if a[p] != b[p])
    print('일치', len(x & y) - len(changed), '변경', changed, '추가', sorted(y - x), '삭제', sorted(x - y))

def classes(files):
    paths = sorted(p for p in files if p.endswith('.class'))
    listing = ''.join(f'{sha256(files[p]).hexdigest()}  {p}\n' for p in paths)
    print(len(paths), sha256(listing.encode()).hexdigest())

ref = archive(pavlab, 'org/springmodules', '0.9')
classes(ref)
compare(archive(central, 'org/springmodules', '0.8a'), ref, '.class')
for group in ['egovframework/rte', 'org/springmodules', 'org/egovframe/rte']:
    jar = archive(center, group, '0.9')
    classes(jar)
    compare(ref, jar)
    print('TLD 값만 변경', ref[tld].replace(b'>None<', b'>empty<') == jar[tld])

src = archive(center, 'org/egovframe/rte', '0.9', '-sources')
compare(archive(center, 'org/springmodules', '0.9', '-sources'), src)
compare(archive(central, 'org/springmodules', '0.8a', '-sources'), src, '.java')
resources = [p for p in ref if not p.endswith('.class') and p != 'META-INF/MANIFEST.MF']
print('LF 대조', len(resources), [p for p in resources if src[p].replace(b'\r\n', b'\n') != ref[p]])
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

## 5. 원본 MVC 소스에서 JAR까지 오프라인으로 대조하기

[부분 빌드 도구](../verification/runtime/mvc43/run.py)는 위 A/B에 [로컬 FieldChecks 조립본](../verification/runtime/fieldchecks/README.md)을 쓰는 C를 더한다. 앞 절의 과거 실측과 별도 실행이다. `v4.3.2-Final` 커밋을 조건마다 새로 풀어 루트·MVC POM, validation 모듈 및 MVC `src/main` 전체를 확인한다. MVC 소스나 POM을 수정하지 않으며, 세 경우 모두 시험 컴파일·실행은 생략한다.

| 조건 | validation 0.9 공급 위치 | 판정 기준 |
|---|---|---|
| A `original` | 원본 `-pl :org.egovframe.rte.ptl.mvc -am` 리액터 | Git 리소스 10개·클래스 0개인 validation JAR 생성, MVC만 21·43행에서 실패(종료 1), MVC JAR 없음 |
| B `center` | 별도 캐시에 센터 POM·기본 JAR | validation 모듈 제외, 원본 MVC Java 26개 컴파일 및 패키징(종료 0) |
| C `subset` | 별도 캐시에 센터 POM과 `fieldchecks-local.jar`의 클래스 5개만 사용 | B와 동일한 모듈 선택 및 패키징(종료 0). B·C의 MVC 클래스 29개 경로·바이트 일치 필요 |

C는 **해당 실행 전용 캐시**에만 부분 조립 JAR을 0.9 의존성으로 놓는 실험이다. 센터 0.9 전체를 대체할 수 없으며 `install`·`deploy`하지 않는다. 비교용 센터 MVC JAR은 컴파일 입력이 아니다.

JDK 8u514와 Maven 3.9.16으로 세 조건을 실행한 결과 A는 예상한 두 줄에서 컴파일에 실패했고 B와 C는 성공했다. B와 C의 MVC 클래스 29개는 서로 같았지만 **센터가 배포한 MVC의 클래스 29개와는 모두 달랐다**. 두 대조군 모두 센터와 일반 리소스 차이는 없었고 JAR 전체 해시는 달랐다. 시험은 생략했으므로 이 결과를 실행환경 회귀 통과 수에 더하지 않는다.

저장소 루트에서 JDK 8u514, Maven 3.9.16과 아래 로컬 입력을 사용한다. `--objects`는 [원본 Git 객체](../verification/runtime/line43.md), `--cache`는 4절 A의 validation 0.9 좌표가 없는 캐시, `--center`는 [원장](build-inputs.json) 기준 validation 0.9 POM·기본 JAR 및 MVC 4.3.2 기본 JAR이 있는 Maven 경로다. `--fieldchecks`에는 조립 JAR과 `fieldchecks.json`이 필요하다.

```bash
export JAVA_HOME="$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8)"
mise exec python@3.12.16 -- python -B -m verification.runtime.mvc43.run \
  --objects build/phase5/runtime/objects.git --cache build/phase7/mvc-control.12xLvchD/repo-git \
  --center build/phase7/center --fieldchecks build/phase13/09/local
```

`build/phase13/10/run-*/` 아래 각 조건의 `maven.log`와 `result.json`을 구분해 읽는다. B·C의 `source43/Presentation/org.egovframe.rte.ptl.mvc/target/org.egovframe.rte.ptl.mvc-4.3.2.jar`에서는 컴파일 출력, 내장 POM, `taglib.tld`를 확인한다. `mvc.differences`는 **센터 MVC 배포본 대비** 압축 해제 차이이며 두 대조군끼리의 일치와 구별한다. 최상위 `result.json`과 도구 종료 0은 위 세 판정이 맞았다는 뜻이다. **원본 빌드 실패는 그대로이며 후보는 HOLD**다.

### 같은 이름의 JAR 중 `javac`가 읽은 `FieldChecks` 확인

B·C의 MVC 출력만으로는 어느 상위 클래스를 읽었는지 알 수 없다. 보관한 두 캐시의 `spring-modules-validation-0.9.jar`를 각각 [센터 원장](build-inputs.json)과 [부분 조립본 고정값](../verification/runtime/fieldchecks/assemble.py)에 대조하면 `org/springmodules/validation/commons/FieldChecks.class`는 **센터 13,603바이트**(`6d2c7b35fe57…`), **부분 조립본 13,567바이트**(`29a28247118e…`)로 다르다. 해시는 압축을 푼 클래스의 SHA-256 앞 12자리다.

[선택 진단](../verification/runtime/mvc43/priority.py)은 B의 원본 `RteFieldChecks.java`와 `RteGenericValidator.java`만 JDK 8u514로 다시 컴파일한다. 고정된 외부 의존성 다섯 개에 B 단독·C 단독·B 뒤 C·C 뒤 B를 각각 앞세운다. `javac -verbose`의 검색 순서와 단 한 번의 로드 경로가 첫 번째 JAR의 **절대 경로와 내부 클래스 경로**에 맞아야 한다. 센터가 필요한데 조립본이 앞서는 경우도 컴파일 성공과 별개로 구별한다. 네 조건의 MVC 출력은 서로 같아야 하고 두 JAR을 모두 뺀 대조는 21·43행의 상위 클래스 누락으로 실패해야 한다.

```bash
export JAVA_HOME="$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8)"
MVC_RUN=build/phase13/10/run-j3a_jdve
mise exec python@3.12.16 -- python -B -m verification.runtime.mvc43.priority --run "$MVC_RUN"
# 첫 줄에 출력된 build/phase15/09/run-* 경로를 DIAG에 지정한 뒤 재컴파일 없이 대조
mise exec python@3.12.16 -- python -B -m verification.runtime.mvc43.priority --run "$MVC_RUN" --verify "$DIAG"
```

`result.json`의 `archives`는 원본 JAR과 내부 클래스의 지문, `runs`는 조건별 옵션·로그 지문·종료 코드·출력 및 성공 시 선택된 JAR과 클래스의 SHA-256이다. 이 진단은 **새 국소 컴파일**의 출처만 보여 준다. 기존 Maven 실행의 로드 기록이나 공급자의 조립 명령을 소급해 확인하지 않으며 후보는 HOLD다.

## 6. Validation을 제외하지 않고 MVC 리액터 복원하기

5절 B·C와 달리 **원본과 파생본 모두** `-pl :org.egovframe.rte.ptl.mvc -am clean package`로 루트·logging·cmmn·Validation·MVC 다섯 프로젝트를 선택한다. JDK와 Maven, 오프라인 설정, 시험 생략 조건은 5절과 같다. `--assembly`에는 [Java 314개로 별도 조립한 Validation](../verification/runtime/validation/README.md)의 `spring-modules-validation-0.9.jar`와 `receipt.json`이 있는 디렉터리를 지정한다. 센터의 기본 JAR은 대조용이다.

```bash
export JAVA_HOME="$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8)"
mise exec python@3.12.16 -- python -B -m verification.runtime.mvc43.run \
  --objects build/phase5/runtime/objects.git --cache build/phase7/mvc-control.12xLvchD/repo-git \
  --center build/phase7/center --assembly build/phase9/03
```

`build/phase14/12/run-*/`에 독립된 Git 사본과 캐시 두 개가 생긴다. `original`은 손대지 않는다. `reconstructed`에서만 조립본의 클래스 경로·major와 Git 리소스 10개, 조립 영수증을 대조한 뒤 `Presentation/spring-modules-validation/src/main/resources/`에 **클래스 418개만 추가**한다. 기존 파일·POM·MVC 코드는 바꾸지 않는다. `clean` 뒤에 Maven이 복사한 `target/classes`와 만든 Validation JAR의 클래스·리소스를 입력과 바이트 단위로 대조한다. 두 캐시 모두 실행 전후 Validation 0.9 좌표가 없어야 한다. 되돌리려면 해당 실행 디렉터리만 폐기한다.

| `result.json`의 `runs` | Validation에서 복사하는 파일 | 도구가 요구하는 Maven 결과 |
|---|---|---|
| `original` | Git 리소스 10개 | Validation 성공, MVC만 `RteFieldChecks.java` 21·43행에서 실패(종료 1), MVC JAR 없음 |
| `reconstructed` | 같은 10개와 조립 클래스 418개 | 5/5 성공(종료 0), MVC 소스 26개 컴파일, `RteFieldChecks.class` 포함 29개 클래스 패키징 |

도구 종료 0은 **누락된 클래스를 보충한 파생본**에서만 같은 리액터 선택으로 MVC를 만들었다는 뜻이다. `supplement`는 별도 컴파일한 입력, `validation`은 이번 리액터가 만든 JAR, `mvc.differences`는 센터 MVC와의 차이다. 이는 원본만으로 빌드 성공, 센터의 실제 조립 명령 확인, 전체 모듈 복원 또는 회귀 시험 통과가 아니다. **4.3.2·5.1.0-Beta-2와 `egov.3` 모두 HOLD**다.

2026-12-30 재실행(`build/phase14/12/run-zym7gdjn`)에서 `original`은 MVC `RteFieldChecks.java` 21·43행 실패로 종료 1, `reconstructed`는 5/5 성공(종료 0)·MVC 클래스 29개 패키징이 재확인됐다. 판정은 HOLD 그대로다.
