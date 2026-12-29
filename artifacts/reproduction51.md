# 5.1.0-Beta-2 · 독립 컴파일과 재포장 대조

**보류(HOLD).** 두 로컬 빌드의 전체 SHA-256 일치와 [센터 기본 JAR](build-inputs.json) 재현은 별도 판정이다. `5.1.0`은 Beta-2의 Maven 버전이다. 시험·릴리스 승인이나 센터의 실제 제작 절차를 확인하는 실험이 아니다.

## 포장 시각 · 시간대 차이만으로 센터 기록을 설명할 수 있는가

**아니다.** [macOS 전체 빌드](reproducibility.md)와 아래 Linux 독립 컴파일의 보관본을 센터와 ZIP 경로별로 맞췄다. 각 OS에서 A·B 원본 해시가 같은지 확인하고 한 벌씩만 셌다. 세 벌 모두 중앙·로컬 헤더 시각 불일치와 추가 필드는 0건이다. JAR을 다시 만들거나 시각을 덮어쓰지 않았다.

| 기본 JAR 31개씩 | DOS 수정 시각 표시값 | JAR 하나 안의 최댓값 − 최솟값 |
| --- | --- | ---: |
| macOS · UTC 고정 | 1,270개 모두 `2026-01-01 00:00:00` | 0초 |
| Linux · UTC 고정 | 1,270개 모두 `2026-11-17 08:49:48` | 0초 |
| 센터 · 시간대 미상 | 각 JAR에서 내장 `pom.xml`만 다른 시각. 나머지 1,239개는 `2026-11-16 17:41:26`~`17:41:50` | 273,968~4,237,022초 |

- **고정값 차이:** Linux − macOS는 전 경로에서 +27,679,788초다. 서로 다른 빌드 설정값의 차이지 OS 시간대 차이가 아니다. 센터 − Linux와 센터 − macOS는 각각 39종이다. 한 벌 전체에 같은 초 수를 더해 맞출 수 있는 항목은 최대 155/1,270개다. JAR마다 다른 값을 허용해도 POM 31개는 남는다.
- **시간대와 생성 시점:** [시각 미고정 재포장](jar-times.md)의 `fdl-logging` 실물 두 개에서 서울 − UTC는 입력 POM·클래스·관련 디렉터리 13개가 +32,400초다. 반면 포장 중 생성된 매니페스트·`pom.properties`·디렉터리 6개는 `05:09:46` → `14:09:48`로 +32,402초다. 두 실행의 생성 시점도 달라진다. 작업 트리의 POM·클래스·`pom.properties` 수정 시각을 각 시간대로 표시해 2초 단위로 내린 값은 헤더와 일치했다. 이 한 모듈 대조를 센터 시간대 추정에 쓰지 않는다.
- **게시 시각 미확인:** DOS 필드는 생성·업로드 시각이 아니다. 센터의 시간대와 게시 시각은 모두 `null`로 둔다. 센터 포장 명령과 게시 시점별 커밋은 공급자 기록이 필요하다. **HOLD**를 유지한다.

```sh
mkdir -p build/phase15/12
out=$(mktemp -d build/phase15/12/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.jar_times \
  --mac51 build/phase9/11/full51 --linux51 build/phase13/34/jar-oxpocctr \
  --zones51 build/phase9/07 --repository build/phase7/center --output "$out/times.json"
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_jar_times.py'
```

`modules`의 `entries`는 시각 조합별 경로, `offset_seconds`는 `A_to_B`마다 B − A의 초 차이별 항목 수다. 최상위 `spread_seconds`는 시각 폭별 JAR 수다. `utc_to_seoul`은 기존 `default-utc`·`default-seoul` 작업 트리까지 필요하다. 종료 0은 대조 완료이며 센터 재현 판정이 아니다.

## Phase 13 · 34 — Git 원본에서 두 번 컴파일·포장

2026-12-29 KST · **독립 컴파일 A ↔ B는 기본 JAR 전체 해시 31/31 일치, 센터 ↔ A와 센터 ↔ B는 각각 0/31 일치**였다. 서로 다른 Linux arm64 컨테이너에서 Maven 3.9.16·Temurin 17.0.20.1로 빌드했다. 두 번 모두 Java 파일 543개를 컴파일했고 클래스 661개·리소스 55개를 담았다. 한 벌 1,241,694바이트 중 A와 B가 다른 위치는 0개였다.

센터와도 비압축 파일·매니페스트·압축 데이터는 모두 일치했다. 다만 두 번 모두 중앙·로컬 시각이 각각 1,270개 항목에서, 외부 속성이 5개 JAR의 15개 항목에서 달랐다. 중앙·로컬 순서는 31개 JAR 모두 달랐다. **기존 재포장 기록**의 A와 이번 A도 좌표별 해시 31개가 같았다. 이전 결과는 사후 대조에만 썼다.

