# 센터 수정 모듈의 고지·소스·재배포 근거 요청안

**2026-12-29 KST · Phase 13-51 · 내부 검토용 · 미승인·미발송 · HOLD.** 12차 48번에서 선별한 Spring Data JPA 한 좌표만 묻습니다. 아래 표는 내부 대조용이지 발송 목록이나 첨부물이 아닙니다.

- [실행환경 기술 문의](supplier.md)는 실제 빌드 입력과 게시 이력, [#503](source-review.md)은 Spring 수정 이력·소스 위치와 README 제안, [#505](boot-review.md)는 Boot 지원 범위를 다룹니다. 여기서 묻는 소스 제공은 **재배포할 때 누구에게 무엇을 제공해야 하는지**입니다. [기존 센터 문의문](center-letter.md)이나 공개 이슈에 이 문안을 덧붙이지 않습니다.
- [공지](https://egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6)·[FAQ](https://www.egovframe.go.kr/home/sub.do?menuNo=68)와 문의 이력에서 같은 파일·질문이 해결됐거나 대기 중이면 제외합니다. 남은 질문이 없으면 중단합니다. 이 본문은 [공개 범위 검사](package.md) 대상이 아닙니다. 수신처 한 곳과 공개 범위·최종 문안의 해시를 정해 [별도 승인](approval.md)받기 전에는 전달하지 않습니다.

## Phase 14 · 57 · 2026-12-29 KST 권리 회신 대조

**JPA 권리 회신은 저장소 자료에서 확인되지 않았습니다.** [공개 이슈와 내부 문의 기록](supplier.md)만으로 비공개 회신 유무를 알 수 없습니다. #503·#505의 댓글 수는 권리 문의의 접수나 답변 여부를 나타내지 않습니다.

[14차 형태별 대조표](../upstream/permissions.md)의 `build/phase14/52/redistribution-review.csv`에서 JPA `3.5.13-egov.2`의 `binary`·`sources` 두 행 모두 `notice.txt:2.7 M2:conflict`입니다. 우선 검토 39개 좌표의 78행 모두 `source_mapping`·`licensing`·`redistribution`이 `absent`이고 `status=hold`입니다. 이 표에는 담당자 회신을 입력하지 않으므로 `absent`는 미회신이나 불허 판정이 아닙니다.

**다음 판단:** 문의는 발송하지 않습니다. 근거가 제공되면 JPA의 POM·기본 JAR·소스 JAR 해시를 먼저 맞추고, 고지 제목에 대한 설명과 수정분의 권리·재배포 조건을 구분합니다. 제목만 해명돼도 나머지 두 질문은 미확인입니다. 4.3.2·5.1.0-Beta-2와 `egov.3` 모두 **HOLD**입니다.

## 문의 본문

**수신: 표준프레임워크센터 실행환경 배포·라이선스 담당자님**

**제목: Spring Data JPA 3.5.13-egov.2의 고지 원문과 재배포 조건 확인 요청**

안녕하세요. `org.springframework.data:spring-data-jpa:3.5.13-egov.2`의 [기본 JAR](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2.jar)과 [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2-sources.jar)에서 루트 `notice.txt` 첫 행이 모두 `Spring Data JPA 2.7 M2 (2021.2.0)`입니다. 두 고지 원문의 SHA-256은 `fcd558a5cc07c4536c46bb383405ec5d8c9cfd71d6ddbc7e40230bb82ef1c069`입니다.

1. **고지 원문** — 이 제목은 어느 코드에 해당하나요? 소스와 바이너리 각각에 유지할 고지 원문과 센터 수정분 표시 위치를 부탁드립니다. 정정하셨다면 공지와 교체 전후 좌표·파일 해시·게시일도 알려 주세요.
2. **권리자와 적용 범위** — [모듈 POM](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2.pom)의 상위 [spring-data-parent 3.5.13](https://repo.maven.apache.org/maven2/org/springframework/data/build/spring-data-parent/3.5.13/spring-data-parent-3.5.13.pom)에 있는 Apache License 2.0 선언은 센터 수정분 어디까지 적용되나요? 원본과 수정분의 권리자, 별도 조건이 적용되는 구성 요소·버전과 근거 조항을 알려 주세요.
3. **재배포 조건** — 제3자에게 원본 그대로 전달할 때와 수정·재포장할 때를 나눠, 소스와 바이너리별로 필요한 라이선스 사본·귀속·변경 표시와 별도 허가 범위를 알려 주세요. `license.txt`의 소스 제공 조건이 적용된다면 대상 파일·수신자·제공 방식도 부탁드립니다. 해당 사항이 없다면 그 근거를 안내해 주세요.

어느 게시본에 대한 설명인지 확인할 수 있도록 게시일과 POM·기본 JAR·소스 JAR 각각의 SHA-256, 인용 가능한 공식 문서의 고정 주소를 부탁드립니다. 일부만 확인 가능하다면 고지부터 안내 부탁드립니다. 감사합니다.

## JPA 회신에서 확인할 것 · 내부용

12차 `license-evidence.csv`에서 [세 파일과 고지 원문 해시](../upstream/notice-audit.md) 및 [중간 부모와 공통 부모](../upstream/notices.md)를 각각 대조합니다. 같은 좌표라도 **JAR 전체 해시와 내부 문서 해시는 대체할 수 없습니다.**

| 질문 | 12차 관측 | 필요한 답변 |
| --- | --- | --- |
| 1 · 고지 | 양쪽 `notice.txt`가 바이트까지 같지만 제목은 배포 버전과 다릅니다. | 해당 제목을 유지할 대상과 이유 또는 대체 원문·적용 게시본. 제목만으로 실제 코드 버전을 추정하거나 임의로 고치지 않습니다. |
| 2 · 권리자 | 모듈과 `spring-data-jpa-parent:3.5.13-egov.2`에는 직접 선언이 없습니다. `source-headers.csv`에서 첫 주석에 조사 문구가 없는 파일은 36개이며 `org/springframework/data/jpa/mapping/package-info.java`는 그중 한 예입니다. | 수정분과 예외 파일별 권리자·조건의 근거. 부모 선언이나 예시 한 파일에 대한 설명을 36개 전체에 적용하지 않습니다. |
| 3 · 재배포 | 두 JAR의 `license.txt` SHA-256은 모두 `90aa4a23c24e6120e00ced9b3a8a3b15524c07ac522c03e92a755a709f93c1f7`입니다. | 원본·수정본 각각의 소스·바이너리별 의무와 예외를 기록합니다. 같은 문구가 있다고 특정 구성 요소가 포함됐거나 소스 제공 의무가 생겼다고 보지 않습니다. |

## 현행 계열에서 먼저 대조할 39개

[12차 35묶음](../upstream/permissions.md)은 **질문을 검토할 순서**입니다. `tag_check=replayed`인 행에서 `active_lines`로 현행을 고르고, `priority=reconcile`인 아래 네 묶음부터 봅니다. **발송 순서나 회신의 적용 범위가 아닙니다.** 번호는 아래 11차 선별표 기준입니다.

| `active_lines` | 고유 GAV | 먼저 확인할 차이 |
| --- | ---: | --- |
| `5.1.0-Beta-2` | 1 | 07 JPA의 양쪽 NOTICE 제목. 위 문안의 대상입니다. |
| `4.3.2` | 37 | 05 SFTP 1개와 09 나머지 36개의 **기본 JAR** 고지 연도. 05의 소스 사본은 별도 질문이지 추가 좌표가 아닙니다. |
| `4.3.2` | 1 | 08 Commons `.2`의 **소스** `ValueConverterRegistry.java` 첫 주석에 `https//`로 적힌 라이선스 주소의 정확한 원문과 적용 범위입니다. |

`active_lines`가 빈 이전 태그 전용 139개 중 `reconcile` 38개(06·10 및 08의 `.1`)는 현행과 분리합니다. 반대로 현행과 이전이 같은 원본을 관리하는 MongoDB·AI는 `.1`이어도 현행입니다. 계열이 같거나 같은 묶음에 속한다는 이유로 다른 GAV에 회신을 옮기지 않습니다.

## 내부 선별표 · 11차 25묶음

[원본 대조](../upstream/notice-audit.md)에서 고정한 **11차 `review-groups.csv`의 헤더 다음 순서**입니다. `01` 등은 이 표의 찾기 번호입니다. 새 [우선순위표](../upstream/permissions.md)의 행 번호로 바꾸지 않습니다. `members`의 고유 GAV별로 보며 `.1`·`.2`는 `-egov.1`·`-egov.2`입니다. 같은 문서도 적용 목록·예외가 명시된 파일에만 연결합니다.

**모든 행의 공통 질문:** 원저작자와 센터 수정분 권리자는 누구이며 어느 파일에 어떤 조건이 적용되나요? POM·소스·바이너리별로 원본 전달과 수정·재포장을 구분해 사본·귀속·변경 표시 위치, 별도 허가 범위와 근거 원문을 알려 주세요. 첫 주석의 Apache 문구는 적용 근거를 묻는 단서일 뿐입니다. 아래 **단서 없는 파일**은 첫 주석에 조사 대상 문구가 없었던 소스 파일입니다. 코드 전체에 근거가 없다는 뜻은 아닙니다.

| 번호 | 대상 · GAV 수 | 공통 질문에 더할 사항 |
| --- | --- | --- |
| 01 | Reactor 3.4.41·AI·Batch test·Security 5.8.16 중 crypto 외 · 45 | 소스와 기본 JAR 각각 주 LICENSE와 NOTICE는 별도 묶음 어디에 있나요? NOTICE 비대상이면 그 기준은 무엇인가요? |
| 02 | Batch 5.2.6 `.2` core·infrastructure·integration · 3 | 01과 같은 양쪽 사본·고지 위치와 단서 없는 파일의 조건은 무엇인가요? |
| 03 | Security crypto 5.8.16 `.1`·`.2` · 2 | 01과 같은 양쪽 위치 외에 `BCrypt.java`의 저작권·허가문을 소스와 바이너리 문서에서 각각 어떻게 유지하나요? |
| 04 | Data MongoDB 3.4.18 `.1` · 1 | 02의 질문에 더해 `spring-data-parent:2.7.18` 선언이 중간 부모를 거쳐 수정 파일에 적용되는 근거는 무엇인가요? |
| 05 · 06 | Integration SFTP 5.5.20 `.2` · `.1` 각 1 | [JSch 고지](../upstream/notice-audit.md)와 별도로 소스의 주 사본·NOTICE는 어디에 있나요? JSch 포함 파일·버전, 소스 조건·면책 유지와 바이너리 문서 재현·추천 제한, 단서 없는 파일의 조건과 09·10의 연도 변경도 각각 확인합니다. |
| 07 | Data JPA 3.5.13 `.2` · 1 | 위 문의 본문입니다. 부모 `3.5.13` 적용 범위와 단서 없는 파일의 조건도 구분합니다. |
| 08 | Data Commons 2.7.18 `.1`·`.2` · 2 | 양쪽 제목은 기본 버전만 가리킵니다. 수정 표시, 부모 `2.7.18` 적용 범위, 조건부 소스 제공 대상, `ValueConverterRegistry.java`가 가리키는 정확한 원문과 단서 없는 파일의 조건은 무엇인가요? |
| 09 · 10 | Integration 5.5.20 SFTP 외 `.2` · `.1` 각 36 | 소스의 주 사본·NOTICE와 단서 없는 파일의 조건은 어디에 있나요? 기본 JAR의 Pivotal 연도 `2009-2023`(공개판)과 `2009-2026`(센터판)이 다른 근거와 실제 구성 요소별 고지는 무엇인가요? |
| 11 · 12 | Integration 6.5.10 `.2` · `.1` 각 41 | 09·10과 같은 소스 근거 및 구성 요소별 고지를 묻되, 기본 JAR은 제목 버전만 다르므로 연도 변경은 묻지 않습니다. |
| 13 · 14 | Micrometer tracing 계열 1.5.12 `.2` · 2 / 1.9.17·1.15.12 `.2` · 6 | 소스의 주 사본·NOTICE 위치와 버전을 읽을 수 없는 기본 JAR 제목의 적용 판본은 무엇인가요? Netty 로깅·`StringUtils.isBlank`·`JsonUtf8Writer`·`org.springframework.lang` 중 실제 포함 부분과 귀속 표시는 무엇인가요? |
| 15 · 20 | Framework 5.3.39 `.1` · `.2` 각 3 (aspects·context-indexer·instrument) | 소스의 주 사본·NOTICE는 어디에 있나요? 기본 JAR의 ASM·CGLIB·Objenesis 문구 중 실제 포함 코드, 조건부 소스 제공·소스 고지 유지·바이너리 문서 재현·추천 제한의 적용 범위는 무엇인가요? |
| 16 · 21 | Framework 5.3.39 `.1` · `.2` 각 17 (위 세 모듈과 core·jcl 외) | 15·20의 질문과 단서 없는 파일의 조건을 확인합니다. |
| 17 · 22 | Framework 5.3.39 `.1` · `.2` 각 2 (core·jcl) | 16·21에 더해 ASM 주석의 저작권·면책문과 `Log.java`가 참조한 ASF NOTICE는 양쪽 어디에 유지하나요? |
| 18 | Framework 6.2.19 `.2` core·jcl 외 · 21 | 16·21의 질문에 JavaPoet 포함 여부와 해당 버전의 조건을 추가합니다. |
| 19 | Framework 6.2.19 `.2` core·jcl · 2 | 18과 같은 근거 외에 17·22의 ASM·ASF 질문과 `LocalVariablesSorter.java`의 별도 ASM 주석 적용 범위를 확인합니다. |
| 23 · 24 | Security 6.5.11 `.1`·`.2` crypto 외 34 · crypto 2 | LICENSE는 양쪽에서 일치합니다. 양쪽 NOTICE 제공 위치 또는 비대상 근거는 무엇인가요? 24만 03의 `BCrypt.java` 허가문을 추가로 확인합니다. |
| 25 | Reactor 3.7.19 `.2` · 1 | 양쪽 LICENSE가 같은 것과 별개로, NOTICE를 동봉하는 위치 또는 비대상 근거는 무엇인가요? |

`check-file-scope` 322개 전체 중 `request-file-terms`(단서 없는 파일의 조건) 224개, `identify-file-terms`(기타 단서) 12개입니다. 두 요청이 겹치는 8개는 08·17·19·22입니다. [소스 색인](../upstream/permissions.md)의 `example_entry`는 한 사례입니다. 같은 주석을 가진 나머지 파일이나 같은 이름의 클래스에 답을 일괄 적용하지 않습니다.

## 내부 회신 대조 기준

발행 주체·회신일·게시일·고정 주소·문서 원본 SHA-256과 인용 가능 범위를 비공개로 기록합니다. [POM](../artifacts/poms.csv)·[기본 JAR](../artifacts/checksums.csv)·[소스 JAR](../upstream/sources.csv)의 **GAV와 세 SHA-256**을 먼저 대조한 뒤, 질문별로 `파일 형태 / 원본 또는 수정본 / 대상 경로·원문 해시 / 답변 범위 / 남은 사항`을 구분합니다. 아래는 회신 자료의 분류이며 승인 값이 아닙니다.

| 받은 내용 | 분류와 처리 |
| --- | --- |
| 답변 없음, 일반 정책·링크만 있거나 발행 주체·적용 판본을 확인할 수 없음 | **미확인**. 공개·다운로드 가능을 허가로 보지 않습니다. |
| 세 해시 중 누락, 또는 소스만·바이너리만·한 버전만 설명 | **부분 회신**. 해시가 빠지면 세 파일을 연결하지 않습니다. 세 값이 맞더라도 설명한 형태·버전의 해당 질문만 기록합니다. |
| 해시가 하나라도 다름, 정정·철회 또는 설명과 원문이 상충 | **불일치**. 기존 원본을 보존하고 교체 전후 게시일·해시와 정정 근거를 분리합니다. 다른 게시본의 고지로 덮지 않습니다. |
| 세 해시 일치, 적용 코드와 형태별 고지 원문·조건 또는 해당 없음의 근거가 명시됨 | **근거 대조 가능**. 해당 질문만 담당자에게 넘깁니다. 별도 허가 필요·제한·불허가 명시된 범위는 계속 제외합니다. |

예를 들어 JPA 양쪽의 제목 근거만 받으면 부모 적용과 재배포 조건은 미확인입니다. SFTP 소스의 JSch 사본만 설명하면 주 라이선스 사본과 바이너리 문서 재현은 미확인입니다. **미발견은 위반 판정이 아니며 회신은 승인서가 아닙니다.** [기술 근거](supplier.md)를 `source_mapping`에, 권리·고지를 `licensing`에, 실제 후보 해시·수신처·용도와 조건 이행을 `redistribution`에 각각 연결해 [별도 검토](../upstream/permissions.md)합니다. 현재 세 항목 충족 **0/322 · HOLD**입니다.
