# 모듈별 라이선스·재배포 검토표

**322개 모두 담당자 검토 대상입니다.** 실제로 반입하거나 재배포할 파일을 `group,artifact,version`과 SHA-256으로 찾고 `follow_up`부터 확인합니다. `policy`는 확인 전 반입·재배포를 보류하는 이 저장소의 작업 기준입니다. 라이선스 위반이나 재배포 가능 여부를 판정한 결과가 아닙니다.

[Release evidence](../.github/workflows/evidence.yml)는 현황판에 쓰는 같은 귀속 고지 자료로 `rights.csv`를 만들어 비공개 산출물에 포함합니다. 센터 캐시를 다시 받지 않고 직접 생성하려면 아래 절차를 따릅니다.

## 오프라인 생성

[기존 검증 캐시](cache.md)가 있는 저장소 루트에서 실행합니다. [귀속 고지 조사](attribution.md)가 [POM](../artifacts/poms.csv)과 [바이너리](../artifacts/checksums.csv)·[소스](sources.csv) JAR을 원장과 대조한 결과를 그대로 사용합니다. 별도 CSV 입력이나 다운로드는 필요 없습니다.

```sh
python3 -m tools.rights --repository build/phase3/maven --output build/phase6/rights.csv
python3 -m unittest discover -s tests -p 'test_rights.py'
```

- [네 태그의 관리 좌표](../artifacts/coordinates.csv)에서 POM 전용 BOM 12개를 제외하고 고유 GAV마다 한 행을 씁니다. 관리 대상이지 제품에 포함된 전체 의존성 목록은 아닙니다.
- `*_url`과 `*_sha256` 중 POM·JAR의 주소와 해시는 원장 기준입니다. 캐시가 없어도 행을 남기므로 해시 열만 보고 파일 확인을 판단하지 않습니다. 해시 또는 POM 선언 불일치로 실행이 실패하면 기존 CSV를 이번 결과로 사용하지 마세요.
- 출력은 `build/phase6/` 아래의 UTF-8 CSV입니다. 원본, 캐시, 생성한 표를 외부에 전달하지 않습니다. 이 표는 라이선스 사본이나 NOTICE를 대체하지 않습니다.

## 2026-12-29 조사 결과 읽기

