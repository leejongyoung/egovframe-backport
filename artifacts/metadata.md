# 배포 POM의 좌표·유형·버전 대조

[네 릴리스의 관리 좌표](provenance.md) 334개를 기준으로 **모듈 POM 322개와 BOM 12개**를 모두 검사합니다. [소스·바이너리 대응 검사](../upstream/pairing.md)와 달리 JAR 파일은 필요 없습니다. [공식 배포 근거용 캐시](../upstream/cache.md)의 Maven 디렉터리 구조를 그대로 사용합니다.

저장소 루트에서 Python 3.12 이상으로 실행합니다. 캐시 경로에 심볼릭 링크나 `..`를 넣지 마세요. 파일을 받거나 수정하지 않으며 Maven도 실행하지 않습니다.

```sh
python3 -m tools.metadata --repository build/phase3/maven
python3 -m unittest discover -s tests -p 'test_metadata.py'
```

## 무엇을 대조하나요?

1. [근거 잠금](integrity.md)과 추적 목록의 무결성·공식 URL·좌표별 태그·버전부터 확인합니다. 각 POM은 일반 파일(최대 2 MiB)만 읽고 [원장](poms.csv)의 SHA-256과 일치할 때만 XML을 해석합니다. 개별 파일의 XML이 유효해 보여도 바이트가 다르면 실패합니다.
2. `modelVersion`은 `4.0.0`이어야 합니다. `groupId:artifactId:version`은 전체 버전 접미사까지 일치해야 합니다. 같은 파일의 `parent`에 완전한 좌표가 있어야 생략한 `groupId`·`version`을 상속합니다. 빈 값·중복·자기 참조는 허용하지 않습니다. 직접 선언한 자식 좌표가 우선합니다. `relativePath`를 따라가거나 부모 파일에서 라이선스·SCM을 가져오지 않습니다. [직접 선언 기록 규칙](README.md)에 따라 `license`, `license_url`, `scm`도 원장과 비교합니다.
3. [바이너리 원장](checksums.csv)에서 JAR 대상이면 `packaging`은 `jar` 또는 생략, 비대상 BOM이면 `pom`이어야 합니다. `nebula_Implementation_Title`과 `nebula_Implementation_Version`이 있으면 각각 `group#artifact;version`과 버전에 대조합니다.
4. 이번 12개 BOM에서는 같은 그룹·버전·태그 집합의 모듈이 `dependencyManagement`에 한 번씩 나타나야 합니다. 누락·추가·중복, 다른 버전, 중첩 import나 분류자 지정은 실패입니다. 일반 `dependencies`에서 `-egov.` 버전을 직접 지정한 의존성은 적어도 한 태그를 공유하는 등록 JAR이어야 하고, 같은 그룹이면 버전도 같아야 합니다. 태그별 관리 목록과 전이 의존성은 다르므로 **모든 태그에서 직접 관리될 필요는 없습니다**.

현재 캐시의 BOM 관리 항목은 303개이며, 직접 의존성 중 `-egov.` 버전을 명시한 항목은 432개입니다. 이는 선언 횟수이지 설치 모듈 수가 아닙니다. [Spring Data 부모 선언 4건](../upstream/notices.md) 중 `spring-data-mongodb`만 그룹과 버전을 부모에서 읽습니다. `spring-data-commons`처럼 부모가 다른 그룹이나 기본 버전을 쓸 수도 있습니다.

## 결과 읽기

`total`은 검사 대상 수, `jar`·`bom`은 원장 기준 유형별 수, `match`·`failed`는 일치·실패한 POM 수입니다. 근거 목록 오류는 캐시 검사 전에 중단합니다. 캐시 오류는 좌표순으로 각 POM의 첫 실패 사유를 표준 오류에 출력하고 다음 좌표를 계속 검사합니다. 모두 일치하면 종료 코드 `0`, 근거·캐시 불일치나 누락은 `1`, 인자 오류는 `2`입니다. 캐시 누락은 공식 저장소의 파일 부재를 뜻하지 않습니다.

검사 범위는 위 릴리스의 정적 선언입니다. 속성 치환, 프로필, 외부 부모나 Maven 유효 모델을 해석하지 않으며 서명·재배포 권한·실제 설치 버전을 입증하지 않습니다. 차이가 나면 원본과 원장을 보존하고 [캐시 재확인 절차](../upstream/cache.md)에 따라 출처를 확인합니다.

## Phase 14 · 47 — 실행환경 JAR 안에서 달라진 파일

2026-12-29 KST · **센터와 두 로컬 빌드의 내장 `pom.xml`·`pom.properties`는 대조 가능한 원본 58개 좌표에서 각각 모두 일치했습니다.** 4.3.2에서 달라진 메타데이터는 `META-INF/MANIFEST.MF` 하나뿐입니다. Linux Beta-2에서는 이 파일도 일치하지만 전체 JAR 해시는 하나도 같지 않습니다. 두 계열과 `egov.3`은 **HOLD**입니다.

