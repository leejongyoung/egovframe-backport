# 4.3.2 원본 전체 반복 빌드와 JAR 차이

**원본 빌드 두 번 모두 MVC 컴파일에서 실패했다.** 기본 JAR 28개 중 27개만 반복 생성됐다. 누락 클래스를 따로 보충한 파생본끼리는 28개 모두 일치하지만 센터와 전체 SHA-256이 같은 JAR은 두 조건 모두 없다. [후보 판정](../contribution/candidate-board.md)은 **HOLD**다.

**2026-12-30 미착수 그룹 재실행.** 네 실행을 다시 돌렸다: 원본 a·b 모두 BUILD FAILURE(MVC 미생성·종료 1), 파생본은 종료 0. 대조기는 `build/phase15/10/comparison-r8azehce`에 보고서를 썼다 — 원본 27/28 생성·MVC 양쪽 미생성·파생본 28개 일치·센터 해시 일치 0개. 과거 판정과 같다. 판정(HOLD)은 그대로다.

## 15차 · Validation 조립 영수증과 최종 JAR 대조

14차의 빌드 네 건을 **다시 빌드하지 않고** 대조했다. `spring-modules-validation:0.9`의 최종 JAR을 A·B에서 각각 열어 경로별 비압축 바이트를 비교했다. 아래 해시는 파일 전체 SHA-256의 앞 12자리다.

| 최종 JAR | A / B | 보관 Git 원본 대비 추가 클래스 / 같은 리소스 | 센터와 같은 클래스 / 리소스 |
| --- | --- | --- | --- |
| Git 원본 | `be093b8a2ce6` / `be093b8a2ce6` | 0 / 10 | 클래스 없음 / 10 |
| 파생본 | `1ef6ed907a48` / `1ef6ed907a48` | 418 / 10 | 209 / 10 |

각 파생본의 조립 영수증(`9511eff7eeee`)과 조립 JAR(`b3c06ac97846`)을 리소스 경로·`target/classes`·최종 JAR까지 연결했다. 최종 JAR의 클래스·리소스·Maven 메타데이터는 각각 해당 보관본(원본 `08e6fd34871b`, 파생본 `3c88b69d83a3`)과 같았다. 보관본은 ZIP 시각이 달라 그대로 반복 산출물로 쓸 수 없다. 센터 기본 JAR(`0a777ae009f7`)과는 파생본의 `FieldChecks`를 포함한 클래스 209개가 다르다. **공급자의 조립 명령이나 소스 개정판을 확인한 것은 아니다.**

