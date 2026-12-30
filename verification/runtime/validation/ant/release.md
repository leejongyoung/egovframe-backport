# Validation 0.9 · 릴리스 Ant의 `jar` 경로 재실행

[이전 실험](../README.md)은 별도로 작성한 `ant/build.xml`로 컴파일만 했다. 이번 `--release-jar`는 [고정된 공개 태그 ZIP](../../../../artifacts/validation-sources.md)의 **`projects/validation/build.xml`을 수정하지 않고** `jar`를 두 번 호출한다. 센터 원본의 조립 명령을 확인한 것은 아니다. 판정은 **HOLD**다.

원본은 `common-targets.xml`의 `antlib:fr.jayasoft.ivy.ant:resolve` 등록 단계에서 종료 1로 멈췄다. 공통 타깃만 조정한 사본은 JAR을 만들었다. 센터와 클래스 경로·major는 418개 모두 같았지만 바이트는 209개만 일치했다. 리소스도 10개 중 4개만 센터와 일치했다. 따라서 과거 컴파일러나 포장 절차를 그대로 복원한 결과는 아니다.

2026-12-30 재실행(`build/phase16/09/run-kgC4UQO7`)에서 원본 사본은 같은 Ivy `resolve` 단계에서 중단(종료 1)됐고, 공통 타깃을 바꾼 사본은 일반 246 → tiger 67 → 마지막 1개 순으로 컴파일해 JAR 1개(473,653바이트)를 만들었다. 센터와 클래스 209/418, 리소스 3/10이 일치했다. 리소스 일치는 위 4개에서 3개로 줄었다(차이는 이번 측정치다). 판정 HOLD 그대로다.

## 오프라인 실행

저장소 루트에서 실행한다. [이전 실험의 고정 이미지·도구와 입력](../README.md)이 로컬에 있어야 한다. 원본의 `echoproperties`와 `propertyfile` 태스크에는 [ant-nodeps 1.7.0](https://repo.maven.apache.org/maven2/org/apache/ant/ant-nodeps/1.7.0/)도 필요하다. 처음 도구를 준비할 때만 아래 명령에 `--fetch-tools`를 추가하면 호스트에서 누락된 고정 JAR을 확인해 저장한다. 컨테이너는 네트워크를 사용하지 않으며 이미지를 내려받지 않는다. 매번 다른 폴더에 JSON과 표준 오류 로그를 남긴다.

```sh
mkdir -p build/phase14/09
out=$(mktemp -d build/phase14/09/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m verification.runtime.validation.ant --release-jar \
  --source build/phase9/12/pristine43 --repository build/phase7/center \
  --historical build/phase9/01 --deps build/phase9/03/deps \
  >"$out/report.json" 2>"$out/ant.log" &&
jq '{decision,unmodified,targets,source_counts,jdk,jar,comparison,resources_vs_center}' "$out/report.json"
```

`build/phase11/01/tools`의 Ant·Launcher·Nodeps 1.7.0, 태그 ZIP, 의존성 12개를 크기와 SHA-256으로 확인한다. 참조용 Git·센터·PavLab 입력은 컨테이너에 연결하지 않는다. 선별된 스크립트·속성, 주 Java·리소스와 JAR만 읽기 전용으로 연결한다. 네트워크 없는 컨테이너의 임시 공간에서 서로 독립된 두 사본으로 실행한다. 생성 JAR은 대조 후 보관하거나 배포하지 않는다.

## 두 실행의 차이

1. **원본 스크립트**: `ant -f build.xml jar`에 해당하는 Ant Main을 호출한다. `common-build/lib`는 빈 폴더다. `lib/global`, `lib/buildtime`에 JAR을 미리 놓아도 공통 빌드는 `retrieve → resolve → ivy.configure`를 요구한다. 보관 입력에는 `fr.jayasoft.ivy.ant` 작업을 제공할 도구가 없다. `unmodified.exit`와 `unmodified.error`에서 **실제로 중단된 위치**를 확인한다. 준비 단계의 Ivy 등록에서 먼저 멈출 수도 있다.
2. **주 코드 재실행**: 새 사본에서 `common-build/common-targets.xml`만 바꾼다. Ivy 정의(`taskdef`, `presetdef`)를 빼고 `statics`가 `retrieve`·`ivy.configure` 대신 `build.prepare`에 의존하게 한다. `.classpath` 경로에 Ivy 버전과 대조한 캐시 JAR 12개를 배치한다. `servlet-api`는 Eclipse의 `global` 배치를 따른다. `copy.resources` 호출에 필터 참조를 상속한다. 일반·tiger 시험을 제외하고 `statics.post`·`compile.post`가 호출하던 `tiger.resources`·`compile.tiger.source`를 같은 프로젝트에서 직접 실행한다. `javac` 세 작업과 `jar` 작업의 본문 및 두 `project.properties`는 그대로 쓴다. `scripts`에는 원본 파일과 재실행용 `offline.xml`의 크기·해시를 구분해 남긴다.

검사기의 종료값 **0**은 원본에서 Ivy 중단을 관측하고, 두 번째 사본에서 `init → build.prepare → statics → gen → compile → jar`와 Java **246 → 67 → 1**개 컴파일을 로그로 확인했다는 뜻이다. JAR의 클래스 경로·major는 센터 418개와, 리소스는 태그·PavLab 10개와 일치해야 한다. `different_classes`는 센터와 바이트가 다른 경로다. `resources_vs_center`와 함께 확인한다. 시각을 넣는 `Implementation-Version`과 JAR 항목 시각을 고정하지 않으므로 `jar.sha256`은 해당 실행에서만 유효하다. 입력·실행·대조 오류는 **1**, 잘못된 인자는 **2**다.

원래 Ivy의 해석 결과와 전이 의존성은 확인할 수 없다. `omitted_ivy`는 직접 선언 21개 중 사용하지 않은 9개다. 일반 시험 Java 111개와 tiger 시험 Java 16개는 컴파일하지 않는다. 당시 Apple JDK 5 대신 고정 이미지의 JDK 8을 쓰며 UTF-8로 실행한다. 상위 `clean-all release`, `dist`·배포·문서 생성, 센터의 Maven 재포장 절차는 실행하지 않는다. 이 결과를 4.3.2 Git 단독 빌드 성공으로 세지 않는다.
