# Spring Framework 소스는 어디까지 확인됐나

2026-12-29 KST 기준, **4.3.2는 `5.3.39-egov.2` 22개, 5.1.0-Beta-2는 `6.2.19-egov.2` 23개** 모듈을 관리합니다. 이전 `5.3.39-egov.1` 22개를 포함한 센터 67개 좌표 모두 소스와 바이너리 JAR을 확인했습니다. 이 파일들을 만든 센터 수정 커밋과 빌드 기록은 확인하지 못했습니다.

## 실행환경 태그별 배포 좌표

첫 열은 [실행환경 커밋](../artifacts/releases.csv)의 루트 POM입니다. `spring.framework.version`을 [4.3.2](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L339-L345)와 [Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514)가 각각 가져오는 `org.springframework:spring-framework-bom`에 적용합니다. 버전 링크는 BOM POM, 마지막 열은 `spring-core` 소스 JAR입니다. 좌표 수에는 BOM을 포함하고 소스 수에서는 제외합니다.

| 실행환경 | Framework 버전 | 좌표 | 소스 확인 / 대상 | 소스 예시 |
|---|---|---:|---:|---|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml) | [5.3.39-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.1/spring-framework-bom-5.3.39-egov.1.pom) | 23 | 22 / 22 | [센터](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.1/spring-core-5.3.39-egov.1-sources.jar) |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L81) | [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/5.3.39-egov.2/spring-framework-bom-5.3.39-egov.2.pom) | 23 | 22 / 22 | [센터](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.2/spring-core-5.3.39-egov.2-sources.jar) |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml) | [6.2.19](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/6.2.19/spring-framework-bom-6.2.19.pom) | 24 | 23 / 23 | [Maven Central](https://repo.maven.apache.org/maven2/org/springframework/spring-core/6.2.19/spring-core-6.2.19-sources.jar) |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73) | [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) | 24 | 23 / 23 | [센터](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/6.2.19-egov.2/spring-core-6.2.19-egov.2-sources.jar) |

6.2.19 두 BOM에는 5.3.39 계열보다 `spring-core-test`가 하나 더 있습니다. 첫 Beta는 [BOM 가져오기](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml#L393-L397)를 따라 Maven Central에서 각 모듈의 `6.2.19` 소스 JAR을 읽고 ZIP 목록에 비어 있지 않은 `.java`, `.kt` 또는 `.aj` 파일이 있는지 확인했습니다. 이 23개는 센터 원장의 고정 해시 대상이 아닙니다. BOM 등재는 애플리케이션의 설치 기록이 아닙니다.

## 공개 SCM과 BOM 대조

[센터 POM 70개](../artifacts/poms.csv)의 SCM은 모두 [spring-projects/spring-framework](https://github.com/spring-projects/spring-framework)입니다. 예를 들어 `spring-core` [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.2/spring-core-5.3.39-egov.2.pom)와 [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/6.2.19-egov.2/spring-core-6.2.19-egov.2.pom)에는 저장소 주소만 있고 `scm/tag`는 없습니다. 접미사를 뺀 버전으로 GitHub의 태그 참조를 조회한 결과 두 참조 모두 `commit`을 직접 가리켰습니다. **센터 분기점이나 수정 커밋이 아니라 공개 비교 기준**입니다.

| 공개 태그 참조 | 가리키는 커밋 | 공개 원문 |
|---|---|---|
| [v5.3.39](https://api.github.com/repos/spring-projects/spring-framework/git/ref/tags/v5.3.39) | [`f1b128b88d734670b4e1842e9ecf41f5252c778d`](https://github.com/spring-projects/spring-framework/commit/f1b128b88d734670b4e1842e9ecf41f5252c778d) | [BOM](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/5.3.39/spring-framework-bom-5.3.39.pom) · [빌드 정의](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/build.gradle) · [라이선스](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/LICENSE.txt) |
| [v6.2.19](https://api.github.com/repos/spring-projects/spring-framework/git/ref/tags/v6.2.19) | [`6214eae8bd02c2ed7ab382bb8d16a9cc6de49522`](https://github.com/spring-projects/spring-framework/commit/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522) | [BOM](https://repo.maven.apache.org/maven2/org/springframework/spring-framework-bom/6.2.19/spring-framework-bom-6.2.19.pom) · [빌드 정의](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/build.gradle) · [라이선스](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/LICENSE.txt) |

기본 버전별로 공개 BOM과 센터 BOM의 `dependencyManagement`에서 `groupId:artifactId` 집합은 같았습니다. 반면 관리 버전은 센터 BOM에서 22개 또는 23개 **전부** 해당 `-egov.N` 버전입니다. 모듈 목록의 일치는 배포 파일의 일치가 아닙니다.

## `org.springframework:spring-core` 파일 대조

센터 [검증 캐시](cache.md)의 POM 70개·소스 JAR 67개·기본 JAR 67개를 다시 해시해 [잠금 대상 원장](../artifacts/integrity.md)과 대조했습니다. 204개 모두 일치했습니다. 아래 공개판은 Maven Central에서 별도로 받은 비교 표본이며 잠금 대상이 아닙니다. 버전 링크는 기본 JAR, `Created-By`는 그 매니페스트의 버전 부분입니다.

| 버전 | `Created-By` | 기본 JAR SHA-256 | 소스 JAR SHA-256 |
|---|---|---|---|
| [5.3.39](https://repo.maven.apache.org/maven2/org/springframework/spring-core/5.3.39/spring-core-5.3.39.jar) | 1.8.0_422 | `3a1ddcf05420a9181bd9cacb6062a3edc493e14d555961ad50e1a6360eb1e75f` | [`c3c3c2fd8ad0e2a52ebd2ac54c90eaf71aa3fab54263756cd9f49287aada9157`](https://repo.maven.apache.org/maven2/org/springframework/spring-core/5.3.39/spring-core-5.3.39-sources.jar) |
| [5.3.39-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.1/spring-core-5.3.39-egov.1.jar) | 17.0.6 | `4d29a5b927349ed9bb143811a0f196e392656ea9a056dac7921512c0d8e72a17` | `351f1d4d2054a7853e50fbf55aaa596010d2ec174e5cf70b955656fdfc833fd2` |
| [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.2/spring-core-5.3.39-egov.2.jar) | 17.0.13 | `0ccdbb1e2ad05d06a20ca0e715a2845346933d8fd43176d3a592b5562deda41a` | `6774a56bd86994a45513ef880bcf36c592042a59343b01234c16b9486688df54` |
| [6.2.19](https://repo.maven.apache.org/maven2/org/springframework/spring-core/6.2.19/spring-core-6.2.19.jar) | 17.0.19 | `52146689e71a911c92bac26677d73c692512a739893a57710cc233591756bff6` | `92c917c8a7aabb6cc3295fbb07cbb8dbb754bccceadd10838b24c7f99ba14835` |
| [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/6.2.19-egov.2/spring-core-6.2.19-egov.2.jar) | 17.0.6 | `c870de0882e62ec38c94fa082698a0b3bf38c5c781dc7787e1e5a22075a1fec1` | `f5d724881164d476cfebf071bf968e583c1e5420292e028accf1d0c762a8b482` |

두 계열 모두 공개판과 센터판의 기본 JAR끼리, 소스 JAR끼리 해시가 다릅니다. `5.3.39-egov.1`과 `5.3.39-egov.2` 사이에도 22개 모듈 모두 [기본](../artifacts/checksums.csv)·[소스](sources.csv) 각각의 해시가 다릅니다. 서로 다른 버전의 **파일 전체**를 비교한 결과입니다. ZIP 메타데이터도 포함하므로 코드 변경 범위를 알 수 없고, `Created-By`만으로 컴파일 대상이나 실제 도구 체인을 확정할 수 없습니다.

### 공개 빌드 메타데이터와 소스 내용

Maven Central의 Gradle 모듈 메타데이터(`.module`)에서 `component`가 가리키는 그룹·모듈·버전과 `apiElements`·`runtimeElements`의 파일명·크기·SHA-256을 확인했습니다. 두 변형은 모두 위 표의 **공개 기본 JAR**을 가리킵니다. `createdBy.gradle.version`은 각 공개 커밋의 Gradle Wrapper 설정과 같습니다. 소스 JAR은 두 메타데이터의 파일 목록에 없습니다.

| 공개 버전 | `.module` SHA-256 | Wrapper와 일치한 Gradle | `SpringVersion.java` SHA-256 |
|---|---|---|---|
| [5.3.39](https://repo.maven.apache.org/maven2/org/springframework/spring-core/5.3.39/spring-core-5.3.39.module) | `a9d2bbb33105f629d7f481ab6ae13eeb70be7b9fab78a648faacb5b965458ef1` | [7.5.1](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/gradle/wrapper/gradle-wrapper.properties) | [`8d093b2bea39a602310b606759a7766a27e9614b703073240fc2829c0c13c44e`](https://github.com/spring-projects/spring-framework/blob/f1b128b88d734670b4e1842e9ecf41f5252c778d/spring-core/src/main/java/org/springframework/core/SpringVersion.java) |
| [6.2.19](https://repo.maven.apache.org/maven2/org/springframework/spring-core/6.2.19/spring-core-6.2.19.module) | `dce567a20f93a2ae4dd1c310feabc0d04353e60c3323853418a971a22b767a16` | [8.14.3](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/gradle/wrapper/gradle-wrapper.properties) | [`10140ae0555d72cc9375054d2b1b4c2d0a57166cfd3cb86fd4069de04ea007b1`](https://github.com/spring-projects/spring-framework/blob/6214eae8bd02c2ed7ab382bb8d16a9cc6de49522/spring-core/src/main/java/org/springframework/core/SpringVersion.java) |

`SpringVersion.java`는 계열별로 공개 커밋·공개 소스 JAR·센터 소스 JAR에서 바이트가 같았습니다. 그러나 두 소스 JAR에서 `.java`·`.kt`·`.aj` 파일을 **경로별로 압축 해제한 원문 그대로** 대조하면 다음과 같습니다. ZIP 시각·압축 방식은 제외하지만 줄바꿈과 주석 차이는 포함합니다.

| 공개 → 센터 | 경로와 SHA-256 일치 | 같은 경로, 다른 SHA-256 | 공개에만 / 센터에만 |
|---|---:|---:|---:|
| 5.3.39 → 5.3.39-egov.1 | 498 | 2 | 0 / 0 |
| 5.3.39 → 5.3.39-egov.2 | 494 | 6 | 0 / 0 |
| 6.2.19 → 6.2.19-egov.2 | 792 | 1 | 0 / 0 |

센터의 같은 세 `spring-core` 좌표를 직접 HTTPS GET으로 다시 조회해 `.module` 세 건 모두 HTTP 200을 확인했습니다. 각 `apiElements`와 `runtimeElements`가 가리킨 기본 JAR의 SHA-256이 센터 원장과 일치했습니다. 이 기록에는 소스 JAR의 해시나 수정 커밋이 없습니다. 공통 파일 하나나 일치 개수만으로 분기점·변경 순서·바이너리 빌드 입력을 증명할 수 없습니다.

| 센터 메타데이터 | `createdBy.gradle.version` | `.module` SHA-256 |
| --- | --- | --- |
| [5.3.39-egov.1](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.1/spring-core-5.3.39-egov.1.module) | 7.5.1 | `3455a9531153292f79d55f8f498a5c3b18eabfa876420c93d47b2945eb6c0a20` |
| [5.3.39-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.2/spring-core-5.3.39-egov.2.module) | 7.5.1 | `70764c7aab60cf306c1cf933593db9a0c1388bf3a5c680c673d5b7e6ecdf1ef1` |
| [6.2.19-egov.2](https://maven.egovframe.go.kr/maven/org/springframework/spring-core/6.2.19-egov.2/spring-core-6.2.19-egov.2.module) | 8.14.3 | `018a860495608570764d823c566aaa4b3170bb11a5f7673b2fef812dee8fedae` |

<details>
<summary>다섯 좌표를 다시 대조하는 방법</summary>

저장소 루트에서 [센터 캐시](cache.md)를 준비합니다. 다음 Python 3.12 예시는 Maven Central과 공개 커밋의 파일을 메모리에서 읽습니다. 출력한 공개 파일 해시는 위 두 표와 별도로 대조하세요. 센터 파일은 원장과 다르면 중단합니다. 마지막 HTTP 상태는 조회 시점에 따라 달라질 수 있습니다.

```sh
for v in 5.3.39-egov.1 5.3.39-egov.2 6.2.19-egov.2; do
    python3 -m tools.cache --repository build/phase3/maven --all --fetch "org.springframework:spring-core:$v" || exit 1
done

python3 - <<'PY'
import csv, json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from http.client import HTTPSConnection
from urllib.parse import urlsplit
from zipfile import ZipFile

def get(url):
    u = urlsplit(url)
    assert u.scheme == 'https'
    conn = HTTPSConnection(u.hostname, timeout=20)
    try:
        conn.request('GET', u.path, headers={'User-Agent': 'Mozilla/5.0 (compatible; eGovFrame documentation review)'})
        response = conn.getresponse()
        assert response.status == 200, (url, response.status)
        return response.read()
    finally:
        conn.close()

def digest(data):
    return sha256(data).hexdigest()

def sources(data):
    result = {}
    with ZipFile(BytesIO(data)) as jar:
        for entry in jar.infolist():
            name = entry.filename
            if name.endswith(('.java', '.kt', '.aj')):
                assert name not in result, name
                result[name] = digest(jar.read(entry))
    return result

def ledger(path):
    with open(path, encoding='utf-8', newline='') as f:
        return {r['version']: r for r in csv.DictReader(f)
                if (r['group'], r['artifact']) == ('org.springframework', 'spring-core')}

binary = ledger('artifacts/checksums.csv')
source = ledger('upstream/sources.csv')
marker = 'org/springframework/core/SpringVersion.java'
for base, commit, revisions in [
    ('5.3.39', 'f1b128b88d734670b4e1842e9ecf41f5252c778d', (1, 2)),
    ('6.2.19', '6214eae8bd02c2ed7ab382bb8d16a9cc6de49522', (2,)),
]:
    raw = f'https://raw.githubusercontent.com/spring-projects/spring-framework/{commit}/'
    prefix = f'https://repo.maven.apache.org/maven2/org/springframework/spring-core/{base}/spring-core-{base}'
    metadata, jar, src = (get(prefix + ext) for ext in ('.module', '.jar', '-sources.jar'))
    module = json.loads(metadata)
    assert [module['component'][k] for k in ('group', 'module', 'version')] == ['org.springframework', 'spring-core', base]
    assert sorted(v['name'] for v in module['variants']) == ['apiElements', 'runtimeElements']
    for variant in module['variants']:
        file, = variant['files']
        assert file['url'] == file['name'] == f'spring-core-{base}.jar'
        assert (file['size'], file['sha256']) == (len(jar), digest(jar))
    gradle = module['createdBy']['gradle']['version']
    wrapper = get(raw + 'gradle/wrapper/gradle-wrapper.properties').decode().splitlines()
    assert rf'distributionUrl=https\://services.gradle.org/distributions/gradle-{gradle}-bin.zip' in wrapper
    public = sources(src)
    assert public[marker] == digest(get(raw + 'spring-core/src/main/java/' + marker))
    print(base, digest(metadata), gradle, public[marker], digest(jar), digest(src))
    for revision in revisions:
        version = f'{base}-egov.{revision}'
        cache = Path('build/phase3/maven/org/springframework/spring-core') / version
        for table in (binary, source):
            row = table[version]
            data = (cache / row['url'].rsplit('/', 1)[1]).read_bytes()
            assert digest(data) == row['sha256'], row['url']
            if table is source:
                center = sources(data)
        assert center[marker] == public[marker]
        same = len(public.items() & center.items())
        print(version, same, len(public.keys() & center.keys()) - same,
              len(public.keys() - center.keys()), len(center.keys() - public.keys()))
        url = binary[version]['url'].removesuffix('.jar') + '.module'
        metadata = get(url)
        record = json.loads(metadata)
        assert [record['component'][k] for k in ('group', 'module', 'version')] == ['org.springframework', 'spring-core', version]
        assert sorted(v['name'] for v in record['variants']) == ['apiElements', 'runtimeElements']
        for variant in record['variants']:
            file, = variant['files']
            assert file['url'] == file['name'] == f'spring-core-{version}.jar'
            assert file['sha256'] == binary[version]['sha256']
        print(url, digest(metadata), record['createdBy']['gradle']['version'])
PY
```

</details>

## 출처 확인이 멈추는 지점

- [출처 단서 67행](origins.csv) 모두 기본 JAR의 `Implementation-Version`은 관리 버전과 일치하지만 소스 JAR에는 이 값이 없습니다. POM의 SCM 태그와 [세 리비전 값](origins.md), 소스 JAR 최상위 빌드 파일과 내장 POM도 없어 모두 `insufficient-evidence`입니다.
- [공개 조직 저장소 목록](https://api.github.com/orgs/eGovFramework/repos?per_page=100)과 [소스 문의 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)에서 센터 수정본의 공개 Git 주소와 빌드 실행 링크를 특정하지 못했습니다. 소스와 바이너리를 연결하려면 버전별 기준·수정 커밋, 전체 빌드 프로젝트, [빌드 환경과 명령](../artifacts/build-environment.md), 산출물별 해시를 함께 기록한 공급자 자료가 필요합니다. 실행환경 태그는 의존성을 선택한 쪽의 태그입니다.
- POM은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)을 선언합니다. 소스 67개의 `license_evidence`가 모두 비어 있어도 바이너리의 [제3자 고지와 변경 표시 조건](attribution.md)은 별도로 확인합니다.

## 센터 좌표 전수 추출

저장소 루트에서 실행합니다. [관리 좌표](../artifacts/coordinates.csv)의 그룹명을 정확히 일치시켜 Boot·Security 등 하위 그룹을 제외합니다. 태그·버전별 상태 수와 각 GAV의 URL·해시를 출력합니다. 첫 Beta의 Framework 행이 없는 것은 소스 조회 실패가 아닙니다.

```sh
python3 - <<'PY'
import csv
from collections import Counter

def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['group'] == 'org.springframework':
                yield (r['group'], r['artifact'], r['version']), r

sources = dict(rows('upstream/sources.csv'))
counts = Counter()
for gav, coord in rows('artifacts/coordinates.csv'):
    source = sources.pop(gav)
    status = source['status']
    assert status == ('not-applicable' if gav[1] == 'spring-framework-bom' else 'found')
    for tag in coord['tags'].split(';'):
        counts[tag, gav[2], status] += 1
        print(tag, ':'.join(gav), status, source['url'], source['sha256'])
assert not sources
for key, n in sorted(counts.items()):
    print(*key, n)
PY
```