| 확인 항목 | 근거와 해석 |
| --- | --- |
| `pom_evidence` | 모듈 직접 선언 318개는 `pom_license`, `pom_license_url`에 원문을 보존합니다. [Spring Data 4개](notices.md#직접-라이선스-선언이-없는-spring-data-4건)는 두 칸을 비워 두고 `parent_chain`의 마지막 부모 선언을 `parent_license`에 표시합니다. 부모 POM을 다시 받거나 Maven 유효 모델을 계산하지 않습니다. |
| `binary_license`, `binary_notice` | 바이너리 322개 중 LICENSE 본문 271개, NOTICE 본문 234개를 확인했습니다. `binary_texts`에서 파일별 경로와 본문 해시를 대조합니다. |
| `sources_license`, `sources_notice` | 소스 322개 중 LICENSE 본문 42개, NOTICE 본문 3개를 확인했습니다. `sources_texts`에서 별도 구성 요소의 LICENSE만 발견한 경우를 구분합니다. |
| `component_hints`, `third_party_terms` | 명칭이나 조건 문구가 있는 좌표는 234개입니다. 이 중 8개는 명칭 단서만 있습니다. 두 칸이 모두 비어 있어도 제3자 코드가 없다는 뜻은 아닙니다. |
| `evidence_gaps`, `follow_up` | [본문 조사](notices.md)의 원래 표시와 한국어 확인 항목입니다. **미발견**은 읽은 JAR에서 대상 파일명을 찾지 못한 경우, **미확인**은 캐시 누락·읽기 실패 등으로 조사할 수 없는 경우입니다. 둘 다 의무 면제를 뜻하지 않습니다. |

## 35묶음별 근거와 남은 질문 · Phase 13-42

**현행 183개 중 우선 대조 39개 외에 144개가 더 있습니다.** 이전 태그 전용 139개는 따로 봅니다. [12차 검토표](permissions.md)의 `active_lines`와 `priority`를 교차한 결과입니다. 4.3.2·5.1.0-Beta-2와 `egov.3` 모두 **HOLD**입니다. 이 표는 12차 자료와 로컬 소스를 연결한 결과이지 새 회신이나 권리 심사가 아닙니다.

| 대상 | 12차 번호 | 묶음 / GAV | 주 LICENSE 확인 요청 (기본 / 소스) | 고지 요청 | 첫 주석 `no-clue` 파일 |
| --- | --- | ---: | ---: | ---: | ---: |
| 현행 `reconcile` | 01–04 | 4 / 39 | 0 / 37 | 38 | 338 |
| 현행 나머지 | 05–23 | 19 / 144 | 31 / 125 | 144 | 1,229 |
| 이전 태그만 | 24–35 | 12 / 139 | 20 / 120 | 138 | 1,000 |

사본과 고지는 `review_routes`의 `binary-copy`·`sources-copy`·`supplier-notice`에 해당하는 **중복 가능한 GAV 수**입니다. 현행 나머지는 적용 범위(`scope`) 56개, 사본(`copies`) 70개, 귀속(`attribution`) 18개입니다. 이전의 `reconcile` 38개는 현행 39개에 더하지 않습니다. MongoDB와 AI처럼 이전 태그에도 있는 GAV는 **현행에 한 번만** 넣습니다.

### 묶음에서 원문과 질문 찾기

번호는 `build/phase12/41/review-groups.csv`의 헤더 다음 순번입니다. **11차 번호**는 [기존 질문표](../contribution/rights-request.md)의 참조용입니다. 두 열에서 `/`는 같은 순서로 대응합니다. 이전판을 함께 적은 행에서 수와 파일 수는 **각 묶음별** 값입니다. 예를 들어 02와 25는 11차 08을 나눈 것으로, 좌표와 소스 해시는 다릅니다. `4`는 4.3.2, `B`는 5.1.0-Beta-2, `이전`은 `active_lines`가 빈 경우입니다.

| 12차 현행 / 이전 | 11차 | 대상 · GAV 수 | `no-clue` 파일 | 추가로 대조할 근거 |
| --- | --- | --- | ---: | --- |
| 4:01 / 이전:24 | 05 / 06 | Integration 5.5.20 SFTP · 1 | 9 | JSch 공통 사본과 별개인 소스 주 사본·고지, 기본 JAR의 연도 변경 근거 |
| 4:02 / 이전:25 | 08 / 08 | Data Commons 2.7.18 · 1 | 41 | 부모 선언의 수정분 적용 범위, `ValueConverterRegistry.java` 주소와 `Sink.java`의 근거를 구분 |
| 4:03 / 이전:26 | 09 / 10 | Integration 5.5.20 SFTP 외 · 36 | 252 | 기본 JAR 저작권 연도 차이와 소스의 사본·고지 위치 |
| B:04 | 07 | Data JPA 3.5.13 · 1 | 36 | [양쪽 고지 제목](notice-audit.md#jpa-한-좌표의-원본-식별값)과 부모 적용 범위 외에 아래 생성 표지의 입력 확인 |
| 4:05 / 이전:27 | 03 / 03 | Security Crypto 5.8.16 · 1 | 0 | 양쪽 주 사본·고지 위치와 `BCrypt.java` 허가문 유지 범위 |
| 4:06 | 04 | Data MongoDB 3.4.18 · 1 | 25 | 중간 부모를 거친 `2.7.18` 선언의 적용 파일과 양쪽 사본·고지 |
| 4:07 | 14 | Micrometer 1.9.17 · 2 | 0 | core·registry-statsd별 고지 대상 판본과 실제 포함한 수정 부분 |
| 4:08 / 이전:28 | 20 / 15 | Framework 5.3.39 aspects·context-indexer·instrument · 3 | 0 | ASM·CGLIB·Objenesis 표기와 실제 포함 버전, 소스 제공 조건의 대상 |
| 4:09 / 이전:29 | 21 / 16 | 같은 판의 나머지(core·jcl 제외) · 17 | 372 | 08·28과 같은 범위 및 아래 Kotlin 파일의 수정 근거 |
| 4:10 / 이전:30 | 22 / 17 | Framework 5.3.39 jcl · 1 | 2 | `Log.java`가 가리키는 ASF 고지 원본과 귀속 위치 |
| 4:11 / 이전:31 | 22 / 17 | Framework 5.3.39 core · 1 | 35 | ASM 별도 주석 32개 파일의 조건·면책과 바이너리 문서 위치 |
| B:12 | 13 | Micrometer tracing 1.5.12 · 2 | 0 | tracing과 bridge-brave의 고지 대상 판본·포함 코드 |
| B:13 | 14 | Micrometer 1.15.12 · 4 | 0 | 07과 구별해 Netty 로깅 등 명칭과 실제 귀속 대상 대조 |
| B:14 | 18 | Framework 6.2.19 core·jcl 외 · 21 | 380 | 08의 구성 요소 외에 JavaPoet 포함 여부·버전 및 Kotlin 수정 근거 |
| B:15 | 19 | Framework 6.2.19 jcl · 1 | 2 | 이 판의 ASF 고지 원본과 귀속 위치 |
| B:16 | 19 | Framework 6.2.19 core · 1 | 57 | ASM 주석 33개 파일과 아래 별도 CGLIB 경로 7개를 분리 |
| B:17 / 이전:32 | 24 / 24 | Security Crypto 6.5.11 · 1 | 0 | 양쪽 LICENSE 일치와 별개로 NOTICE 위치·비대상 근거 및 `BCrypt.java` 허가문 |
| 4:18 | 01 | Reactor 3.4.41·Security 5.8.16 crypto 외 · 20 | 0 | 양쪽 주 사본·고지 제공 위치를 제품별로 확인 |
| B:19 | 01 | AI 1.1.8 5개·Batch 5.2.6 test 1개 · 6 | 0 | AI와 테스트 모듈을 나눠 양쪽 사본·고지 위치 확인 |
| B:20 | 02 | Batch 5.2.6 core·infrastructure·integration · 3 | 67 | 양쪽 사본·고지 및 아래 integration 파일의 적용 근거 |
| B:21 / 이전:34 | 11 / 12 | Integration 6.5.10 · 41 | 289 | 공개 기본 JAR과 제목 버전만 다름. 연도 변경이 아닌 소스 사본·고지 확인 |
| B:22 / 이전:35 | 23 / 23 | Security 6.5.11 crypto 외 · 17 | 0 | 양쪽 LICENSE 일치와 별개로 NOTICE 위치·비대상 근거 |
| B:23 | 25 | Reactor 3.7.19 · 1 | 0 | 양쪽 NOTICE 위치·비대상 근거 |
| 이전:33 | 01 | Security 5.8.16 crypto 외 · 19 | 0 | 현행 18과 구분해 이전판 양쪽 주 사본·고지 확인 |

각 행에서 `members` → `license-evidence.csv`의 **GAV와 POM·기본·소스 JAR 세 SHA-256** → `binary_texts`·`sources_texts`의 경로와 원문 해시를 찾습니다. 질문은 표의 추가 사항뿐 아니라 `follow_up`·`review_routes`·`source_tasks`를 함께 봅니다. 별도 주석 단서 106건은 [파일별 대조](permissions.md#첫-주석에서-별도로-확인한-106개-파일)의 `file-review.csv`에서 확인합니다. 첫 주석 단서가 없던 파일 수가 0이어도 사본·권리 확인이 끝난 것은 아닙니다.

### 대표 파일만 보면 놓치는 40건

12차 `source-headers.csv`의 `no-clue` 대표 224건은 모두 `package-info.java`였습니다. 소스 JAR을 열어 **같은 분류의 모든 경로**를 대조하니 2,567건 중 `package-info.java`는 2,527건이고 다음 40건이 따로 있었습니다. 수는 고유 본문 수가 아니라 **GAV별 경로 수**입니다. 현행 우선 24건, 현행 나머지 12건, 이전 전용 4건입니다.

| 12차 번호 | 파일 수 | 관측한 단서와 남은 질문 |
| --- | ---: | --- |
| 04 | 18 | `Eql.g4`·`Hql.g4`·`Jpql.g4`별 6건에 `ANTLR 4.13.2` 생성 표지. 문법 원본·생성 입력과 결과물에 적용할 조건은 무엇인가요? 표지만으로 실제 빌드를 입증하지 않습니다. |
| 04 | 5 | `JpaQueryTransformerSupport.java`와 `AbstractAuditable`·`AbstractPersistable` 관련 `Q…`·`…_` 파일 4개. 파일명만으로 생성물로 분류하지 않고 각각의 출처를 묻습니다. |
| 02·25 | 2 | `Sink.java` 각 1건. Commons의 부모 선언이 이 파일과 수정분에 적용되는 근거는 무엇인가요? |
| 09·14·29 | 5 | `ResultActionsDsl.kt` 3건과 09·29의 `TransactionalOperatorExtensions.kt` 2건. 각 판의 Kotlin 원본과 수정 주체는 누구인가요? |
| 16 | 7 | `cglib/core` 직하 4건·`internal` 3건. 해당 경로의 원본 판본·변경 내용·조건을 ASM 주석과 별도로 요청합니다. |
| 20 | 1 | `StepExecutionRequestHandler.java`의 원본과 수정 표시 근거는 어디에 있나요? |
| 21·34 | 2 | `groovy/dsl/package-info.groovy` 각 1건. Java 패키지 설명 파일과 함께 적용 범위를 확인합니다. |

표의 18건과 Groovy 2건 외 20건은 파일 앞에서 조사 대상 주석을 찾지 못했습니다. `no-clue`는 **첫 주석에 조사한 라이선스 단서가 없었다**는 뜻입니다. 본문·다른 문서까지 근거가 없다거나, 패키지 설명 파일이나 생성물은 검토에서 제외해도 된다는 뜻이 아닙니다.

## 35묶음의 권리자·고지 질문 · Phase 14-53

**2026-12-29 · 322개 모두 보류입니다.** 위 35묶음의 번호를 유지하고 소스 JAR 322개를 다시 열었습니다. 첫 주석에 단서가 없거나 별도 조건을 확인할 파일은 **24묶음 228개 GAV의 2,673건**입니다. 나머지 **11묶음 94개 GAV**도 원판 권리자, 센터 수정 권한, 실제 배포물의 고지를 확인해야 합니다. 조사표에 없는 `egov.3`을 포함해 어느 계열의 배포도 승인하지 않습니다.

| 질문 대상 | 묶음 | GAV | 첫 주석 단서 없음 | 별도 조건 단서 | 파일별 질문 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 현행 우선 01–04 | 4 | 39 | 338 | 1 | 339 |
| 현행 나머지 05–23 | 19 | 144 | 1,229 | 69 | 1,298 |
| 이전 전용 24–35 | 12 | 139 | 1,000 | 36 | 1,036 |

### 누구에게 어떤 근거를 요청할까요?

1. **공급자·법무** — `group-evidence.csv`에서 `phase12_group`별 `ownership_question`을 봅니다. 원판 권리자, 센터가 실제 수정한 파일·커밋과 권한 근거, 추가로 붙은 조건을 구분합니다. `component_hints`는 포함 증명이 아닙니다. 가령 08·28은 파일 질문이 없어도 ASM·CGLIB·Objenesis 중 실제로 포함한 부분과 조건부 소스 제공 범위를 물어야 합니다.
2. **공급자·배포 담당자** — `notice_question`에서 기본에만 고지가 있는 20묶음, 양쪽 미발견 12묶음, 양쪽 본문이 같은 3묶음을 구분합니다. 01·03·24·26의 기본 JAR은 저작권 연도 변경 근거를, 21·34는 제목 버전의 차이를 확인합니다. 본문이 같은 02·25는 원본과 수정분별 귀속 범위가, 04는 양쪽 모두 **제목과 실제 버전**이 문제입니다. 고지가 없을 때는 원본 배포에 NOTICE가 있었는지부터 확인합니다.
3. **개발·배포 담당자** — 같은 번호의 `module-questions.csv`에서 **GAV·태그·세 SHA-256**으로 대상을 고정하고 `binary_actions`와 `sources_actions`를 **각각** 검토합니다. 예를 들어 18에서 Reactor의 회신을 Security에 적용하거나 19에서 AI와 Batch test를 합쳐 답하지 않습니다. 파일별 근거는 `source-questions.csv`의 GAV·`sources_sha256` → `source_entry`·`file_sha256`으로 찾습니다. 106개 별도 단서는 `header_sha256`도 대조합니다. `request`는 질문 분류이고 `source_question`은 담당자에게 물어볼 내용입니다.

### 부모 선언이 있는 4건

[Maven의 상속 규칙](https://maven.apache.org/pom.html#Inheritance)에 `licenses`가 포함되지만 [프로젝트의 선언](https://maven.apache.org/pom.html#Licenses)은 의존성 전체의 조건 목록이 아닙니다. 직접 선언 31묶음(318개)과 구별해 아래 네 자식 POM에서 첫 선언까지 참조 6개를 다시 대조했습니다. 모두 `declared_spdx=NOASSERTION`, `parent_spdx=Apache-2.0`입니다. `parent_chain`은 자식과 가까운 순의 `GAV@SHA-256`입니다. **참조·이름·공식 주소 일치는 Maven 유효 모델 계산이나 센터 수정분의 권리 입증이 아닙니다.**

| 번호 | 자식 → 중간 부모 → 첫 선언 | 별도로 받을 근거 |
| --- | --- | --- |
| 02·25 | Commons `2.7.18-egov.2`·`2.7.18-egov.1` → `spring-data-parent:2.7.18` | 두 판 각각의 `Sink.java` 원본·수정 권한과 `ValueConverterRegistry.java`의 `https//` 표기 근거. 주소를 임의 정정하지 않음 |
| 04 | JPA → `spring-data-jpa-parent:3.5.13-egov.2` → `spring-data-parent:3.5.13` | 부모 선언과 문법·생성기·수정분의 관계, `2.7 M2`가 아닌 해당 판의 고지 원문 |
| 06 | MongoDB → `spring-data-mongodb-parent:3.4.18-egov.1` → `spring-data-parent:2.7.18` | 부모 판본과 다른 모듈에 적용되는 파일 범위, 양쪽 주 사본과 고지 위치·비대상 근거 |

### 첫 주석 밖에서 새로 확인한 단서

`no-clue` 2,567건에 한해 파일 전체에서 `* @author …` 형태의 줄과 단독 `@Generated("…")` 형태의 줄을 찾았습니다. **이름을 권리자로 기록하지 않으며**, 한 파일에 여러 줄이 있어도 표지별로 한 번 셉니다. 문자열·주석 문맥을 해석한 결과가 아니며 다른 표기까지 배제하지 않습니다. `other-clues` 106건의 `author_tag`는 `not-checked`입니다.

- `author_tag=present` **78건**은 Java 패키지 설명 51건, ANTLR 표지 18건, Kotlin 5건과 `Sink.java` 2건·`JpaQueryTransformerSupport.java` 1건·`StepExecutionRequestHandler.java` 1건입니다. 표기한 사람과 실제 권리자의 관계, 변경 주체와 변경 표시 위치를 요청합니다. 16의 CGLIB 경로 7건은 이 표지가 없으며 ASM 조건을 그대로 대입하지 않습니다.
- 04의 `generator_hint` **4건**은 `QAbstractAuditable.java`·`QAbstractPersistable.java`의 `com.querydsl.codegen.DefaultSupertypeSerializer`, `AbstractAuditable_.java`·`AbstractPersistable_.java`의 `org.hibernate.processor.HibernateProcessor`입니다. 파일명이 아니라 **표기**가 근거입니다. 입력 모델과 도구 판본·생성 명령, 생성 부분과 수동 수정 부분의 조건·고지를 나눠 요청합니다.
- 04의 별도 18건은 맨 앞의 `grammar_hint`·`antlr_version_hint`로 찾습니다. [ANTLR 4.13.2의 원문](https://github.com/antlr/antlr4/blob/4.13.2/LICENSE.txt)은 해당 코드 재배포 시 소스의 저작권·조건·면책 유지, 바이너리 동봉 자료의 재현, 사전 서면 허가 없는 추천·홍보 제한을 명시합니다. **표지만으로 생성 결과에 이 조건을 적용하지 않습니다.** 문법 저작자·입력 해시와 실제 포함한 도구 코드가 있는지부터 확인합니다.

## 우선 대상 밖의 미해결 회신 · Phase 15-53

**우선 39개를 빼면 31묶음 283개가 남습니다.** [우선 검토표](permissions.md)의 GAV·태그·POM과 두 JAR의 SHA-256을 12차 조사표에 연결하고, 현행 `reconcile` 네 묶음의 구성원과 정확히 같은지 확인했습니다. `reply-counts.csv`에서 처음 세 행만 서로 겹치지 않습니다. `outside-priority`와 `all`은 소계와 합계입니다.

| 대상 | 묶음 | GAV | 부모 선언 | 소스 대응 회신 미확정 | 라이선스 회신 미확정 | 재배포 회신 미확정 | 미해결 GAV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 현행 우선 | 4 | 39 | 2 | 39 | 39 | 39 | 39 |
| 현행 나머지 | 19 | 144 | 1 | 144 | 144 | 144 | 144 |
| 이전 전용 | 12 | 139 | 1 | 139 | 139 | 139 | 139 |
| 우선 제외 소계 | 31 | 283 | 2 | 283 | 283 | 283 | 283 |
| 전체 | 35 | 322 | 4 | 322 | 322 | 322 | 322 |

`module-questions.csv`의 `assessment_sha256`으로 권리 관문과 연결합니다. 별도 담당자 기록을 입력하지 않아 `source_mapping`·`licensing`·`redistribution` 모두 `absent`입니다. 이는 제출된 자료에서 근거를 찾지 못했다는 뜻이며 비공개 회신의 존재 여부는 모릅니다. **세 판단 중 하나라도 미확정이면 `unresolved`에 GAV당 한 번** 셉니다. 태그가 여럿이거나 기본·소스 JAR 양쪽에 질문이 있어도 더하지 않습니다. 파일별 질문 2,673건과도 합산하지 않습니다.

부모 선언 4건 모두 원문 대조 완료(`parent_unverified` 0개), 로컬 파일 대응 322개 모두 일치(`pair_unmatched` 0개)입니다. 이 결과로 공급자의 소스 개정판이나 수정 권한이 입증되지 않습니다. 부모 원문이 없거나 대조에 실패한 좌표, `pair`가 `match`가 아닌 좌표도 미해결에 포함하고 **종료 2로 표 발행을 중단**합니다. 같은 좌표에서 두 문제가 겹쳐도 미해결 합계는 늘리지 않습니다.

### 오프라인 재대조

[12차 조사](permissions.md)의 `build/phase12/41` 보관표, 우선 검토표와 원장에 맞는 POM·기본 JAR·소스 JAR 및 부모 POM 캐시가 필요합니다. 매번 **`build/phase15/53/run-…`** 아래에 표 네 개를 쓰며 기존 조사표는 덮어쓰지 않습니다.

```sh
mise exec python@3.12.16 -- python -B -m tools.license_groups --repository build/phase3/maven \
  --parent-repository build/phase7/maven43 --parent-repository build/phase7/maven51 \
  --priority-review build/phase14/52/priority-review.csv
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_license_groups.py'
```

`source-questions.csv`에서 `finding=no-clue`이고 `kind`가 `package-info.java`가 아닌 항목이 위 40건입니다. `cohort=priority`는 **현행** 우선 39개만 가리킵니다. `historical`은 `priority=reconcile`이어도 이전 전용입니다. 기본 JAR·고지 본문·공개판 대조와 태그는 12차 보관표의 근거입니다. `disposition=hold`는 미확인 질문표의 상태이지 [독립된 결정 기록](permissions.md)이 아닙니다.

종료 0은 대조 완료일 뿐입니다. 12차 `review-groups.csv`·`license-evidence.csv` 판본, 우선 대상 누락·중복·교체, 원장·캐시 또는 분류 불일치 등으로 실패하면(종료 2) 이전 결과를 쓰지 않습니다. 새로 만든 묶음에 이 번호를 붙이거나 같은 경로·해시가 있다는 이유로 다른 GAV의 회신을 옮기지 않습니다.

## 재배포 전에 확인할 조건

1. `license_url`은 **대조할 원문**입니다. 직접 선언의 이름·주소 또는 확인한 부모 선언이 Apache 2.0에 해당할 때만 [Apache License 2.0 제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution)를 연결합니다. `redistribution`에 따라 사본 제공, 수정한 각 파일의 명확한 변경 표시, 파생 소스의 관련 고지 유지, 원본에 NOTICE가 있는 경우 파생물의 읽을 수 있는 귀속 고지 제공 위치를 대조합니다. 원본에 있던 NOTICE가 JAR에서 빠졌는지도 공급자에게 확인합니다.
2. **제목과 실제 버전을 비교합니다.** Spring Data JPA `3.5.13-egov.2`의 [바이너리][jpa]와 [소스][jpa-src]에는 모두 NOTICE가 있지만 제목은 `Spring Data JPA 2.7 M2`를 가리킵니다. 담당자가 임의로 고치지 말고 해당 버전의 원문을 요청합니다.
3. **제3자 조건은 해당 코드가 실제 들어 있는지부터 확인합니다.** [Integration SFTP][sftp]의 `JSCH_LICENSE.txt`는 주 라이선스 사본과 다릅니다. JSch 버전과 함께 소스의 저작권·조건·면책 유지, 바이너리 동봉 자료의 문구 재현, 추천·홍보 제한을 대조합니다. [Spring Core][core]의 `META-INF/license.txt`에 있는 EPL 등 소스 제공 문구만으로 특정 라이선스 적용을 단정하지 않습니다. [Micrometer Core][meter]의 `META-INF/NOTICE`에 나온 수정 부분도 원저작자와 귀속 고지를 별도로 대조합니다.
4. **확인 결과는 실제 배포 후보에 연결합니다.** 공급자와 자체 수정분의 권리·변경 파일, 제3자별 원문·버전, 최종 묶음의 고지 위치와 잔여 의문을 [검토 기록](attribution.md#실제-배포본에-붙일-자료)에 남기고 법무·배포 담당자에게 확인합니다. 생성된 행을 승인 기록으로 쓰지 않습니다.

[jpa]: https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2.jar
[jpa-src]: https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2-sources.jar
[sftp]: https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-sftp/5.5.20-egov.1/spring-integration-sftp-5.5.20-egov.1.jar
[core]: https://maven.egovframe.go.kr/maven/org/springframework/spring-core/5.3.39-egov.1/spring-core-5.3.39-egov.1.jar
[meter]: https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2.jar
