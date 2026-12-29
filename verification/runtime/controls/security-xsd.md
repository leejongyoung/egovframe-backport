# 4.3.2 Security 시험 설정의 XSD 참조 대조

**내부 시험용 수정안 · 2026-12-29** — [패치](security-xsd.patch)는 실행환경 [`v4.3.2-Final` (`34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`)](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)의 [시험 XML 8행](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/test/resources/META-INF/spring/config-context.xml#L8)에서 `xsi:schemaLocation`의 파일명만 `egov-security-4.3.0.xsd`에서 `egov-security-4.3.2.xsd`로 바꾼다. 네임스페이스와 검증 설정은 유지한다.

4.3.0 파일도 [리소스 디렉터리](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/main/resources/org/egovframe/rte/fdl/security/config)에 있다. 하지만 [spring.schemas](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/main/resources/META-INF/spring.schemas)는 무버전 및 4.3.2 URL만 로컬 4.3.2 파일에 연결한다. [원본 실행](../tests43.md)에서 선언 해석 오류가 보고된 28행이 아니라 스키마 위치를 지정한 8행을 고친 이유다.

## 재현

저장소 루트에서 Bash로 실행한다. [컨테이너 준비](../container/README.md) 1절의 `out=build/phase9/12`로 준비한 로컬 `line43` 이미지와 [원본 시험의 두 캐시](../tests43.md)가 필요하다. 원본 대신 새 Git 아카이브에 적용한다. 상위 저장소에서 패치 경로를 해석하지 않도록 검색 범위를 제한하고 적용 전후 XML의 SHA-256을 검사한다.

```bash
set -euo pipefail
rev=34c80d0f2c1dd6aaa491481e27a9961fa7222fb9
patch="$PWD/verification/runtime/controls/security-xsd.patch"
mkdir -p build/phase10/04
run=$(mktemp -d "$PWD/build/phase10/04/security-XXXXXXXX")
src="$run/source"; mkdir "$src"
git -C build/phase5/runtime/objects.git archive "$rev" | tar -xf - -C "$src"
(
  cd "$src"
  export GIT_CEILING_DIRECTORIES="$run"
  xml=Foundation/org.egovframe.rte.fdl.security/src/test/resources/META-INF/spring/config-context.xml
  echo "31d5d16ba86b9d073c87383d7f9479e7de557c8d2f115c83013cb14b15de2135  $xml" | shasum -a 256 -c -
  git apply --check "$patch"
  git apply "$patch"
  echo "e2b45d6ff105b87f6e69a4a4c980055feac2c52c0c469fc5b6c2ff8998ca83f8  $xml" | shasum -a 256 -c -
)
image=$(<build/phase9/12/line43-arm64.iid)
docker run --rm --pull=never --platform linux/arm64 --network=none \
  --user "$(id -u):$(id -g)" --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=1g,mode=1777 \
  -v "$src:/source:ro" -v "$PWD/build/phase7/maven43:/cache:ro" \
  -v "$PWD/build/phase7/maven-control43/org/apache/maven/surefire:/surefire:ro" \
  -v "$PWD/verification/web-sample/settings.xml:/settings.xml:ro" \
  --entrypoint /usr/bin/env "$image" -i /bin/bash -euc '
    export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
    export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
    export MAVEN_SKIP_RC=true MAVEN_OPTS="-Duser.home=$HOME"
    mkdir "$HOME" /tmp/source /tmp/repo
    cp -R /source/. /tmp/source/
    cp -R /cache/. /tmp/repo/
    cp -Rn /surefire/. /tmp/repo/org/apache/maven/surefire/
    test ! -e /tmp/repo/org/egovframe/rte/spring-modules-validation
    cd /tmp/source
    mvn -V -B -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/tmp/repo \
      -pl :org.egovframe.rte.fdl.security -am -Dtest=EgovSecurityConfigTest \
      -Dsurefire.failIfNoSpecifiedTests=false clean test
    grep "<testsuite " Foundation/org.egovframe.rte.fdl.security/target/surefire-reports/TEST-*.EgovSecurityConfigTest.xml
  ' > "$run/test.log" 2>&1
grep -E 'BUILD SUCCESS|<testsuite ' "$run/test.log"
```

## 결과와 한계

Linux arm64, Maven 3.9.16, Temurin 8u504에서 종료 코드 0. [EgovSecurityConfigTest](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/test/java/org/egovframe/rte/fdl/security/EgovSecurityConfigTest.java#L84) 보고서는 **12건 통과**(`tests=12`, `errors=0`, `failures=0`, `skipped=0`)였다. 선행 모듈에 지정한 시험이 없어도 계속하므로 Maven 성공만으로 판정하지 않는다. 로컬 호스트명 조회 오류 메시지도 있었으나 시험 오류는 없었다. DB는 [시험용 메모리 HSQLDB](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation/org.egovframe.rte.fdl.security/src/test/resources/META-INF/spring/jdbc.properties#L6)를 사용한다.

제품 코드·스키마·배포물은 수정하지 않는다. 이 결과는 해당 시험 클래스의 오프라인 대조에 한정한다. 외부 URL 응답, 운영 설정의 호환성, 전체 모듈 통과나 보안 개선을 입증하지 않는다. 원본 시험 집계와 **HOLD** 판정은 그대로다.
