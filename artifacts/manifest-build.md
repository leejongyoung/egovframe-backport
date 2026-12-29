# 매니페스트는 어떤 설정에서 만들어졌나

2026-12-29 KST · **두 태그 모두 JAR 플러그인 버전이나 매니페스트 항목을 POM에서 지정하지 않았다.** 로컬 빌드에서는 Maven의 기본 바인딩이 달랐다. Maven 3.9.16을 그대로 두고 플러그인 버전만 직접 선택해도 Beta-2 한 모듈의 `Created-By`와 `Java-Version` 차이를 재현했다. 센터가 어떤 Maven을 썼는지는 알 수 없다.

## POM → 기본 바인딩 → 실행 → 파일

[4.3.2](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L890-L903)와 [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L1027-L1040)의 POM 각 31개·34개를 [기준 커밋](releases.csv)의 Git 객체와 대조했다. `pluginManagement`와 프로필을 포함해 `maven-jar-plugin` 선언과 `<archive>`는 없었다. Maven 배포본의 `lib/maven-core-*.jar` 안 `META-INF/plexus/default-bindings.xml`에서 **`jar` 패키징의 기본 수명 주기 `package`**를 읽었다. 실제 로그의 `jar:버전:jar (default-jar)`와 생성 경로, 기본 JAR의 `Created-By`가 아래와 맞았다.

