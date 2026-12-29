# 실행환경과 `-egov.N` JAR의 재빌드 근거

**네 태그 모두 관리 좌표와 공개 파일은 대조할 수 있지만, 같은 바이트를 다시 만들 수 있는지는 미확인입니다.** 실행환경의 빌드와 그 빌드가 내려받는 포크의 빌드를 구분합니다. 실행환경 태그의 커밋을 Spring 등 포크의 수정 커밋으로 쓰지 않습니다. 이 비공식 조사는 빌드·실행·역분석을 하지 않았습니다.

## 태그별 결과와 공개 빌드 안내

2026-12-29 기준입니다. 태그 링크는 당시 커밋의 공식 README입니다. 네 문서 모두 **실행환경 프로젝트 루트에서** Maven 3.6 이상으로 `mvn clean install`을 안내합니다. 4.3 계열은 JDK 8 이상, 5.1 계열은 JDK 17 이상입니다. 이는 공개 안내이지 실제 배포에 쓴 도구의 정확한 버전이나 포크 재빌드 명령이 아닙니다.

| 태그 · 공식 안내 | 루트 모듈 수 | 컴파일 `release` / compiler 플러그인 | 관리 포크 JAR | 그중 3종 리비전 일치 | 그중 ZIP 시각 단일값¹ |
|---|---:|---|---:|---:|---:|
| [v4.3.1-Final](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/README.md#maven) | 30 | 8 / 3.14.0 | 81 | 0 | 1 |
| [v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/README.md#maven) | 30 | 8 / 3.14.0 | 84 | 2 | 2 |
| [v5.1.0-Beta](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/README.md#빌드-및-설치) | 33 | 17 / 3.16.0 | 61 | 0 | 0 |
| [v5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/README.md#빌드-및-설치) | 33 | 17 / 3.16.0 | 99 | 6 | 6 |

¹ 두 오른쪽 열의 분모는 각각 관리 포크 JAR 수입니다. ZIP 중앙 디렉터리에서 디렉터리를 제외한 항목들의 시각이 모두 같은 경우는 고유 9개입니다. 이 중 `spring-core` 5.3.39 두 차수와 `reactor-core` 3.7.19-egov.2의 날짜는 1980-02-01입니다. ZIP 시각에는 시간대가 없으며 단일값도, 여러 값도 재현 성공·실패의 증명이 아닙니다. 네 루트 POM 모두 `project.build.outputTimestamp` 직접 선언이 없습니다. 외부 설정이나 포크 빌드의 시각 정책까지 알 수는 없습니다.

- **공개 소스와 원본 대조:** [POM](poms.csv) 334개, [기본 JAR](checksums.csv) 322개, [소스 JAR](../upstream/sources.csv) 322개를 각각 관측 SHA-256과 대조해 일치했습니다. 기본 JAR 322개 모두 `Implementation-Version`이 GAV의 버전과 같습니다. BOM 12개는 POM 전용입니다. SHA-256은 공급자 서명도, 소스에서 나온 바이너리라는 증명도 아닙니다.
- **소스와 빌드 프로젝트:** 소스 JAR 322개 중 루트에 `pom.xml`, Gradle의 `build`·`settings` 스크립트(`.gradle`·`.gradle.kts`), `mvnw`·`gradlew` 실행 파일(Windows 포함)이 있는 것은 0개입니다. Data·AI·Batch 13개에는 자기 좌표의 `META-INF/maven/…/pom.xml`이 있지만 루트 프로젝트와 구별합니다. 다른 위치나 별도 저장소까지 조사한 결과가 아닙니다.
- **리비전과 빌더:** 아래 Micrometer 계열 8개에서만 POM `nebula_Full_Change`와 기본·소스 JAR 매니페스트 `Full-Change`의 40자리 값이 모두 일치합니다. 이 8개에 `Built-By`도 있지만 존재 여부만 기록합니다. 나머지 314개에서 이 리비전 근거를 찾지 못했습니다. 같은 선언의 반복은 독립 검증이 아니며 해당 리비전의 저장소·작업 트리와 배포물 간 연결도 확인해야 합니다.

## 계열별로 더 필요한 입력

공통으로 **해당 GAV를 만든 공개 저장소와 정확한 수정 커밋 또는 전체 소스 트리의 해시**, 미커밋 변경 유무, 빌드 명령·프로필과 모듈 순서, 빌드 도구·플러그인·전이 의존성의 버전과 해시가 필요합니다. 실행환경의 두 Beta는 루트 버전이 모두 `5.1.0`이므로 [태그별 커밋과 POM 해시](releases.csv)를 사용합니다. 실행환경 자체를 비교하려면 포크 목록과 별도로 태그별 실행환경 배포 파일의 원본 해시도 필요합니다.

| 포크 계열 · 고유 JAR 수 | 공개 파일에 남은 단서 | 추가로 대조할 입력 |
|---|---|---|
| Spring Framework 67 | `Created-By`는 5.3.39 차수 순서대로 Oracle JDK 17.0.6, 17.0.13이며 6.2.19-egov.2는 17.0.6 | 4.3 대상 컴파일 옵션과 실제 컴파일러, 6.2의 `spring-core` 다중 릴리스용 JDK별 작업·패키징 설정 |
| Spring Security 76 · Integration 156 | 두 제품 모두 4.3의 1·2차는 17.0.6·17.0.13, 5.1의 1·2차는 17.0.13·17.0.20.1 표기 | 제품별 빌드 도구 버전, 대상 Java·컴파일 옵션, 함께 사용한 Framework 좌표와 각 BOM 생성 설정 |
| Spring Data 4 | Commons 두 차수와 MongoDB의 JAR 플러그인 3.2.2 / JDK 사양 1.8, JPA는 3.5.0 / 17 | 부모 `spring-data-parent:2.7.18`, `spring-data-mongodb-parent:3.4.18-egov.1`, `spring-data-jpa-parent:3.5.13-egov.2` 원본과 상위 설정, 실제 Maven·JDK 배포판 |
| Spring AI 5 · Batch 4 | JDK 사양 17, Maven JAR / Source 플러그인은 AI 3.3.0 / 3.3.0, Batch 3.5.0 / 3.4.0 | 멀티 모듈 루트 POM, 활성 프로필, AI 1.1.8-egov.1의 두 Beta별 선택 모듈과 Batch 5.2.6-egov.2 BOM 생성 절차 |
| Reactor Core 2 | 3.4.41-egov.2는 Temurin 1.8.0_422, 3.7.19-egov.2는 GraalVM Community 17.0.6 표기 | 계열별 빌드 도구와 대상 JDK, 3.7의 다중 릴리스별 입력·작업 순서 |
| Micrometer 6 · Tracing 2 | 아래 세 리비전, Gradle 버전, 컴파일 대상 `1.8`, UTC 빌드 시각 | 각 리비전의 공개 출처·변경 상태, Gradle 배포본 해시와 도구 체인, 시각·환경 속성을 매니페스트와 POM에 넣은 규칙 |

| `-egov.2` 버전 | JAR 수 | `Full-Change` | Gradle / `Build-Java-Version` |
|---|---:|---|---|
| Micrometer 1.9.17 | 2 | `8ce5d12994f6bf306bb78bccd5e6e7a734a314ff` | 8.4 / 20 |
| Micrometer 1.15.12 | 4 | `d2178193ab7d70dcdaa7f2759b48d8d5a7b1ace3` | 8.14.5 / 21 |
| Micrometer Tracing 1.5.12 | 2 | `9e1e4472d6aeb808bf66d635b2dbc0682549d82b` | 8.14.5 / 21 |

`Created-By`의 JDK나 플러그인 이름만으로 컴파일 대상이나 실제 빌드 환경을 단정할 수 없습니다. 바이트 일치를 판정하려면 생성 자원·문자 인코딩, 시간대·로캘, ZIP 정렬·시각·압축 설정과 서명 단계를 고정하고, 독립된 환경에서 다시 만든 **원본 형태 그대로의** SHA-256을 배포 파일과 비교해야 합니다. 정규화 후 일치나 [검증 프로젝트](../verification/README.md)의 성공으로 대체하지 않습니다.

## 오프라인에서 다시 대조하기

Python 3.12 이상으로 저장소 루트에서 실행합니다. [원본 준비 절차](provenance.md)의 `<tag>.xml` 네 개를 `build/release-poms/`에 둡니다(`--inputs`로 변경 가능). POM 334개와 두 종류 JAR 각 322개는 Maven 경로 그대로 아래 저장소에 둡니다. BOM은 이 Maven 캐시에서 읽습니다. 네트워크 연결, Maven 실행이나 압축 해제는 필요하지 않습니다.

```sh
python3 -m tools.reproducibility --repository build/phase3/maven --output build/phase3/reproducibility.csv
```

CSV 한 행은 **태그 × GAV**입니다. [좌표 목록](coordinates.csv)의 MongoDB 하나와 AI 두 개가 각각 두 태그에 걸쳐 있어 325행이고 콘솔 집계는 고유 322개입니다. `runtime_commit`·`root_*`는 실행환경 근거이며 나머지 빌드 속성은 관리 포크 근거입니다.

- `source_reference`는 공개 조회 기록입니다. `pom_check`·`source_check`·`jar_check`의 `match`는 해당 캐시 파일 해시 일치입니다. 기본 JAR은 크기도 대조합니다. `local-missing`은 로컬 누락이지 공개 소스 부재가 아닙니다. 불일치 파일의 메타데이터는 쓰지 않습니다.
- `source_root_build`와 `source_embedded_pom`은 위 파일명 기준입니다. `created_by`·`source_created_by`는 정해진 제품·버전 형식만 남기고 나머지는 `redacted`로 표시합니다. 개인명·계정·호스트·경로는 내보내지 않습니다. `zip_first`·`zip_last`는 기본 JAR의 가장 이른 시각과 늦은 시각이고 `build_date_utc`는 매니페스트의 별도 선언입니다. 빈칸은 해당 근거를 확인하지 못했다는 뜻입니다.
- `revision_check`는 세 값이 모두 같으면 `match`, 확인된 값끼리 다르면 `mismatch`, 나머지는 `insufficient`입니다. `rebuild`는 `not-run`입니다. 종료 `0`은 대조를 마쳤으나 재빌드 증거가 부족한 상태(`insufficient-evidence`)입니다. `1`은 CSV에서 입력 미검증(`input-unverified`) 또는 버전·리비전 충돌(`evidence-conflict`)을 확인해야 합니다. `2`는 인자·원본 XML·BOM·목록·출력 오류 등으로 새 보고서를 만들지 못한 경우입니다. 기존 관측 해시를 로컬 값으로 덮어쓰지 않습니다.
