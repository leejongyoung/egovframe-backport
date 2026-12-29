# 실행환경 모듈별 재빌드 대조표 만들기

**2026-12-29 KST 기준.** Maven이 패키징한 프로젝트 수와 센터 JAR을 재현한 모듈 수는 다르다. 루트와 Parent는 POM 전용이고, `spring-modules-validation:0.9`는 패키징해도 [센터에 있는 클래스가 빠진다](fieldchecks.md). 대조표는 **전체 JAR 바이트, 클래스, 리소스, 메타데이터, 서명 파일, 소스**를 따로 보여 준다. 대상은 실행환경 자체이며 [센터 포크의 재현 근거](reproducibility.md)와 합산하지 않는다.

## 입력과 실행

저장소 루트에서 Python 3.12를 사용한다. [4.3.2 원본 빌드 A](../verification/runtime/line43.md)와 [5.1.0-Beta-2 빌드](../verification/runtime/line51.md)를 각각 새 디렉터리에서 실행한 뒤 `target`을 남긴다. 아래 `source43`, `source51`은 각 빌드에서 사용한 실제 루트로 바꾼다. 실패한 모듈에 다른 실행의 JAR을 복사하지 않는다.

1. 센터 파일이 없을 때만 온라인에서 `python3 -m tools.cache --runtime --repository build/phase7/center --fetch`를 실행한다. [원장](build-inputs.json)의 `runtime_comparisons`에 고정한 URL·크기·SHA-256을 사용한다. Maven 빌드가 쓰는 로컬 저장소와 분리한다.
2. 다음 단계는 **오프라인**이다. 첫 명령은 캐시 전체 검사로, 표에서 쓰지 않는 이전 버전·POM·Javadoc도 포함한다. 둘째 명령은 모듈에 필요한 바이너리와 소스만 검사해 같은 관측값으로 Markdown과 JSON을 만든다. `--json-output`을 생략하면 Markdown만 만든다.

```sh
python3 -m tools.cache --runtime --repository build/phase7/center
python3 -m tools.rebuild_report \
  --line43 build/phase7/source43 \
  --line51 build/phase7/source51 \
  --repository build/phase7/center \
  --output build/phase8/12/reproducibility.md \
  --json-output build/phase8/12/reproducibility.json
```

[4.3.2 루트](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L11-L56)와 [5.1.0-Beta-2 루트](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L11-L61)의 SHA-256을 [릴리스 기록](releases.csv)과 대조한다. 두 Beta가 Maven 버전 `5.1.0`을 공유하므로 버전만으로 구분하지 않는다. 하위 POM에서 직접 선언한 좌표와 부모에게 물려받은 `groupId`·`version`을 읽는다. 이 두 태그의 직속 모듈과 기본 파일명 `target/<artifactId>-<version>.jar`가 대상이다. Maven을 실행하거나 임의 프로필·속성·사용자 정의 출력 경로를 해석하지 않는다.

| 기준 태그 | 루트 포함 프로젝트 | POM 전용 | JAR 대상 | 같은 좌표의 센터 바이너리 / 소스 원장 건수 |
| --- | ---: | ---: | ---: | ---: |
| `v4.3.2-Final` | 31 | 3 | 28 | 28 / 26 |
| `v5.1.0-Beta-2` | 34 | 3 | 31 | 31 / 31 |