| 대조한 Maven Core | 기본 JAR 플러그인 | 플러그인 설명자에 적힌 Archiver | 이 조합에서 관측한 `Java-Version` |
| --- | --- | --- | --- |
| 3.9.12 | [3.4.1](https://repo.maven.apache.org/maven2/org/apache/maven/plugins/maven-jar-plugin/3.4.1/maven-jar-plugin-3.4.1-sources.jar) | [3.6.2](https://repo.maven.apache.org/maven2/org/apache/maven/maven-archiver/3.6.2/maven-archiver-3.6.2-sources.jar) | 없음 |
| 3.9.16 | [3.5.0](https://repo.maven.apache.org/maven2/org/apache/maven/plugins/maven-jar-plugin/3.5.0/maven-jar-plugin-3.5.0-sources.jar) | [3.6.5](https://repo.maven.apache.org/maven2/org/apache/maven/maven-archiver/3.6.5/maven-archiver-3.6.5-sources.jar) | 8 또는 17, validation 0.9만 없음 |

버전 링크는 Maven Central의 해당 소스 JAR이다. 캐시에는 Archiver 여러 버전이 함께 있어 최신 파일을 고르지 않고 해당 플러그인 JAR의 `META-INF/maven/plugin.xml`에서 `org.apache.maven:maven-archiver` 의존성을 찾았다. 설명자는 JVM의 실제 클래스 로딩 기록이 아니다.

- **`Created-By`**: 두 `AbstractJarMojo.createArchive`가 `setCreatedBy`에 플러그인 이름과 좌표를 넘긴다. `MavenArchiver`는 여기에 버전을 붙인다. `Maven JAR Plugin 3.4.1`의 숫자는 Maven Core 버전이 아니다.
- **`Build-Jdk-Spec`**: `ManifestConfiguration.addDefaultEntries`는 기본값이 `true`다. `MavenArchiver.handleDefaultEntries`는 기본적으로 `java.specification.version`을 쓴다. 별도 JDK 도구 체인을 쓰면 플러그인이 이를 바꾸고 `Build-Tool-Jdk-Spec`을 넣을 수 있다. 이번 로컬 매니페스트에는 후자가 없었다. 이 값은 컴파일 대상이나 JDK 배포사·패치 버전을 가리키지 않는다.
- **`Java-Version`**: 3.6.2의 기본 항목에는 없다. 3.6.5의 `BuildHelper.discoverJavaRelease`는 컴파일러 `release` 설정 → `maven.compiler.release` 속성 → `target` 설정 → `maven.compiler.target` 속성 순으로 찾는다. 값이 있어야 `handleDefaultEntries`가 이 항목을 넣는다. 4.3.2의 JAR 프로젝트 27개는 루트의 명시적 `release=${java.release.version}`(8), Beta-2의 31개는 `release=${java.version}`(17)를 상속한다. [validation 0.9](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Presentation/spring-modules-validation/pom.xml)는 루트의 모듈이지만 부모가 없고 컴파일 대상 설정도 없다. `Java-Version` 유무로 클래스 존재 여부를 판단하지 않는다.

## 기본 JAR 전수 대조

[센터 원장](build-inputs.json)의 크기·SHA-256과 대조한 4.3.2 계열 28개와 Beta-2 31개 모두 `Manifest-Version: 1.0`, `Created-By: Maven JAR Plugin 3.4.1`, `Build-Jdk-Spec: 17`이었다. **59개가 같은 `META-INF/MANIFEST.MF`**를 담았다. 그 파일의 비압축 SHA-256은 `e1f972283104232939bdb047eed4ccce209a3d7cf564e020a0a45d7f244c8adb`다. 아래 일치는 주 속성만이 아니라 줄 끝·순서를 포함한 이 파일 전체 기준이다.

| 로컬 입력 | Maven | 컴파일러 플러그인 실행 | `Build-Jdk-Spec` | `Java-Version` | 매니페스트 SHA-256 앞 12자리 | 센터와 일치 |
| --- | --- | --- | --- | --- | --- | ---: |
| 4.3.2 원본 · 0.9 제외 나머지 산출물 | 3.9.16 | 3.14.0 | 1.8 | 8 | `d06b99b1ba26` | 0/26 |
| 같은 실행의 0.9 | 3.9.16 | 3.15.0 | 1.8 | 없음 | `1acc40462be0` | 0/1 |
| 4.3.2 센터 validation 대조군 | 3.9.16 | 3.14.0 | 1.8 | 8 | `d06b99b1ba26` | 0/27 |
| 4.3.2 센터 validation 대조군 | 3.9.16 | 3.14.0 | 17 | 8 | `ddf9a5755b79` | 0/27 |
| 4.3.2 센터 validation 대조군 | 3.9.12 | 3.14.0 | 17 | 없음 | `e1f972283104` | 27/27 |
| Beta-2 원본 | 3.9.16 | 3.16.0 | 17 | 17 | `04c24ec8a4e1` | 0/31 |
| Beta-2 대조군 | 3.9.12 | 3.16.0 | 17 | 없음 | `e1f972283104` | 31/31 |

[4.3.2 원본](../verification/runtime/line43.md)은 MVC 컴파일 실패로 기본 JAR이 없고 0.9에는 클래스가 없다. 대조군은 반대로 MVC를 포함하고 0.9는 재빌드하지 않았다. 실패한 `javac17-43.log`의 26개 실행을 나중에 같은 경로에 생긴 27개 파일의 근거로 쓰지 않았다. **3.9.12 대조군의 매니페스트 58/58 일치와 [전체 JAR 해시 0/58 일치](jar-comparison.md)는 별개다.**

## 보관된 입력으로 다시 계산

저장소 루트에서 Python 3.12, Git, [Maven 두 배포본](build-inputs.json), 원래 절대 경로에 남긴 로컬 빌드와 로그를 사용한다. `mvn` 경로는 3.9.16 배포본의 `bin/mvn`을 가리켜야 한다. 이 단계는 Maven이나 네트워크를 실행하지 않는다.

```sh
p7=build/phase7
p8=build/phase8
m16=$(dirname "$(dirname "$(command -v mvn)")")
m12=$p7/apache-maven-3.9.12
trace() {
  python3 -m tools.manifest_build --git-dir build/phase5/runtime/objects.git \
    --repository "$p7/center" --tree "$1" --log "$2" --maven-home "$3" --plugin-repository "$4"
}
trace "$p8/04/source43" "$p8/04/rebuild.log" "$m16" "$p8/04/repo"
trace "$p8/05/source51" "$p8/05/verify.log" "$m16" "$p8/05/repo"
trace "$p7/control43" "$p7/control43.log" "$m16" "$p7/maven-control43"
trace "$p7/javac17-43" "$p7/maven3916-jdk17.log" "$m16" "$p7/maven-control43-jdk17"
trace "$p7/jdk17-43" "$p7/jdk17-43.log" "$m12" "$p7/cache-jdk17-43"
trace "$p7/jdk17-51" "$p7/jdk17-51.log" "$m12" "$p7/cache-jdk17-51"
python3 -m unittest discover -s tests -p 'test_manifest_build.py'
```

표준 출력 JSON의 `center`·`rebuilt`는 매니페스트 해시와 생성 정보별 집계다. `java_version: null`은 항목 부재, `missing`은 로컬 기본 JAR 미생성이다. 종료 코드 0은 집계 완료, 2는 입력 오류 또는 기록 불일치다. 이 두 커밋과 단일 실행의 Maven 3 일반 텍스트 로그만 대상으로 한다. `default-jar` 실행 및 `Building jar:` 경로를 실제 파일 집합과 대조한다. 소스·Javadoc JAR은 세지 않는다. POM과 로그가 맞아도 로컬 JAR이 사후 교체되지 않았거나 지정한 Maven 배포본이 실제 실행 파일이었다는 증명은 아니다.

## 한 모듈에서 플러그인만 직접 선택

Temurin 17과 Maven 3.9.16을 유지하고 Beta-2의 `fdl-logging` 모듈에서 이미 컴파일한 동일한 `target/classes`와 POM을 사용했다. 아래 두 `default-cli` 실행은 모두 성공했다. 별도 작업 폴더에서 첫 JAR을 옮긴 뒤 두 번째 JAR을 만들어 이전 파일을 재사용하지 않았다. 플러그인과 그 의존성이 함께 바뀌므로 Archiver만 따로 교체한 시험은 아니다.

```sh
set -e
export JAVA_HOME="$(python3 -m tools.jdks --home 17)"
export PATH="$JAVA_HOME/bin:$PATH"
mkdir -p build/phase9/10
work=$(mktemp -d "$PWD/build/phase9/10/plugin.XXXXXX")
src=build/phase8/05/source51
mod=Foundation/org.egovframe.rte.fdl.logging
target=$work/$mod/target
mkdir -p "$target"
cp "$src/pom.xml" "$work/"
cp "$src/$mod/pom.xml" "$work/$mod/"
cp -R "$src/$mod/target/classes" "$target/"
for v in 3.4.1 3.5.0; do
  mvn -o -B -N -f "$work/$mod/pom.xml" -Dmaven.repo.local="$work/repo" \
    -Dmaven.repo.local.tail="$PWD/build/phase8/05/repo,$PWD/build/phase7/cache-jdk17-51" \
    "org.apache.maven.plugins:maven-jar-plugin:$v:jar"
  mv "$target/egovframe-rte-fdl-logging-5.1.0.jar" "$work/$v.jar"
done
python3 -m tools.jar_compare --official "$work/3.4.1.jar" --rebuilt "$work/3.5.0.jar" \
  --output "$work/comparison.json"
```

여기서 `--official`은 비교의 왼쪽인 **로컬 3.4.1**이다. 비압축 파일 중 달라진 것은 매니페스트 하나였다. 3.4.1은 `e1f972283104…`, 3.5.0은 `04c24ec8a4e1…`로 위 표와 같았다. `Build-Jdk-Spec`은 17 그대로였고 `Created-By`의 플러그인 버전이 바뀌며 `Java-Version: 17`이 추가됐다. **같은 Maven에서도 다른 매니페스트를 만들 수 있으므로** 센터의 배포 절차를 확인하려면 빌드 명령과 플러그인 고정 여부를 별도로 받아야 한다.
