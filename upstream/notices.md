# 소스·바이너리 JAR의 고지 본문 대조

2026-12-29 기준 [소스](sources.csv)와 [바이너리](../artifacts/checksums.csv)의 SHA-256을 확인한 322쌍을 조사했습니다. POM 전용 BOM 12개는 제외했습니다. **고지 문구와 상위 POM은 검토 근거이지 센터 수정분의 권리나 재배포 허가를 증명하지 않습니다.**

| 구분 | LICENSE 있음 / 없음 | NOTICE 있음 / 없음 | 확인 불가 | 읽은 본문 수 |
| --- | ---: | ---: | ---: | ---: |
| 바이너리 JAR 322개 | 271 / 51 | 234 / 88 | 0 | 507 |
| 소스 JAR 322개 | 42 / 280 | 3 / 319 | 0 | 45 |

- 있음·없음은 종류별 JAR 수입니다. 본문 552개는 원본 바이트 SHA-256 기준 20종입니다. LICENSE 계열 315개 중 311개에는 Apache License 2.0 문구와 사본 제공·변경 표시·소스 고지 유지·NOTICE 귀속 표시 문구가 함께 있습니다. NOTICE 237개에도 Apache License 2.0 문구가 있지만 라이선스 전문과 구별합니다.
- `spring-integration-sftp`의 `5.5.20-egov.1`·`5.5.20-egov.2` 양쪽 JAR에 `JSCH_LICENSE.txt`가 있습니다. 기존 [소스 파일명 조사](README.md)보다 소스 2개를 더 찾은 이유입니다. 이 네 본문에는 소스·바이너리별 고지 조건과 추천·홍보 제한이 있으나 이름만으로 특정 라이선스 번호를 부여하지 않았습니다. 바이너리에는 이 두 좌표에서 각각 주 라이선스와 별도 본문이 함께 있습니다.
- Apache 문구가 있는 LICENSE 67개에도 별도 소스·바이너리 조건과 추천 제한이 있습니다. Apache 표시 하나로 포함된 모든 구성 요소를 처리하지 마세요. LICENSE 73개에 나타난 EPL 등 소스 제공 관련 조건문은 해당 구성 요소가 실제로 들어 있다는 판정이 아닙니다.

## 직접 라이선스 선언이 없는 Spring Data 4건

[센터 모듈 POM](../artifacts/poms.csv)의 `org.springframework.data` 네 행에서 `project/licenses`와 `parent`를 구분했습니다. 아래 링크는 실제로 참조한 공개 부모 POM과, 센터판이 아닌 동일 기본 버전의 Spring 공식 태그입니다.

| 모듈과 센터 버전 | POM의 부모 → 라이선스 직접 선언 위치 | 공식 태그의 원문 | 센터 JAR 두 종류 각각 |
| --- | --- | --- | --- |
| spring-data-commons 2.7.18-egov.1 | [spring-data-parent 2.7.18][p27] | [Commons 2.7.18][commons] | license.txt·notice.txt |
| spring-data-commons 2.7.18-egov.2 | [spring-data-parent 2.7.18][p27] | [Commons 2.7.18][commons] | license.txt·notice.txt |
| spring-data-jpa 3.5.13-egov.2 | [spring-data-jpa-parent 3.5.13-egov.2][jp] → [spring-data-parent 3.5.13][p35] | [JPA 3.5.13][jpa] | license.txt·notice.txt |
| spring-data-mongodb 3.4.18-egov.1 | [spring-data-mongodb-parent 3.4.18-egov.1][mp] → [spring-data-parent 2.7.18][p27] | [MongoDB 3.4.18][mongo] | 두 종류 모두 고지 파일 미발견 |

센터의 JPA·MongoDB 중간 부모에는 직접 선언이 없습니다. `org.springframework.data.build:spring-data-parent` 두 버전의 `licenses/license/name`은 모두 `Apache License, Version 2.0`이고 공식 태그 3개의 LICENSE 제목과 버전도 일치합니다. 따라서 직접 선언 누락과 부모의 선언을 구분해 기록하며 [원장](../artifacts/poms.csv)의 빈칸을 추정값으로 채우지 않습니다. Maven 유효 모델 계산이나 센터와 업스트림 소스의 동일성 검증은 아닙니다. 특히 MongoDB는 센터 원본과 고지 제공 위치, 수정 표시를 공급자에게 확인한 뒤 반입 여부를 검토하세요.

추가로 조회한 공개 부모 POM의 SHA-256입니다. 로컬 JAR 조사 명령은 이 주소에 접속하지 않습니다.