위 수는 **입력 범위**다. 산출물이 없거나 캐시가 비면 실제 대조 건수는 줄어든다. 4.3.2의 [JPA](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.data.jpa/4.3.2/org.egovframe.rte.psl.data.jpa-4.3.2.jar)와 [MongoDB](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.data.mongodb/4.3.2/org.egovframe.rte.psl.data.mongodb-4.3.2.jar)는 메타데이터만 있는 JAR이다. 각각의 [JPA 소스](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.data.jpa/4.3.2/org.egovframe.rte.psl.data.jpa-4.3.2-sources.jar)와 [MongoDB 소스](https://maven.egovframe.go.kr/maven/org/egovframe/rte/org.egovframe.rte.psl.data.mongodb/4.3.2/org.egovframe.rte.psl.data.mongodb-4.3.2-sources.jar)는 관측 시 HTTP 404로 원장에 없다. 바이너리는 비교하되 두 파일의 부재를 소스나 클래스 일치로 세지 않는다.

실제 원본·대조군과 JDK 17 추가 빌드의 집계는 [JAR 비교 결과](jar-comparison.md)에서 확인한다. 성공한 패키징 수가 같더라도 `target`이 없는 모듈과 클래스 일치 수는 달라진다.

## JSON에서 출처와 차이 추적하기

`schema_version: 1`의 `lines`는 계열별 기록이다. `tag`와 `reference_commit`은 [원장](releases.csv)의 **비교 기준**이고, `root_pom_sha256`은 해당 값과 일치한 입력 루트 POM의 해시다. `modules`는 루트(`.`)부터 선언 순서대로 싣는다. 같은 Maven 버전의 다른 Beta나 다른 빌드와 합치지 않는다.

| 모듈 필드 | 확인할 수 있는 내용 |
| --- | --- |
| `path`, `gav`, `packaging`, `pom_sha256` | 루트 기준 경로와 실제 읽은 POM의 좌표·종류·해시. 하위 POM 누락 시 경로만 남고 나머지는 `null`이다. 하위 해시는 릴리스 원장과 대조한 값이 아니다. |
| `official`, `sources` | 센터 기본 JAR과 소스 JAR 각각의 `status`. `verified`만 원장의 URL·크기·SHA-256과 로컬 캐시 대조를 마쳤다. `cache-missing`의 URL·크기·해시는 **기대값**이며 `unpinned`에는 기대값이 없다. |
| `target`, `binary` | 모듈 기준 재빌드 파일 경로·크기·SHA-256과 [JAR 상세 비교](jar-comparison.md) 결과. `target`이 있어도 센터 파일을 확인하지 못하면 `binary`는 `null`이다. 대조한 경우 `binary`는 `tools.jar_compare.compare`와 같아 ZIP 필드와 매니페스트 차이까지 조회할 수 있다. |
| `source_counts` | [소스 비교](source-comparison.md)의 `equal`, `changed`, `missing`, `extra` 파일 수. 소스 대조를 하지 않았으면 `null`이다. |

`summary.compared`는 대조한 쌍, `identical`은 전체 일치, `bytecode_match`는 클래스가 있고 모두 일치한 **모듈 수**다. `matched_class_files`만 해당 모듈의 **클래스 파일 수**를 합산한다. 예를 들어 [JDK 17·Maven 3.9.12 대조군](jar-comparison.md)은 4.3.2에서 센터 validation을 사용했으므로 25개 모듈의 489개 클래스에 validation 자체는 포함되지 않는다. 매니페스트 차이만으로 양쪽의 JDK·Maven 버전이나 빌드 명령을 확정하지 않는다. `limits`에 적은 대로 이 기록은 빌드 주체가 서명한 출처 증명이 아니다.

## 표 읽기

- **대상과 분모:** 루트 포함 프로젝트 수는 POM 전용 + 하위 POM 누락 + JAR 대상이다. 센터 확인과 `target` 존재는 각각 세며, 둘의 교집합만 JAR 대조에 들어간다. `원장 없음`은 고정한 근거가 없다는 뜻이고 `캐시 없음`은 고정된 파일을 로컬에서 찾지 못했다는 뜻이다. 다른 버전·분류자·빌드 저장소 파일로 대신하지 않는다.
- **전체와 클래스:** `전체 일치`는 압축과 ZIP 구성까지 포함한 JAR SHA-256 일치다. 클래스 일치 + 다름 + 양쪽 없음 = JAR 대조다. 클래스 수가 같아도 경로나 바이트가 다르면 `다름`이다. 클래스가 한쪽에만 있어도 `다름`이고, 비교할 JAR 자체가 없으면 `—`다. 리소스·메타데이터·서명 파일도 같은 경로의 비압축 바이트를 대조한다. 서명 파일 비교는 서명 검증이 아니다. 차이가 난 파일명과 ZIP 구성은 [JAR 상세 대조](jar-comparison.md)에서 확인한다.
- **소스:** `일치/변경/Git 전용/JAR 전용` 순으로 파일 수를 표시한다. [소스 대조](source-comparison.md)는 `target`에 의존하지 않는다. 예를 들어 4.3.2 원본 MVC는 컴파일 실패로 JAR을 대조할 수 없어도 Git과 소스 JAR은 비교할 수 있다. 반대로 소스가 일치해도 컴파일러·생성 입력·의존성·패키징이 같았다는 근거는 아니다.
- **대조군:** 4.3.2에서 센터 validation을 사용한 빌드 B는 `--line43 build/phase7/control43`으로 바꾸고 두 출력 파일명을 각각 `control-reproducibility.md`, `control-reproducibility.json`으로 바꾼다. 이때 validation의 `target` 부재는 의도한 제외다. 대조군 MVC 일치 여부를 원본의 빈칸에 합치지 않는다. 5.1.0 쪽은 같은 입력을 다시 표시할 뿐이다.

종료 코드 0은 보고서 생성 완료만 뜻한다. 파일 차이와 미관측은 그대로 남는다. 두 출력은 파일별로 교체하므로 오류가 나면 어느 쪽도 이번 결과로 쓰지 않는다. JAR 내부 경로가 있는 JSON과 Markdown은 입력 디렉터리 밖 `build/`에 둔다. 커밋·JDK·명령·시험 결과는 각 빌드 기록에서 별도로 확인한다. 이 대조표는 배포 승인이나 센터의 실제 빌드 절차를 판정하지 않는다.
