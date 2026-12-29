# 4.3.2 · 소스에서 복원한 validation으로 MVC까지 빌드하기

**파생 빌드 31/31 성공, Git 원본은 30/31이다.** `v4.3.2-Final`의 validation 모듈에는 Java 소스가 없다. 이 실험은 별도로 공개된 소스에서 클래스를 만든 뒤 새로 푼 태그의 리소스 경로에 보충한다. 센터가 같은 절차를 썼다는 뜻은 아니다. 센터 바이너리의 클래스를 보충하는 대조군, [모듈을 아예 제외하는 실험](../line43.md)과도 구분한다.

## 입력과 실행

[원본 빌드](../line43.md)의 Git 객체, JDK 8, Maven 3.9.16, validation 기본 JAR이 **없는** `build/phase7/maven43` 캐시가 필요하다. [센터 기본·소스 JAR](../../../artifacts/validation-inputs.md)은 `build/phase7/center`에 따로 둔다. 저장소 루트에서 Python 3.12로 실행한다. `source`는 [공식 태그의 커밋](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)을 푼 원본 디렉터리다.

```bash
set -euo pipefail
export JAVA_HOME="$(python3 -m tools.jdks --home 8)"
export PATH="$JAVA_HOME/bin:$PATH"
assembly=build/phase9/03
mkdir -p build/phase9/04
out=$(mktemp -d build/phase9/04/recovery-XXXXXXXX)
source="$out/original"
mkdir "$source"
git -C build/phase5/runtime/objects.git -c core.autocrlf=false -c core.eol=lf archive \
  34c80d0f2c1dd6aaa491481e27a9961fa7222fb9 | tar -xf - -C "$source"
python3 -m verification.runtime.validation.build --source "$source" \
  --repository build/phase7/center --work "$assembly" --fetch
python3 -m tools.recovery43 --assembly "$assembly/spring-modules-validation-0.9.jar" \
  --receipt "$assembly/receipt.json" --work "$out/rebuilt"
python3 -m tools.recovery43 --center-classes --work "$out/control"
```

[조립기](../validation/build.py)는 `--fetch`로 빠진 컴파일 의존성 12종만 수집한다. 준비 후에는 이 옵션 없이 오프라인에서 실행한다. [0.9 공개 소스 기록](../../../artifacts/validation-sources.md)의 Ant·Ivy 구성을 참고해 센터 소스의 Java 314개를 JDK 8 `javac`로 나눠 컴파일한다. 제공된 파서 소스를 그대로 쓰며, 소스 JAR의 리소스로 Git 리소스를 덮지 않는다. [FieldChecks 단독 검사](../fieldchecks/README.md)는 이 중 필요한 소스와 의존성을 별도로 확인한다. 옛 의존성은 컴파일 전용이고 실행환경의 런타임 의존성으로 추가하지 않는다.

[복원 도구](../../../tools/recovery43.py)는 두 실행마다 원본 트리와 Maven 캐시를 따로 만든다. 원본 POM과 리소스 10개는 그대로 두고 클래스만 추가한다. `--prepare-only`이면 `prepared.json`과 실험 트리만 준비하고 Maven은 시작하지 않는다. 기본 실행은 시험을 생략한 `clean package`이며 31개 프로젝트 상태, 기본 JAR 28개, 내장 POM과 MVC의 `RteFieldChecks.class` 등을 확인한 뒤 `result.json`을 남긴다. 실패 원인은 각 폴더의 `package.log`에서 확인한다. 기존 작업 폴더는 재사용하지 않는다.

## 2026-12-29 실측 · macOS arm64, JDK 8u514

| 입력 | 프로젝트 성공 | 기본 JAR | validation 클래스 경로·major 일치 | 센터와 클래스 바이트 일치 |
| --- | ---: | ---: | ---: | ---: |
| Git 원본만 사용 | 30/31 | 27/28 | 0/418 | 0/418 |
| 공개 Java 314개 재컴파일 | 31/31 | 28/28 | 418/418 | 209/418 |
| 센터 클래스 보충 대조군 | 31/31 | 28/28 | 418/418 | 418/418 (입력 재사용) |

- 재컴파일한 클래스 중 major 47은 350개, 49는 68개다. `FieldChecks`의 바이트는 센터와 다르다. [validation 모듈 단독 기록](module-results.json)은 전체 프로젝트 실행과 별도다.
- 두 파생 빌드의 28개 기본 JAR에서 디렉터리 항목을 제외하고 경로와 압축 해제한 파일의 SHA-256을 대조했다. 경로 차이는 없고 내용이 다른 209개 파일은 모두 validation 클래스였다. MVC 클래스 29개를 포함한 나머지 27개 JAR의 내용은 같았다. ZIP 포장까지 포함한 전체 해시나 센터 MVC와의 동일성을 판정한 것은 아니다.
- 이 빌드 성공은 [원본 단위시험](../tests43.md) 통과나 수정·재배포 승인이 아니다. 원본 컴파일러·부트 클래스 경로와 센터가 사용한 정확한 조립 명령은 미확인이다. JAR·배포 자료·캐시·원본 로그는 로컬 `build/`에만 둔다.