| 부모 | SHA-256 |
| --- | --- |
| [JPA 센터 부모][jp] | `c4bb6e2f010f1153e94220f335e32a4d238de7f09eabea1a5647a50976c60bcb` |
| [MongoDB 센터 부모][mp] | `be5363accb44389c0257954b1f472bc581f024ee6984e0dbaf6c013c9a8779f7` |
| [공통 2.7.18][p27] | `8781a0260a7f2d0c8397d1e4f0cfb9306e3e9f1028487372df1e44e5663c93bc` |
| [공통 3.5.13][p35] | `b619ae7307fa3addc8507e07b4f744c18763295b7ce912d874968c06af77348a` |

[jp]: https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa-parent/3.5.13-egov.2/spring-data-jpa-parent-3.5.13-egov.2.pom
[mp]: https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-mongodb-parent/3.4.18-egov.1/spring-data-mongodb-parent-3.4.18-egov.1.pom
[p27]: https://repo.maven.apache.org/maven2/org/springframework/data/build/spring-data-parent/2.7.18/spring-data-parent-2.7.18.pom
[p35]: https://repo.maven.apache.org/maven2/org/springframework/data/build/spring-data-parent/3.5.13/spring-data-parent-3.5.13.pom
[commons]: https://github.com/spring-projects/spring-data-commons/blob/2.7.18/LICENSE.txt
[jpa]: https://github.com/spring-projects/spring-data-jpa/blob/3.5.13/LICENSE.txt
[mongo]: https://github.com/spring-projects/spring-data-mongodb/blob/3.4.18/LICENSE.txt

## 오프라인 재현과 판독

```sh
python3 -m tools.notices --repository build/phase3/maven --output build/phase3/notices.csv
python3 -m unittest discover -s tests -p 'test_notices.py'
```

- `group,artifact,version,jar,kind,entry`별 한 행입니다. `binary`와 `sources`를 나누고 `license`·`notice`별로 해당 파일이 없을 때도 한 행을 남깁니다. 위 자료는 헤더 제외 1,290행입니다. `jar_sha256`은 원장 기준값이며 불일치 시 출력을 중단합니다. `text_sha256`은 줄바꿈·BOM을 바꾸기 전 개별 본문 바이트의 해시입니다.
- `present`는 비어 있지 않은 UTF-8 본문, `absent`는 읽을 수 있는 JAR에서 해당 파일명을 찾지 못한 경우입니다. 캐시 누락, 손상, 지원하지 않는 형식, 빈 본문 등은 `unknown`입니다. 파일이 없어도 소스 헤더·별도 문서에 조건이 있을 수 있습니다.
- JAR당 32 MiB, 고지 후보 최대 16개, 본문당 256 KiB로 제한합니다. 저장 또는 Deflate 방식의 LICENSE·LICENCE·COPYING 및 NOTICE·COPYRIGHT(대소문자 무관, 영숫자 접두사와 `-` 또는 `_`, `.txt`·`.md` 허용)만 메모리에서 읽습니다. 기존 파일명 조사에서 인식하던 다른 접미사는 열지 않고 `unknown`으로 둡니다. 소스·클래스·중첩 JAR을 추출하거나 실행하지 않습니다.
- `identifier`는 Apache License 2.0 문구만 `Apache-2.0`으로 정규화하며 나머지는 `unidentified`입니다. `copyright_lines`는 Copyright 또는 © 뒤 연도가 보이는 행 수로, 권리자 수가 아닙니다. `review`는 영어 문구의 단서이며 누락이 의무 면제를 뜻하지 않습니다.

## 재배포 전 담당자 확인

1. [Apache 2.0 제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution)에 따라 라이선스 사본 제공(`license-copy`), 변경 파일의 명확한 표시(`mark-changes`), 파생 소스의 관련 저작권·특허·상표·귀속 고지 유지(`retain-source-notices`), 원본에 NOTICE가 있는 경우 관련 귀속 고지의 읽을 수 있는 사본 제공 위치(`notice-attribution`)를 대조합니다.
2. 실제 포함한 하위 구성 요소(`components`)별로 소스에 보존할 저작권·조건·면책 문구(`retain-source-terms`), 바이너리 동봉 자료에 재현할 문구(`reproduce-binary-terms`), 추천·홍보 제한(`no-endorsement`), 별도 소스·수정분 제공 조건(`conditional-source`)을 원문과 대조합니다.
3. 누락·미식별·불일치 항목은 공급자에게 해당 버전의 원문과 변경 이력을 요청합니다. 실제 배포 구성, 제3자 권리, 변경·재배포 조건을 법무·배포 담당자가 확인할 때까지 반입과 배포를 보류합니다. 이 CSV는 라이선스 사본이나 NOTICE를 대체하지 않습니다.