저장소 루트에서 다음과 같이 대조한다. `--assembly`의 [보관 원본·파생본·조립물 경로](../verification/runtime/validation/README.md#원본에서-빠진-418개-클래스의-조립-경로-확인하기)와 센터 기본·소스 JAR, 아래의 원본·파생본 반복 폴더가 필요하다. JSON의 조립 부분이 같아도 원본이나 파생본 기록이 다른 입력에서 왔다면 거부한다.

```sh
mise exec python@3.12.16 -- python -B -m verification.runtime.repro43.pair \
  --work build/phase14/14/run-aO1KCGvR --assembly build/phase14/08/assembly-GFJgXQIb
```

예상 종료값은 **1**(원본 MVC 양쪽 미생성)이다. 입력 불일치는 **2**다. 새 보고서는 `build/phase15/10/comparison-*/report.json`에 쓴다. `modules["org.egovframe.rte:spring-modules-validation:0.9"].overlay`의 `a.validation`과 `b.validation`에서 각각 영수증·조립물 해시, 클래스·리소스 지문, 보관 원본 대비 추가 수와 센터 일치 수를 확인할 수 있다.

## 14차 · 원본과 독립 조립 파생본을 각각 두 번 빌드

`build/phase14/14/run-aO1KCGvR`의 네 실행은 같은 macOS arm64 호스트에서 소스·Maven 저장소·홈·임시 폴더를 분리했다. 13차 산출물이나 센터의 컴파일된 클래스를 빌드에 투입하지 않았다. JDK 8u514, Maven 3.9.16, UTC, `umask 022`, 고정 시각과 오프라인 `clean package` 조건은 아래 13차와 같다. **시험은 생략**했으며 독립 호스트 간 대조가 아니다.

| 입력 | Maven 종료 a / b | 각 실행 성공 프로젝트 | a ↔ b 전체 SHA-256 일치 / 대상 | 각 실행 클래스 | 각 실행 센터 해시 일치 |
| --- | --- | ---: | ---: | ---: | ---: |
| Git 원본 | 1 / 1 | 30/31 | 27/28 | 460 | 0/27 |
| validation 0.9 재컴파일 파생본 | 0 / 0 | 31/31 | 28/28 | 907 | 0/28 |

- 원본 validation에는 클래스가 없고 `RteFieldChecks.java` 21·43행에서 `FieldChecks`를 찾지 못했다. MVC의 양쪽 미생성은 `missing-both`로 남겼다. 31개 프로젝트 중 POM 전용 3개만 JAR 분모에서 제외했다.
- 파생본은 매번 [센터 소스의 Java 314개를 별도 컴파일](../verification/runtime/validation/README.md)했다. 각 조립 JAR의 SHA-256은 `b3c06ac97846a959057ab1ae196ee5f534ff9f7acb5a3f2373a351b4bc9f50a8`이다. 두 조립물과 08번 별도 대조 기록이 일치했다. 리소스 10개와 클래스 418개가 각 트리의 리소스 경로, `target/classes`, 최종 validation JAR에 같은 바이트로 들어갔다. **조립 JAR과 Maven이 만든 최종 JAR은 다른 파일**이다.
- 네 실행에서 기본 JAR 26개는 그대로였다. 나머지는 validation 내용 변경과 MVC 29개 클래스 신규 생성이다. 파생본의 907개 클래스 경로는 센터와 같지만 바이트가 같은 것은 validation 209개와 dataaccess 3개다. MVC는 29개 모두 다르다. 클래스가 없는 JPA·MongoDB는 바이트코드 일치로 세지 않는다. `fdl.access`·`crypto`·`security`는 센터에 없는 리소스가 각 3개씩 있다.

### 실제 기본 JAR 28개

각 해시는 해당 조건의 a·b가 공유하는 전체 SHA-256의 앞 12자리다. 마지막 두 열은 파생본의 클래스 수와 센터의 같은 경로에서 **바이트가 다른 클래스 수**다. 같은 그룹이나 버전을 가정하지 않고 POM 좌표를 표시했다.

| GAV | 원본 | 파생본 | 클래스 | 센터와 다름 |
| --- | --- | --- | ---: | ---: |
| `org.egovframe.boot:org.egovframe.access.spring.boot.starter:4.3.2` | e84b5f683c76 | e84b5f683c76 | 14 | 14 |
| `org.egovframe.boot:org.egovframe.crypto.spring.boot.starter:4.3.2` | 9b837f23dd00 | 9b837f23dd00 | 16 | 16 |
| `org.egovframe.boot:org.egovframe.security.spring.boot.starter:4.3.2` | c38246cc0d4d | c38246cc0d4d | 20 | 20 |
| `org.egovframe.rte:org.egovframe.rte.bat.core:4.3.2` | 11166981a42c | 11166981a42c | 61 | 61 |
| `org.egovframe.rte:org.egovframe.rte.fdl.access:4.3.2` | a9197a9b106e | a9197a9b106e | 16 | 16 |
| `org.egovframe.rte:org.egovframe.rte.fdl.cmmn:4.3.2` | a265ebf39c2e | a265ebf39c2e | 21 | 21 |
| `org.egovframe.rte:org.egovframe.rte.fdl.crypto:4.3.2` | 1a6b6b3dfdc4 | 1a6b6b3dfdc4 | 17 | 17 |
| `org.egovframe.rte:org.egovframe.rte.fdl.excel:4.3.2` | dadc2e60e697 | dadc2e60e697 | 8 | 8 |
| `org.egovframe.rte:org.egovframe.rte.fdl.filehandling:4.3.2` | d31b15e95f2a | d31b15e95f2a | 17 | 17 |
| `org.egovframe.rte:org.egovframe.rte.fdl.idgnr:4.3.2` | aed7a82227d6 | aed7a82227d6 | 17 | 17 |
| `org.egovframe.rte:org.egovframe.rte.fdl.logging:4.3.2` | b115d8646197 | b115d8646197 | 5 | 5 |
| `org.egovframe.rte:org.egovframe.rte.fdl.property:4.3.2` | 550cf32cebea | 550cf32cebea | 5 | 5 |
| `org.egovframe.rte:org.egovframe.rte.fdl.reactive:4.3.2` | 9c8365ab4203 | 9c8365ab4203 | 3 | 3 |
| `org.egovframe.rte:org.egovframe.rte.fdl.security:4.3.2` | 3d4704415569 | 3d4704415569 | 37 | 37 |
| `org.egovframe.rte:org.egovframe.rte.fdl.string:4.3.2` | 757ee47567fa | 757ee47567fa | 5 | 5 |
| `org.egovframe.rte:org.egovframe.rte.fdl.xml:4.3.2` | 01704c4a1585 | 01704c4a1585 | 16 | 16 |
| `org.egovframe.rte:org.egovframe.rte.itl.integration:4.3.2` | 39d4535c98e3 | 39d4535c98e3 | 66 | 66 |
| `org.egovframe.rte:org.egovframe.rte.itl.webservice:4.3.2` | b9de60d19543 | b9de60d19543 | 39 | 39 |
| `org.egovframe.rte:org.egovframe.rte.psl.data.jpa:4.3.2` | 55e0ed4c6c03 | 55e0ed4c6c03 | 0 | 0 |
| `org.egovframe.rte:org.egovframe.rte.psl.data.mongodb:4.3.2` | ab24165c6e30 | ab24165c6e30 | 0 | 0 |
| `org.egovframe.rte:org.egovframe.rte.psl.dataaccess:4.3.2` | 9b6f37e66cde | 9b6f37e66cde | 36 | 33 |
| `org.egovframe.rte:org.egovframe.rte.psl.reactive.cassandra:4.3.2` | 520b96ca2f26 | 520b96ca2f26 | 2 | 2 |
| `org.egovframe.rte:org.egovframe.rte.psl.reactive.mongodb:4.3.2` | 30b409fa7c3a | 30b409fa7c3a | 2 | 2 |
| `org.egovframe.rte:org.egovframe.rte.psl.reactive.r2dbc:4.3.2` | e07425eedfff | e07425eedfff | 2 | 2 |
| `org.egovframe.rte:org.egovframe.rte.psl.reactive.redis:4.3.2` | 65cceff19c02 | 65cceff19c02 | 2 | 2 |
| `org.egovframe.rte:org.egovframe.rte.ptl.mvc:4.3.2` | 미생성 | cba44398630c | 29 | 29 |
| `org.egovframe.rte:org.egovframe.rte.ptl.reactive:4.3.2` | 4461c51b6c1d | 4461c51b6c1d | 33 | 33 |
| `org.egovframe.rte:spring-modules-validation:0.9` | be093b8a2ce6 | 1ef6ed907a48 | 418 | 209 |

### 네 실행과 오프라인 재대조

저장소 루트에서 [원본 캐시와 컴파일 의존성 12개](../verification/runtime/repeat.md), [08번 조립 경로 검사](../verification/runtime/validation/assembly.py)의 JSON을 준비한다. `--assembly`는 대조 전용 기록으로 Maven 입력이 아니다.

```sh
mkdir -p build/phase14/14
out=$(mktemp -d build/phase14/14/run-XXXXXXXX)
JAVA_HOME=$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8)
export JAVA_HOME
mise exec python@3.12.16 -- python -B -m tools.repeat_build --line line43 \
  --repository build/phase7/maven43 --work "$out/original" || test "$?" -eq 1
mise exec python@3.12.16 -- python -B -m tools.repeat_build --line line43 \
  --repository build/phase7/maven43 --work "$out/overlay" \
  --rebuild-validation build/phase9/03/deps --center build/phase7/center
mise exec python@3.12.16 -- python -B -m verification.runtime.repro43.pair \
  --work "$out" --assembly build/phase14/08/assembly-GFJgXQIb
```

보관본만 재대조하려면 `out=build/phase14/14/run-aO1KCGvR`로 마지막 명령만 사용한다. [대조기](../verification/runtime/repro43/pair.py)는 원본과 파생본의 Git 파일·로그·실제 산출물·센터 원장을 다시 읽고 파생본에는 확인한 조립 클래스만 허용한다. `build/phase14/14/comparison-zrrvp5f9/report.json`의 `modules`에 좌표별 네 파일의 해시와 미생성, 센터 해시, 각 해시의 비압축 내용 차이를 기록했다. 새 실행은 별도 폴더를 만든다. 종료 0은 두 조건 모두 로컬 반복 충족, **1은 반복 미충족(이번 원본 MVC 미생성)**, 2는 입력·대조 오류다. 파생본 성공은 원본 실패를 지우거나 센터의 조립 방법을 증명하지 않는다.

## 13차 · 태그 그대로 전체 모듈 두 번 빌드

[원본 태그](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9)의 루트에서 `clean package`를 두 번 새로 실행했다. 아래 두 쌍은 따로 검증했다. 프로젝트 수에는 POM 전용 3개가 포함되며 센터 비교는 생성한 기본 JAR만 센다.

| 입력 쌍 | Maven 종료 a / b | 각 실행 성공 프로젝트 | a ↔ b 전체 해시 일치 / 대상 | 각 실행 센터 일치 | MVC |
| --- | --- | ---: | ---: | ---: | --- |
| 13차 신규 `build/phase13/33/run-6smHz2cP/pair` | 1 / 1 | 30/31 | 27/28 | 0/27 | 양쪽 미생성 |
| [기존 기록](reproducibility.md) `build/phase9/11/full43` 재대조 | 1 / 1 | 30/31 | 27/28 | 0/27 | 양쪽 미생성 |

- 각 트리에서 Maven 출력 디렉터리를 제외한 파일 **1,416개**의 목록·Git blob·실행 비트가 고정 커밋과 같았다. 모듈별 Java 원본 수와 컴파일 로그도 대조했다. JAR 대상 28개 중 25개에서 `javac` 입력은 총 419개다. **MVC 26개는 시도한 수**이지 성공한 수가 아니다. `psl.data.jpa`, `psl.data.mongodb`, `spring-modules-validation`은 컴파일할 Java가 없고 기본 JAR은 생성됐다. 생성된 27개에 담긴 클래스는 총 460개다.
- validation 0.9는 클래스 0개로 패키징됐다. 뒤이어 MVC만 [RteFieldChecks.java 21·43행의 `FieldChecks` 누락](../verification/runtime/line43.md)으로 실패했다. `-fae`로 나머지 프로젝트를 계속 빌드했다. `missing-both`는 **미생성**이지 같은 JAR이 아니다. validation을 제외하거나 [클래스를 보충한 파생본](../verification/runtime/repeat.md)은 사용하지 않았다.
- 매 실행 매니페스트 27/27, 중앙·로컬 DOS 시각 각각 963/963항목이 [고정 조건](reproducibility.md)을 충족했다. 같은 호스트에서 시험을 생략한 결과이며 전체 성공이나 센터 재현을 뜻하지 않는다.

### 전체 반복 및 재대조

저장소 루트에서 macOS arm64, Azul JDK 8u514, Maven 3.9.16, `ko_KR`·UTF-8을 사용했다. [원본 실행기](../tools/repeat_build.py)는 `build/phase5/runtime/objects.git`에서 두 트리를 따로 풀고 `build/phase7/maven43`을 독립된 캐시 두 개로 복사해 초기 지문을 대조한다. 대상 좌표를 미리 넣지 않는다. Maven 오프라인, UTC, `umask 022`, `outputTimestamp=2026-01-01T00:00:00Z`다.

```sh
mkdir -p build/phase13/33
out=$(mktemp -d build/phase13/33/run-XXXXXXXX)
JAVA_HOME=$(mise exec python@3.12.16 -- python -B -m tools.jdks --home 8)
export JAVA_HOME
mise exec python@3.12.16 -- python -B -m tools.repeat_build \
  --line line43 --repository build/phase7/maven43 --work "$out/pair" || test "$?" -eq 1
# 반복 미충족(1)이어도 두 실행의 근거를 대조한다.
mise exec python@3.12.16 -- python -B -m verification.runtime.repro43.whole --work "$out/pair"
```

기존 쌍만 읽을 때는 마지막 명령의 `--work`에 `build/phase9/11/full43`을 지정한다. [대조기](../verification/runtime/repro43/whole.py)는 두 로그의 프로젝트 계획·실행·요약과 실제 JAR 경로, [기록·내장 POM·센터 캐시](../tools/repro_profile.py)를 검사한다. 보관본의 초기 캐시 지문은 기록값이다. 두 쌍의 `result.json` SHA-256은 같아도 실행별 로그 해시는 다르며 `build/phase13/33/whole-*/report.json`에 따로 남긴다. `summary.local_pass` 기준으로 종료 0은 원본 전체 반복 충족, **1은 미충족**(실측), 2는 입력·대조 오류다. 다른 종류의 빌드 오류를 MVC 누락으로 판정하지 않는다.

## 12차 · 구버전 XSD를 보존한 부분 빌드

2026-12-29 KST · **Foundation 7개를 새로 컴파일한 두 빌드끼리는 JAR 전체 SHA-256이 7/7 같고, 센터와는 0/7이다.** 센터와 다른 클래스는 [JDK 8 원본](../verification/runtime/line43.md)의 106개에서 0개로, ZIP 외부 속성 차이는 [기존 JDK 17 대조군](jar-comparison.md)의 186개에서 0개로 줄었다. [원본 판정](../contribution/candidate-board.md)의 0/27과 **HOLD**를 유지한다.

[태그의 Foundation](https://github.com/eGovFramework/egovframe-runtime/tree/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/Foundation)에서 추가 XSD가 있는 세 모듈과 내부 의존성 네 개만 골랐다. 태그의 소스·POM·리소스를 수정하지 않았다. 아래 열은 모두 **센터 대비 차이**다. 시각·속성은 공통 ZIP 항목 250개, 순서는 공통 경로의 중앙·로컬 순서가 다른 JAR 수다.

| 빌드 | 클래스 / 매니페스트 | 압축 데이터 | 외부 속성 | 중앙 / 로컬 시각 | 중앙 / 로컬 순서 | 재빌드에만 있는 파일 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 원본 JDK 8 · Maven 3.9.16 | 106 / 7 | 113 | 186 | 250 / 250 | 0 / 0 | 9 |
| 기존 JDK 17 · Maven 3.9.12 | 0 / 0 | 0 | 186 | 250 / 250 | 0 / 0 | 9 |
| 새 JDK 17 · Maven 3.9.12 · 생성 마스크와 시각 고정 | 0 / 0 | 0 | 0 | 250 / 250 | 7 / 7 | 9 |

**기존 JDK 17 대조군과 새 빌드를 직접 비교**하면 디렉터리를 포함한 259개 경로가 모두 같다. 클래스 106개·리소스 31개·메타데이터 21개의 비압축 내용과 압축 데이터도 같다. `access`·`crypto`·`security`의 [4.2.0·4.3.0·4.3.1 XSD](source-comparison.md)를 각각 세 개씩 유지했기 때문에 이 세 모듈은 센터와 파일 구성이 다르다. 나머지 네 모듈은 포장만 다르다.

| `org.egovframe.rte.fdl.` 뒤의 이름 | 클래스 / 리소스 | 센터와 다른 외부 속성: 기존 JDK 17 → 새 빌드 | 두 새 JAR의 공통 SHA-256 |
| --- | ---: | ---: | --- |
| `access` | 16 / 7 | 29 → 0 | `5be3c76cf7881898668445c62f17101337969b16f105f2f497884d583bd967c0` |
| `cmmn` | 21 / 3 | 35 → 0 | `0d0967f437732ab1f614028804241d9eef8c22c1f634f9c3219695d18d482e4f` |
| `crypto` | 17 / 6 | 28 → 0 | `737558e0487058ec0a6bd0dafb9308375bead4c2130010edde3e8896ea6b40fd` |
| `logging` | 5 / 0 | 13 → 0 | `6dd3e6ee258581c60e207854a327d01ef2d3e11d9d3ee9f3f002f7119eb88996` |
| `property` | 5 / 3 | 15 → 0 | `fe258d9f9e2c2d181191af8868c746adcee5a7d7d93c50afbe30fcd727871b76` |
| `security` | 37 / 12 | 55 → 0 | `f2ed5d888176f0e25d2c054e3ee546cb5a531a9b47cf60d020d3d9f26405ef9d` |
| `string` | 5 / 0 | 11 → 0 | `9d4da61124b8889114188740f7ca53544c5899992b4d56c8399e33b7aeb05db2` |

### 반복 조건과 재실행

- [기존 단일 모듈 실험](#11차--logging-단독-실측)과 같이 소스 추출은 `umask 077`, Maven 실행은 `022`로 분리했다. **센터 시각 대신** 소스 커밋의 `%ct`인 `1794904849`를 일괄 `-Dproject.build.outputTimestamp`에 지정했다. 센터의 기록을 헤더에 옮기거나 JAR을 사후 수정하지 않았다. 고정 빌드의 순서는 센터와 달라져 [같은 바이트 위치별 분해](jar-delta.md)는 7쌍 모두 적용할 수 없다.
- Linux arm64, Temurin 17.0.20.1, `C.UTF-8`, UTC에서 `-pl`로 지정한 모듈에만 `compile`(`release 8`)과 JAR Plugin 3.4.1의 `jar`를 실행했다. 네트워크 없는 같은 컨테이너의 빈 작업 폴더 두 곳에서 각각 100개 소스를 컴파일했다. Jansi 네이티브 로드 오류와 `When.MAYBE` 경고가 있었고 두 번 모두 Maven은 성공했다. 단일 반복이므로 환경별 독립 효과나 다른 OS에서의 일치, 기능 시험·전체 빌드를 입증하지 않는다.
- 아래 11차의 로컬 이미지·Git 객체·Maven 배포본·읽기 전용 캐시를 사용한다. [대조기](../verification/runtime/repro43/repeat.py)는 [센터 원장](build-inputs.json)과 `build/phase8/12/{original,matched}.json`을 읽고 `build/phase7/center`, `build/phase8/04/source43`, `build/phase7/jdk17-43`의 기본 JAR 크기·SHA-256을 각각 대조한다. 기존 산출물은 컴파일 입력으로 쓰지 않는다.

```sh
PYTHONDONTWRITEBYTECODE=1 mise exec python@3.12.16 -- python -m verification.runtime.repro43.repeat
```

저장소 루트에서 비 root 계정으로 실행한다. `build/phase12/35/`의 새 비공개 폴더에 `results.json`을 쓴다. `modules`의 `original`·`matched`·`fixed`는 센터와 각 빌드, `matched_vs_fixed`는 기존 JDK 17과 새 빌드 A, `repeat`은 새 빌드 A와 B를 비교한다. 종료 0은 기존 JDK 17 파일 내용·경로 보존과 반복 해시 일치, 1은 둘 중 하나라도 불일치, 2는 입력·빌드·대조 오류다. **센터와의 일치는 종료 조건이 아니다.**

## 11차 · logging 단독 실측

`org.egovframe.rte:org.egovframe.rte.fdl.logging:4.3.2`는 원본 클래스만 다시 포장해도 센터와 5개 모두 다르다. 태그에서 JDK 17로 다시 컴파일하면 5개 모두 같아졌다. 아래에서는 12차와 달리 센터의 최빈 시각을 시험 입력으로 사용했다.

[센터 원장](build-inputs.json)의 기본 JAR과 [원본 빌드](../verification/runtime/line43.md) 중 MVC나 validation 없이 독립적으로 컴파일할 수 있고 클래스·매니페스트가 모두 다른 모듈을 골랐다. 센터 validation을 쓴 대조군이 아니다. 모든 행에서 공통 경로는 디렉터리 11개, 클래스 5개, 매니페스트와 Maven 파일 3개다. 표의 수는 해당 경로의 **불일치 개수**다. 순서는 중앙·로컬이 모두 같은 판정을 보였다.

| 대상 | 클래스 | 압축 데이터 | 중앙 / 로컬 DOS 시각 | 외부 속성 | 순서 | 전체 바이트 | 전체 SHA-256 일치 |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `original` 기존 JDK 8 원본 | 5 | 6 | 19 / 19 | 13 | 같음 | 7,722 | 아니오 |
| `repack` 원본 클래스, 고정, 022 | 5 | 5 | 7 / 7 | 12 | 다름 | 7,716 | 아니오 |
| `default` 새 컴파일, 시각 미지정, 022 | 0 | 0 | 19 / 19 | 0 | 다름 | 7,733 | 아니오 |
| `private` 새 컴파일, 고정, 077 | 0 | 0 | 7 / 7 | 13 | 다름 | 7,733 | 아니오 |
| `fixed-a`, `fixed-b` 각각 새 컴파일, 고정, 022 | 0 | 0 | 7 / 7 | 0 | 다름 | 7,733 | 아니오 |

- `repack`은 기존 `target/classes`의 권한을 보존하고 `jar`만 실행했다. 원본 JAR과 클래스 경로·바이트가 같은지 별도로 검사했다. 기존 매니페스트의 `Created-By`(JAR Plugin 3.5.0), `Build-Jdk-Spec`(1.8), `Java-Version` 차이는 없어졌지만 클래스 차이는 남았다. `repack`과 `fixed-a`는 같은 패키징 옵션이다. 재컴파일로 차이를 줄인 결과이지 특정 컴파일러 옵션 하나를 원인으로 확정한 것이 아니다.
- `private` → `fixed-a`에서 Maven 실행 마스크만 바꾸면 속성 차이가 13 → 0이다. `default` → `fixed-a`에서 `-Dproject.build.outputTimestamp=2026-11-16T17:42:28Z`를 주면 시각은 19 → 7이다. 센터 기록의 최빈값을 시험 입력으로 삼았으며 [DOS 시각](jar-times.md)에서 시간대를 알아낸 것이 아니다. 센터의 `META-INF/` 아래 7항목 중 `pom.xml`은 11월 10일 09:54:26, 나머지 6항목은 11월 16일 17:42:30이다. 한 시각으로는 모두 맞출 수 없다.
- 고정 빌드에서는 센터의 `logging/util/` → `logging/db/` 순서가 반대다. 두 JAR이 모두 7,733바이트여도 헤더 위치가 어긋난다. [바이트 대조](jar-delta.md)의 `aligned: null`은 잔차 0이 아니다. 시간·권한을 지우거나 정렬해 다시 해시하지 않았다.

| JAR | SHA-256 |
| --- | --- |
| 센터 | `40b83fe9284476aa38456c8f625b88409f3b5afb201997578da0d401415cdfa1` |
| 원본 | `b22046bddedf080bcc366cbe30167b1874152bee8575e71b62605a18d0310ed2` |
| `repack` | `6fa791d0d0fe9fc9927b59ce45a94033fd7db29cd6a0251f244e73fbef0738be` |
| `default` (시각에 따라 변동) | `a1125fbf7138c8b428b02bbdf58ee28b21ccea087e801f762b034a0f8828b01b` |
| `private` | `648d042bf6f81834a1296db4f272cfde4b03e75d1fb97883411399f183b5e451` |
| `fixed-a` = `fixed-b` | `5cc717277bcc84a1f7cce5106bd0ae07a1b35587bcb5344b74ee5eb9fc0b5e11` |

### 단독 실험 재실행

저장소 루트에서 비 root 계정으로 실행한다. [실험 코드](../verification/runtime/repro43/__main__.py)는 `build/phase8/04/source43`의 위 원본 해시와 `build/phase7/center`의 크기·해시를 확인한다. `build/phase5/runtime/objects.git`에서 `34c80d0f2c1dd6aaa491481e27a9961fa7222fb9`의 루트 POM과 해당 모듈만 꺼낸다. `build/phase7`의 `apache-maven-3.9.12-bin.tar.gz`(원장 SHA-512 검사)와 `cache-jdk17-43`, `build/phase9/12/line51-arm64.iid`가 가리키는 로컬 JDK 17 이미지가 필요하다. Beta 소스나 산출물은 사용하지 않는다.

```sh
mise exec python@3.12.16 -- python -m verification.runtime.repro43
```

Linux arm64, Temurin 17.0.20.1, UTC, Maven 3.9.12 오프라인, JAR Plugin 3.4.1. 네트워크 없는 일회용 컨테이너에 입력을 읽기 전용으로 연결했다. 매번 별도 디렉터리에 마스크 `077`로 풀고 표의 마스크로 Maven을 실행했다. `repack` 외에는 소스 4개를 `release 8`로 컴파일했다. `/tmp` 실행 제한으로 Jansi 네이티브 라이브러리 로드 오류가 로그에 남았고 Maven 다섯 실행은 모두 종료값 0으로 JAR을 생성했다. 기능 시험·전체 빌드 결과가 아니다.

출력 경로는 매번 새 `build/phase11/33/` 하위 폴더다. 실측은 `tmpllhwmnxg/results.json`의 `center`(경로별 차이와 전체 해시), `repack_vs_original.bytecode_match=true`, `repeat.identical=true`다. 종료값 0은 측정 완료이지 센터 일치가 아니다. 동일 컨테이너의 두 작업 경로에서만 반복했고 다른 파일 시스템·JDK·모듈의 결과나 공급자 환경을 입증하지 않는다. [다른 모듈의 추가 XSD](source-comparison.md), validation 클래스 누락, MVC 빌드 실패는 이 조합으로 해결되지 않는다.