위의 관리 POM 334개와 다른 집합입니다. [실행환경 원장](build-inputs.json)의 기본 JAR 59개를 [4.3.2 원본·파생 반복](reproduction43.md)과 [Beta-2 Linux 독립 컴파일](reproduction51.md)에 대조했습니다. 표의 센터 열은 **센터 ↔ A, 센터 ↔ B 각각**의 결과입니다. 두 번을 합산하지 않았습니다.

| 입력 | 생성 / 대상(각 회) | 센터와 매니페스트 일치 | 센터와 내장 POM / 속성 파일 일치 | 센터와 JAR 전체 일치 | A ↔ B 메타데이터 일치 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 원본 | 27/28 | 0/27 | 27/27 · 27/27 | 0/27 | 27/27 |
| 4.3.2 Validation 재조립 **파생본** | 28/28 | 0/28 | 28/28 · 28/28 | 0/28 | 28/28 |
| 5.1.0-Beta-2 Linux 원본 | 31/31 | 31/31 | 31/31 · 31/31 | 0/31 | 31/31 |

4.3.2 원본은 양쪽 모두 `org.egovframe.rte:org.egovframe.rte.ptl.mvc:4.3.2`가 미생성입니다. 이 좌표에는 센터 관측값만 남기고 대조 결과를 `null`로 표시합니다. 파생본의 MVC로 빈칸을 채우지 않습니다. 원본 Validation 0.9 역시 **클래스가 없는 JAR**으로, 내장 Maven 파일 일치가 소스 복원의 근거는 아닙니다.

### 매니페스트의 실제 차이

세 유형 모두 첫 줄은 `Manifest-Version: 1.0`입니다. 나머지 줄은 파일에 적힌 순서입니다. 주 절 뒤의 별도 항목에는 차이가 없었습니다.

| 관측 대상 | 첫 줄 다음 속성 순서와 값 | 비압축 SHA-256 앞 12자리 |
| --- | --- | --- |
| 센터 59개 및 Linux Beta-2 A·B | `Created-By: Maven JAR Plugin 3.4.1` → `Build-Jdk-Spec: 17` | `e1f972283104` |
| 4.3.2 A·B, 0.9 제외(원본 26개·파생 27개씩) | `Java-Version: 8` → `Build-Jdk-Spec: 1.8` → `Created-By: Maven JAR Plugin 3.5.0` | `d06b99b1ba26` |
| 4.3.2 A·B의 Validation 0.9(원본·파생) | `Build-Jdk-Spec: 1.8` → `Created-By: Maven JAR Plugin 3.5.0` | `1acc40462be0` |

따라서 4.3.2에서는 공통 두 속성의 **값과 상대 순서**가 모두 다릅니다. `Java-Version` 추가는 0.9를 제외한 모듈에서만 관측했습니다. [플러그인 대조](manifest-build.md)처럼 이 문자열만으로 센터의 Maven 본체 버전이나 실제 컴파일러를 특정할 수 없습니다. [ZIP 시각·순서·권한](reproducibility.md)이나 클래스·리소스는 이 메타데이터 비교 대상이 아닙니다.

### 같은 입력으로 좌표별 확인

저장소 루트에서 아래 보관 경로를 사용하거나 같은 형식의 별도 실행 폴더를 지정합니다. 파일을 다시 포장하거나 원본·기존 결과를 덮어쓰지 않습니다. 파생 실험을 제외하려면 `--overlay43`만 생략합니다.

```sh
pair=build/phase14/14/run-aO1KCGvR
mkdir -p build/phase14/47
out=$(mktemp -d build/phase14/47/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.jar_metadata \
  --repository build/phase7/center --line43 "$pair/original" --overlay43 "$pair/overlay" \
  --linux51 build/phase13/34/jar-oxpocctr --output "$out/report.json" --strict
```