[고정 커밋](https://github.com/eGovFramework/egovframe-runtime/commit/617153f5854ed707b93a3783f2b95743035460b1)의 기본 JAR 모듈 31개를 각각 `clean compile` → `maven-jar-plugin:3.4.1:jar`로 만든다. 루트와 Parent 두 개는 POM 전용이다. 시각·마스크는 아래 재포장 실험과 같은 `1794905389`·UTC·`022`다. [macOS 전체 반복](reproducibility.md)이나 [원본 시험](../verification/runtime/line51.md)과 달리 `package` 수명 주기 전체, 시험, 소스·Javadoc JAR은 실행 범위가 아니다.

저장소 루트에서 다음을 실행한다. `build/phase5/runtime/objects.git`, `build/phase7/{maven51,cache-jdk17-51,center}`, [로컬 이미지](../verification/runtime/container/README.md) ID `build/phase9/12/line51-arm64.iid`가 필요하다. **Phase 8의 작업 트리·재빌드 JAR·기록은 필요 없다.** 실측한 소스 아카이브는 파일 1,655개, SHA-256 `e69d37df6323695b80e81b46003abf12534ed0fa0a6ad623b883796eaffb8701`이며 실행 후 남은 결과는 약 22 MiB다.

```sh
mise exec python@3.12.16 -- python -B -m verification.runtime.repro51.run --compile
```

- **입력:** [실행기](../verification/runtime/repro51/run.py)는 [릴리스 원장](releases.csv)의 커밋으로 Git 아카이브를 만들고 파일 목록·blob·실행 비트와 루트 POM 해시를 검사한다. 두 Maven 캐시에 빌드 대상 좌표가 있으면 중단한다. 센터 파일은 호스트 대조 전용이다.
- **격리:** [빌드](../verification/runtime/repro51/package.sh)는 네트워크와 이미지 가져오기를 막고 Linux arm64 컨테이너 두 개를 순차 실행한다. 각자 아카이브 SHA-256을 확인하고 비어 있는 임시 트리에 풀어 `target`·클래스·JAR이 없는 상태에서 시작한다. 홈·트리·쓰기용 Maven 저장소와 결과 폴더는 공유하지 않는다. 두 캐시는 읽기 전용이고 Maven은 `-o`다. 회당 CPU 2개·메모리 2 GiB·`/tmp` 512 MiB, Maven 제한 시간 180초다.
- **판독:** 매번 새 `build/phase13/34/jar-…/`에 `source.tar`, `a`·`b`별 컨테이너 ID와 로그, `jars/{a,b}/`의 기본 JAR과 `compiler/` 기록을 남긴다. 두 ID가 다르고 모듈마다 세 목표를 각각 한 번 실행해야 한다. 컴파일 입력은 Git의 `src/main/java` 목록에, 생성 클래스 목록과 새 `target/classes` 파일별 해시는 해당 JAR에 대조한다. 모든 항목의 중앙·로컬 시각도 확인한다.
- **결과:** `report.json`의 `compilation`은 실행별·좌표별 Java 입력, 클래스, 리소스 수다. `summary.a_vs_b`는 두 빌드끼리, `summary.a`·`summary.b`는 각각 센터 대비다. 종료 0은 로컬 두 벌의 기본 JAR 전체 해시 일치, 1은 불일치, 2는 입력·빌드·격리·검증 오류다. 센터와 두 번 모두 달라도 로컬 반복은 0일 수 있다.

## Phase 12 · 36 — 고정 입력으로 두 번 포장

2026-12-29 KST · **같은 컴파일 출력의 독립 재포장은 31/31 일치, 센터와는 두 번 모두 0/31 일치다.** 새 컨테이너마다 같은 시각과 권한으로 포장하면 JAR 전체 바이트가 같았다. 이 대조군에서는 재컴파일하지 않았다.

[Beta-2 커밋](https://github.com/eGovFramework/egovframe-runtime/commit/617153f5854ed707b93a3783f2b95743035460b1)의 커미터 시각(`git show -s --format=%ct`)을 `SOURCE_DATE_EPOCH=1794905389`로 전달하고 Maven에 `-Dproject.build.outputTimestamp=1794905389`를 지정했다. 프로세스와 JVM의 시간대는 UTC다. [ZIP의 2초 단위](jar-times.md) 때문에 `2026-11-17 08:49:49 UTC`는 중앙·로컬 헤더 모두 `08:49:48`로 기록됐다. 두 사본 모두 1,270개 전 항목에서 이를 검사했다.

- Linux arm64 컨테이너 A와 B는 같은 이미지와 읽기 전용 입력을 사용했다. 홈·작업 트리·쓰기용 Maven 저장소·출력 폴더는 공유하지 않았다. 추출과 생성에 `umask 022`를 적용했다. 디렉터리와 실행 비트가 있는 파일은 `0755`, 그 밖의 파일은 `0644`다. 실행 비트 기준은 **원본 재빌드**이며 센터의 권한·시각·순서를 복사하지 않았다.
- 두 번 모두 기본 JAR 전체에서 원본 재빌드와 ZIP 경로, 클래스 661개·리소스 55개의 내용이 같았다. 센터와도 비압축 파일·매니페스트·압축 데이터가 같지만 **시각·권한·순서가 다르다.** [플러그인 설정](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html#outputTimestamp)으로 이번 포장을 반복할 수 있어도, 센터의 한 JAR 안에서 서로 다른 시각까지 복원하지는 못한다.

| 대조 | 전체 SHA-256 일치 | 매니페스트 일치 | 외부 속성 차이 (해당 JAR) | 중앙 / 로컬 시각 차이 | 중앙 / 로컬 순서가 다른 JAR |
| --- | ---: | ---: | ---: | ---: | ---: |
| A ↔ B | 31/31 | 31/31 | 0 (0) | 0 / 0 | 0 / 0 |
| 센터 ↔ A | 0/31 | 31/31 | 15 (5) | 1,270 / 1,270 | 31 / 31 |
| 센터 ↔ B | 0/31 | 31/31 | 15 (5) | 1,270 / 1,270 | 31 / 31 |

A와 B는 한쪽 합계 1,241,694바이트 중 다른 위치가 0개였다. 예를 들어 `egovframe-rte-fdl-logging`은 세 파일 모두 7,971바이트지만 A·B의 SHA-256은 `ded2d912c4809c90f785b1b7a7ea56bc9f2f2ca0026488c68e284f1c9522063c`, 센터는 `6c0139ca2c12b0fb39fe99dc4977c6437952862f13af87bb3a659e724e8bccc1`이다. 같은 호스트·이미지·오프라인 캐시에서의 관측이며 다른 환경의 결과는 미확인이다.

## Phase 11 · 34 — 시각 미고정, 마스크별 대조

원본의 매니페스트 31개가 달랐다. 같은 컴파일 출력을 JAR 플러그인 3.4.1로 포장하자 31개 모두 같아졌다. 이 조건에서 생성 마스크를 `077`에서 `022`로 바꾸자 센터와 다른 ZIP 외부 속성은 **1,115개에서 15개**로 줄었다. 시각과 항목 순서는 재현하지 못했다.

[원본 재빌드 기록](rebuild-report.md)의 `v5.1.0-Beta-2`([`617153f5`](https://github.com/eGovFramework/egovframe-runtime/tree/617153f5854ed707b93a3783f2b95743035460b1), Maven 버전 `5.1.0`)과 [센터 원장](build-inputs.json)의 기본 JAR 31쌍을 사용했다. 두 대조군은 원본의 POM과 `target/classes`만 새 작업 폴더에 복사했다. 재컴파일·시험·원본 JAR 편집은 하지 않았다. 표의 차이는 모두 **센터 대비**다.

| 입력 | 전체 해시 일치 | 매니페스트 일치 | 압축 데이터 차이 | 외부 속성 차이 (해당 JAR) | 중앙 / 로컬 시각 차이 | 중앙 / 로컬 순서가 다른 JAR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 원본 · macOS, 플러그인 3.5.0 | 0/31 | 0/31 | 31 | 1,115 (31) | 1,270 / 1,270 | 0 / 0 |
| Linux · 3.4.1, `077` | 0/31 | 31/31 | 0 | 1,115 (31) | 1,270 / 1,270 | 31 / 31 |
| Linux · 3.4.1, `022` | 0/31 | 31/31 | 0 | 15 (5) | 1,270 / 1,270 | 31 / 31 |

- **파일 내용:** 공통 ZIP 경로 1,270개 중 클래스 661개와 리소스 55개는 원본부터 일치했다. 원본의 비압축 파일 차이는 `META-INF/MANIFEST.MF`뿐이다(`Created-By`, `Java-Version`). [플러그인만 바꾼 선행 대조](manifest-build.md)와 같은 방향이나, 여기서는 원본과 비교해 OS·JDK 패치 수준·실행 목표도 달라졌다. 센터 도구나 컴파일 절차를 확정할 수 없다.
- **권한:** `022`에서 남은 15개는 내장 `pom.xml` 3개와 리소스 12개로 모두 센터 `0664`, 대조군 `0644`였다. `ai-core` 5개, `ai-langchain4j` 4개, `ai-springai` 2개, `ptl-mvc` 1개, `ptl-reactive` 3개다. 센터의 실제 마스크는 모른다. 추출과 Maven 실행에 같은 마스크를 적용했으므로 둘의 영향은 이 실험만으로 분리할 수 없다.
- **순서:** 예를 들어 `fdl-logging`의 디렉터리가 센터에서는 `util/` → `db/`, 두 Linux 사본에서는 `db/` → `util/` 순이다. [macOS 3.4.1 대조군](jar-delta.md)과 달리 센터와 헤더 위치가 대응하는 쌍은 0개다. 파일 크기가 31쌍 모두 같아도 서로 밀린 바이트를 시각·권한 차이로 계산하지 않는다. 파일시스템 열거 방식이 원인인지는 미확인이다.

**두 Linux 사본끼리만** 대조하면 31쌍 모두 순서와 헤더 위치가 대응한다. 한쪽 합계 1,241,694바이트 중 다른 위치 1,487개는 Unix 권한 1,115개, 로컬·중앙 DOS 시각 각 186개였다. 생성 시각은 실행마다 달라질 수 있다. 두 필드를 제외한 잔차 0은 **필드별 진단**이지 전체 일치가 아니다. [시각 일괄 고정](jar-times.md), 재정렬, 정규화 해시로 원본의 후보 판정을 대신하지 않는다.

## 기존 재포장 대조군 다시 측정하기

저장소 루트에서 [원본 전체 시험](../verification/runtime/line51.md)의 `build/phase8/05/source51`과 그 결과를 담은 `build/phase8/12/original.json`을 사용한다. 관측한 JSON의 SHA-256은 `a570935ba5d0746d42e7e20eed0c3db8f052b11870f55a61efc623796bd10139`다. 다른 시점의 `build/phase7/source51` JAR과 섞지 않는다. `build/phase7/center`, 오프라인 캐시 `build/phase7/{maven51,cache-jdk17-51}`, [Linux arm64 이미지](../verification/runtime/container/README.md)의 `build/phase9/12/line51-arm64.iid`도 필요하다.

기본 실행에는 기준 커밋을 가진 로컬 Git 저장소 `build/phase5/runtime/objects.git`도 필요하다. 관측한 이미지 ID는 `sha256:223973caf1e051f68f7d197720e9e0cbfdccba5176e13ae7f5b2f03928891d85`다.

```sh
# 커밋 시각 고정 · 022 두 번
mise exec python@3.12.16 -- python -B -m verification.runtime.repro51.run
# 기존 마스크 대조 조건 · 시각 미고정, Asia/Seoul
mise exec python@3.12.16 -- python -B -m verification.runtime.repro51.run --masks
mise exec python@3.12.16 -- python -B -m unittest verification.runtime.repro51.test_run
```

[실행기](../verification/runtime/repro51/run.py)는 위 JSON 해시, 기준 커밋, 루트·모듈 POM과 좌표, 원본 JAR 해시, 센터 크기·해시를 검사한다. [포장](../verification/runtime/repro51/package.sh)은 사본마다 새 컨테이너에서 외부망을 끄고 Maven 3.9.16·Temurin 17.0.20.1로 `-o`와 `maven-jar-plugin:3.4.1:jar`만 사용한다. 포장 트리에는 POM과 `target/classes`만 복사한다. 센터 JAR은 컨테이너에 전달하지 않는다. 생성 뒤 매니페스트를 제외한 파일 내용과 전체 경로를 원본 재빌드와 대조한다.

기존 단일 컨테이너의 `build/phase11/34/` 기록은 그대로 둔다. 새 실행은 매번 `build/phase12/36/jar-…/`에 `a.log`, `b.log`, `jars/{a,b}`, `report.json`을 남긴다. `modules`는 좌표별 비교, `summary`는 집계다. `original`·`a`·`b`는 각각 센터 대비이며 `a_vs_b`에서만 `official`은 A, `rebuilt`는 B다. `--masks`에서는 `a`·`b` 대신 `077`·`022`를 쓴다. [판독기](../tools/jar_delta.py)의 `aligned_pairs`가 0이면 `aligned_bytes`는 미집계다.

기본 종료값 0은 A와 B 전체 SHA-256 일치, 1은 불일치다. `--masks`의 0은 비교 완료다. 2는 입력·포장·검증 오류다. 어느 종료값도 센터 재현이나 배포 승인을 뜻하지 않는다.