- **입력 확인:** 센터는 원장 크기·SHA-256, 로컬은 반복 기록과 실제 JAR을 대조합니다. Linux는 `compile` 기록과 두 컨테이너의 ID·목표 실행 로그를 확인합니다. 단순 재포장 기록은 받지 않습니다. 파생본은 원본의 소스 아카이브·초기 캐시 지문·빌드 설정과 연결하되 별도 집계합니다.
- **파일 확인:** `line43`·`overlay43`·`linux51`의 `modules` 아래에 `groupId:artifactId:version`별 `inputs`와 `pairs`가 있습니다. `inputs`는 `center`·`a`·`b`의 전체 SHA-256과 메타데이터 경로별 비압축 SHA-256, 매니페스트의 주 속성·순서, Maven 좌표 판정을 담습니다. `META-INF/maven/<groupId>/<artifactId>/`의 `pom.xml`은 같은 파일 안의 부모 좌표 상속을, `pom.properties`는 플러그인이 기록한 리터럴 좌표 세 줄을 확인합니다. 별도 부모 파일을 읽지 않습니다.
- **차이 판독:** `pairs.center_a`·`center_b`·`a_b`의 `left_only`·`right_only`·`changed`는 경로별 차이입니다. `main_changes`는 줄 이음을 복원한 주 속성의 값 차이와 추가·삭제, `common_order_changed`는 공통 속성의 상대 순서, `sections_changed`는 주 절 뒤 바이트의 차이입니다. 빌드 사용자 등 임의 값은 해시로만 표시합니다. 줄바꿈·주석·공백 차이도 원본 파일 해시에서 제외하지 않습니다.
- **종료:** 기본 `0`은 대조 완료입니다. `--strict`는 미생성, 필수 메타데이터 누락, 좌표 또는 메타데이터 바이트 불일치가 있으면 `1`입니다(위 실행은 `1`). 입력·기록·출력 경로 오류는 `2`입니다. 전체 JAR 일치, 시험, 서명 및 배포 승인은 별도 판정입니다.

```sh
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_jar_metadata.py'
```

## Phase 15 · 15 — 포장 플러그인의 버전과 그 의존성 구별

**센터 기본 JAR 59/59의 `Created-By`는 Maven JAR Plugin 3.4.1입니다.** 4.3.2 계열 28개와 Beta-2 31개를 좌표당 한 번만 셌습니다. 이 값은 플러그인 이름·버전 **표기**입니다. 아래는 센터에서 수집한 의존성 목록이 아니라 [보관한 플러그인](build-environment.md)의 `META-INF/maven/plugin.xml`에 선언된 네 도구입니다.

| 플러그인 `Implementation-Version` | 플러그인 JAR 자체의 `Created-By` | Maven Archiver | Plexus Archiver | Commons Compress | Plexus Utils |
| --- | --- | --- | --- | --- | --- |
| 3.4.1 | Maven JAR Plugin 3.4.0 | 3.6.2 | 4.9.2 | 1.26.1 | 4.0.1 |
| 3.5.0 | Maven JAR Plugin 3.4.2 | 3.6.5 | 4.10.4 | 1.28.0 | 4.0.2 |

플러그인 **자체를 포장한 도구**는 플러그인의 구현 버전과 다릅니다. [판독기](../tools/packager_evidence.py)는 캐시에서 최신 버전을 고르지 않고 설명자의 정확한 그룹·이름·버전으로 기본 JAR을 찾습니다. 플러그인 2개와 의존성 8개의 내장 `pom.properties` 좌표·`Implementation-Version`·보관 SHA-256이 모두 일치했습니다. 해시는 보관본의 교체를 구별하는 기준이지 공급자 인증이 아닙니다.

- macOS 원본 두 계열의 A·B 로그에는 `default-jar` 3.5.0이 기록됐고, 실행별 저장소 네 곳에서 각각 5개 파일이 기준 해시와 같았습니다(`builds`의 `repository_matches`). Linux Beta-2 A·B는 `default-cli` 3.4.1 실행 로그와 별도 참조 캐시만 대조했습니다.
- Linux Beta-2는 센터와 매니페스트 31/31, 같은 내용의 압축 데이터 809/809가 같아도 전체 JAR 일치는 0/31입니다. 플러그인이 다른 macOS Beta-2도 같은 내용의 압축 데이터는 778/778이 같습니다. 따라서 ZIP만으로 압축기나 `plexus-utils` 버전을 특정할 수 없습니다.
- `center.manifest_reference_matches`는 표기와 참조 좌표의 대응 수입니다. `reference_plugins`의 선언·파일 해시를 센터의 `loaded_plugin`·`loaded_dependencies`에 복사하지 않습니다(`null`은 미확인). 실제 로드 여부는 로컬도 캐시만으로 입증되지 않습니다. 센터에는 배포 해시와 연결된 실행 로그, 유효 POM, 플러그인과 해석된 라이브러리의 출처·해시가 필요합니다. 두 계열과 `egov.3`은 **HOLD**입니다.

저장소 루트에서 다운로드·빌드 없이 대조합니다. 종료 0은 판독 완료, 입력 누락·해시 불일치·출력 경로 오류는 2입니다.

```sh
mkdir -p build/phase15/15
out=$(mktemp -d build/phase15/15/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.packager_evidence \
  --line43 build/phase14/14/run-aO1KCGvR/original --line51 build/phase9/11/full51 \
  --linux51 build/phase13/34/jar-oxpocctr --repository build/phase7/center \
  --plugins build/phase7/maven51 --linux-plugins build/phase7/cache-jdk17-51 \
  --output "$out/report.json"
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_packager_evidence.py'
```
