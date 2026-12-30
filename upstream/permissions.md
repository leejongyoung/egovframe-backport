# 파일별 소스 대응·라이선스·재배포 검토 관문

**2026-12-29 기준: 별도 검토 근거를 제공하지 않으면 322건 모두 보류입니다.** [네 태그의 관리 좌표](../artifacts/coordinates.csv) 중 POM 전용 BOM 12개는 제외합니다. 센터에서 내려받을 수 있다는 사실이나 [라이선스 조사 결과](rights.md)는 수정분의 출처 증명도, 외부 재배포에 대한 담당자 결정도 아닙니다.

2026-12-29에 상대·절대 경로로 같은 전용 캐시를 대조했다. 322개 좌표 모두 POM·기본 JAR·소스 JAR의 원장 검사가 일치했고, 라이선스 선언 근거는 모듈 직접 선언 318개와 부모 근거 4개였다. **재배포 승인 0개, 보류 322개**다. 소스 대응·라이선스·재배포의 별도 담당자 기록이 없었고 엄격 모드는 종료 코드 1이었다. 파일 일치는 수정 커밋이나 빌드 절차의 입증이 아니다.

## 오프라인 대조

저장소 루트에서 Python 3.12와 [기존 캐시](cache.md)를 사용합니다. 첫 명령은 보류 사유를 수집하고 두 번째는 한 건이라도 보류면 실패합니다. 검토 기록을 지정하지 않은 아래 두 번째 명령의 정상적인 결과는 **종료 코드 1**입니다.

```sh
python3 -m tools.rights_gate --repository build/phase3/maven --output build/phase7/rights-gate.csv
python3 -m tools.rights_gate --repository build/phase3/maven --output build/phase7/rights-gate.csv --require-approved
python3 -m unittest discover -s tests -p 'test_rights_gate.py'
```

- `0`: 조사 완료. 기본 모드의 성공은 승인과 무관합니다. `--require-approved`에서는 전체 행이 `approved`일 때만 성공합니다.
- `1`: 엄격 모드에서 `hold`가 있어 중단합니다. CSV의 `blockers`를 `;`로 나누어 확인합니다. 일부 좌표만 검토했더라도 나머지를 제외하지 않습니다.
- `2`: 입력·원장·해시 대조 또는 출력 오류입니다. 이전 CSV가 남아 있어도 사용하지 마세요. 출력은 캐시·검토 입력과 분리된 `build/phase7/` 아래 CSV만 지정합니다.

[센터 Maven](https://maven.egovframe.go.kr/maven/)에 접속하지 않고 [POM](../artifacts/poms.csv)·[기본 JAR](../artifacts/checksums.csv)·[소스 JAR](sources.csv)의 원장과 캐시를 [소스 대응표](pairing.md)와 [귀속 고지 조사](attribution.md) 방식으로 다시 대조합니다. 출력의 세 SHA-256은 **원장값**입니다. `pair`가 `match`가 아니거나 실제 해시 확인 실패, 라이선스 선언 미확정, 고지 읽기 실패가 있으면 검토 기록으로 덮어쓸 수 없습니다. 현재 자동 대조 가능한 선언은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) 직접 선언과 확인한 부모 근거에 한정합니다.

## SPDX 선언과 LICENSE·NOTICE 근거 분리

```sh
mkdir -p build/phase15/54
out=$(mktemp -d build/phase15/54/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.license_evidence --repository build/phase3/maven \
  --parent-repository build/phase7/maven43 --parent-repository build/phase7/maven51 \
  --release-poms build/release-poms --central build/phase9/15/central \
  --output "$out/license-evidence.csv" --text-index "$out/license-texts.csv" \
  --source-index "$out/source-headers.csv" --review-groups "$out/review-groups.csv" \
  --file-review "$out/file-review.csv" --priority-review "$out/priority-review.csv" \
  --redistribution-review "$out/redistribution-review.csv"
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_license_evidence.py'
```

`license-evidence.csv`는 [귀속 고지 조사](attribution.md)의 좌표·파일 해시·본문 경로·본문 해시를 유지합니다. `tags`는 이 버전을 관리하는 태그의 목록입니다. 태그별 325건 중 세 좌표가 두 태그에 속하므로 **고유 GAV 322행**으로 검토합니다. `-egov.1`과 `-egov.2`는 합치지 않습니다. 검토표와 연결할 때는 GAV와 세 파일의 SHA-256을 모두 대조하세요. 2026-12-29에 위 명령으로 대조한 결과는 다음과 같습니다.

- `declared_spdx`: 모듈 POM의 이름과 공식 주소가 함께 맞는 318개만 [Apache-2.0](https://spdx.org/licenses/Apache-2.0.html)입니다. [부모만 확인한 4개](notices.md#직접-라이선스-선언이-없는-spring-data-4건)는 `parent_spdx`에만 표시합니다. `NOASSERTION`은 해당 열에서 식별자를 확정하지 않았다는 뜻입니다. 복수 선언이나 이름·주소 불일치, 미확인 선언을 JAR 문구로 보충하지 않습니다.
- `binary_apache_text`·`sources_apache_text`: LICENSE 계열 본문 하나에 Apache 2.0과 [제4조 관련 네 문구](notices.md)가 함께 있는 `phrases`는 각각 271개·40개입니다. 전문 일치를 뜻하지 않습니다. `absent`는 후보 미발견(51개·280개), `unknown`은 조사 불가(각 0개)입니다. 소스 2개의 `insufficient`는 `JSCH_LICENSE.txt`만 있어 주 라이선스 사본을 별도로 확인해야 합니다. NOTICE의 Apache 표기는 세지 않습니다.
- `review_reasons`의 `evidence-gaps` 320개는 `evidence_gaps`에서 파일별 미발견·미식별·제목 불일치 등을 확인합니다. 나머지 2개도 부모 적용 범위와 제3자 조건 확인이 필요합니다. `third-party-clues`는 내장 코드나 조건의 단서이지 해당 라이선스의 확정이 아닙니다. `follow_up`에 따라 **322개 모두 수동 검토**합니다.

### 같은 본문을 한 번 읽고 적용 대상은 따로 확인하기

`--text-index`를 지정하면 검토표와 같은 디렉터리에 별도 CSV를 만듭니다. [본문 조사 기준](notices.md)에 따라 읽은 **552건**(기본 JAR의 LICENSE 273건·NOTICE 234건, 소스 JAR의 LICENSE 42건·NOTICE 3건)을 원본 바이트의 `text_sha256`으로 묶으면 **20종**입니다. LICENSE 9종, NOTICE 11종입니다. 파일명이나 `identifier`가 같아도 해시가 다르면 합치지 않습니다. `unknown`은 해시가 남아 있어도 읽은 본문으로 세지 않습니다.

1. `license-texts.csv`의 `example_gav`와 `example_jar`(`binary` 또는 `sources`)로 검토표의 JAR을 찾고 `example_jar_sha256`을 대조합니다. `example_entry`의 원본 바이트가 `text_sha256`과 일치하는지 확인합니다. 이번 조사에서 20종의 대표 경로와 두 해시를 모두 로컬 JAR에서 다시 확인했습니다.
2. 같은 `text_sha256`을 검토표의 `binary_texts`·`sources_texts`에서 검색합니다. 각 항목은 `종류:경로:본문 SHA-256:문구 식별자`입니다. `modules`는 해당 본문을 찾은 고유 GAV 수, `occurrences`는 두 JAR의 경로별 출현 횟수입니다. 색인의 `binary_license` 등 네 열은 **횟수**이며 검토표에서는 **발견 상태**입니다.
3. 예를 들어 `JSCH_LICENSE.txt`는 1종이지만 두 버전 양쪽 JAR에서 총 4회 나옵니다. 같은 본문이라도 적용되는 코드·버전·수정분과 배포 경로는 좌표별로 확인합니다. 대표 한 건의 검토 결과를 다른 좌표의 승인으로 복사하지 않습니다.

### 소스 파일 첫 주석과 사본 제공은 별개

`--source-index` 또는 `--review-groups`를 지정하면 소스 JAR의 원장 SHA-256을 다시 확인하고 `.java`·`.kt`·`.aj`·`.groovy` 파일의 첫 주석을 조사합니다. **322개 모두** 적어도 한 파일에서 Apache 관련 문구를 찾았지만, 이 중 **280개**는 소스 JAR의 LICENSE 계열 파일이 없고 **2개**는 JSch 사본만 있습니다. 첫 주석을 근거로 누락을 해제하거나 POM 선언·파일별 권리를 확정하지 않습니다.

| `finding` | 파일 수 | 해당 GAV 수 | 서로 다른 주석 수 | 검토 요청 |
| --- | ---: | ---: | ---: | --- |
| `apache-phrases` | 32,253 | 322 | 278 | Apache 2.0 적용 문구와 공식 URL이 함께 있는 파일의 수정분 적용 범위 확인 |
| `other-clues` | 106 | 12 | 5 | 라이선스·저작권·재배포·허가 단서의 조건과 적용 파일 식별 |
| `no-clue` | 2,567 | 224 | 집계 제외 | 첫 주석이 없거나 조사한 단서가 없는 파일의 별도 근거 요청 |

- 총 **34,926개 파일**, 단서가 있는 첫 주석 **283종**입니다. 같은 GAV에서 여러 유형이 나올 수 있습니다. 조사한 파일에 `apache-phrases`만 나온 GAV는 94개, `no-clue`도 나온 경우 216개, `other-clues`도 나온 경우 4개, 세 유형 모두 나온 경우 8개입니다.
- `source-headers.csv`는 GAV·`finding`·`header_sha256`별로 `files`를 셉니다. 소스 JAR의 `sources_sha256`과 `example_entry`의 전체 파일 해시 `example_file_sha256`을 먼저 대조합니다. `header_sha256`은 UTF-8 BOM과 앞 공백을 제외하고 첫 `/* … */` 또는 연속된 `//` 주석의 구분자를 포함한 원본 바이트 기준입니다. 내부 개행·공백 차이도 구별합니다. **본문은 저장하지 않습니다.** 단서가 없거나 주석을 읽지 못하면 주석 해시는 비웁니다. 두 번째 주석·코드 본문·다른 파일 형식은 조사 범위가 아닙니다.
- 첫 주석의 SPDX 표시는 Apache-2.0 단일 표기(`spdx-apache`)와 복합식 등 별도 대조 대상(`spdx-review`)을 구분합니다. 이번 조사에서는 두 유형 모두 0건입니다. `unreadable`(주석 해독 불가), `archive-unknown`(원장 해시 또는 캐시 누락), `no-jvm-source`(대상 확장자 없음)도 각각 0건입니다. 뒤 두 경우는 파일 수 0으로 표시하며, 미조사 자료를 `no-clue`로 세지 않습니다.

### 우선 39개: 파일 확인과 권리 판단 나누기

```sh
mkdir -p build/phase15/52
out=$(mktemp -d build/phase15/52/run-XXXXXXXX)
mise exec python@3.12.16 -- python -B -m tools.rights_gate --repository build/phase3/maven \
  --priority-dir build/phase14/52 --output "$out/priority-gate.csv" --require-approved
```

`--priority-dir`에는 같은 조사에서 나온 `priority-review.csv`와 `redistribution-review.csv`를 둡니다. 이 모드의 출력은 입력과 분리된 `build/phase15/52/` 아래 CSV입니다. 관리 태그 기준으로 4.3.2의 Integration 37개와 Data Commons, Beta-2의 Data JPA를 찾습니다. **2026-12-30 보관표와 캐시 대조 결과는 고유 GAV 39개, 기본·소스 각 39행, 승인 0행, 보류 78행, 엄격 모드 종료 1**입니다.

- **파일 확인:** 각 행의 GAV와 POM·기본 JAR·소스 JAR SHA-256 세 값을 모두 원장·캐시와 대조합니다. `file_sha256`은 그중 `form`에 해당하는 파일입니다. `apache_text`·`notice`·`texts`는 그 파일에서 확인한 문구·고지·본문 위치와 해시입니다. 동일 본문이라도 다른 파일이나 버전의 근거로 바꾸지 않습니다. 조사표의 누락·중복, 세 해시나 대조값 불일치, 조사표에 권리 결정을 써넣은 경우는 입력 오류(종료 2)입니다. 공개판 차이·부모 원문 위치·요청 문구까지 다시 조사하려면 위 `tools.license_evidence`를 실행합니다.
- **권리 판단:** `source_mapping`·`licensing`·`redistribution`은 [담당자 검토](#비공개-최신-검토표-연결)에서만 받습니다. 세 파일에 대한 판단이 모두 있어야 하므로 한 형태의 근거가 빠지면 다른 형태도 통과하지 않습니다. 두 행의 `status`는 같은 GAV의 전체 범위 판단이며 독립적인 전달 허가 두 건이 아닙니다. 검토 기록 없이 실행한 결과는 세 판단 모두 `absent`입니다. 이 모드의 엄격 판정은 우선 집합에 한정되며, 나머지 283개까지 포함한 관문은 `--priority-dir` 없이 실행합니다. 원본과 다른 수정·재포장 후보나 수신처별 전달 승인을 대신하지 않습니다.

### 우선 39개의 재배포 근거 · Phase 14-52

**2026-12-29 대조 결과: 4.3.2 38개와 Beta-2 1개 모두 보류입니다.** `--redistribution-review`는 같은 실행의 `--priority-review`에서 뽑은 GAV마다 기본 JAR(`binary`)과 소스 JAR(`sources`)을 한 행씩 기록합니다. 78행은 검토할 형태를 나눈 것이지 78개 모듈이나 별도 승인 건수가 아닙니다. 위 명령으로 만든 기존 여섯 표는 `build/phase13/41/` 보관본과 바이트까지 같았습니다.

| 대상 | 확인한 근거 | 미확인 사항과 다음 요청 |
| --- | --- | --- |
| Integration 37개 · 기본 JAR | 모두 주 LICENSE 문구와 배포 버전이 맞는 NOTICE가 있습니다. 공개판과 LICENSE는 같지만 NOTICE의 저작권 연도가 다릅니다. 16개에서 공개판과 클래스 내용 40개가 다르고 공개판에만 있는 클래스는 2개입니다. | 공급자에게 37개 각각의 연도 변경 근거를 요청합니다. 클래스가 다른 16개는 경로별로 빌드 입력·옵션과 변경 내역을 확인합니다. 클래스 차이를 곧바로 소스 수정으로 보지 않습니다. |
| Integration 37개 · 소스 JAR | 공개판과 센터판 모두 NOTICE가 없고, LICENSE도 36개는 양쪽 미발견, SFTP만 양쪽에 같은 JSch 사본이 있습니다. 공개판과 1,905개 소스가 같고 Core 5개 파일은 내용이 다르지만 첫 주석의 Apache 문구와 주석 해시는 같습니다. | 37개 모두 주 사본과 NOTICE의 별도 제공 위치 또는 비대상 근거가 필요합니다. Core 5개는 파일별 수정 주체·권리와 변경 표시 위치를 묻습니다. 첫 주석 외 위치의 표시 여부는 미확인입니다. SFTP는 소스의 JSch 조건 유지와 기본 JAR 동봉 문서의 재현을 나눠 확인합니다. |
| Data Commons · 양쪽 | 두 NOTICE의 `2.7.18`은 기본 버전만 나타냅니다. 소스 522개 모두 클래스가 가리키지만, 반대로 클래스 867개 중 6개는 같은 경로의 소스가 없습니다. | `trace_entries`의 클래스 6개별 원본·생성 과정과 고지, 부모 선언과 기본 버전 고지의 센터 수정분 적용 범위를 확인합니다. 소스의 `https//` 표기는 별도로 대조합니다. |
| Data JPA · 양쪽 | 클래스 877개와 소스 199개 모두 경로가 연결됩니다. 두 NOTICE는 본문까지 같아도 제목 `2.7 M2`가 배포 버전과 다릅니다. | [JPA 문의안](../contribution/rights-request.md)처럼 제목의 대상·판본과 각 형태에 유지할 원문, 수정 표시를 요청합니다. Commons와 JPA 모두 부모 선언이 수정분에도 적용되는지, 조건부 소스 제공 대상과 방법이 무엇인지 확인합니다. |

`redistribution-review.csv`는 다음 순서로 사용합니다.

1. **대상 고정:** [잠금 원장](../artifacts/provenance.md)과 원본 태그를 대조한 뒤 `priority-review.csv`와 GAV·POM·기본 JAR·소스 JAR SHA-256으로 연결합니다. 39개 모두 `pair=match`였지만 이는 수정 커밋·빌드 대응의 증명이 아닙니다. `assessment_sha256`은 [권리 관문](#비공개-최신-검토표-연결)의 좌표별 대조값이며 새 표나 실제 전달 후보의 해시가 아닙니다.
2. **형태별 관측:** `texts`는 해당 JAR 안의 본문 위치와 해시입니다. `apache_text`의 `phrases`는 기본 39개·소스 2개이며 전문 일치나 배포 시 사본 제공을 보증하지 않습니다. `notice_titles`는 `경로:제목 버전:대조 결과`입니다. `linked_entries`는 [SourceFile 경로가 연결된](notice-audit.md) 클래스 3,852개 또는 소스 2,397개입니다. `trace_entries`는 미연결 경로입니다. 소스 쪽 34개 GAV의 234개는 모두 `package-info.java`로, 패키지 설명·주석과 빌드 포함 범위를 확인합니다. 기본 JAR 쪽 6개와 상계하지 않습니다.
3. **공개판 차이:** `public_*`는 [Integration](integration.md)만 **동일 형태끼리** 대조합니다. 빈칸은 대상 밖이고 `absent`는 양쪽 미발견입니다. `public_jar_sha256`은 비교 기준일 뿐 실제 분기 원본으로 확정하지 않습니다. `equal_code`는 같은 경로·내용의 파일 수, `changed_code`는 같은 경로에서 내용이 다른 파일, `public_only`·`center_only`는 한쪽에만 있는 경로입니다. `changed_source_headers`는 `경로:공개판 단서:주석 SHA-256:센터판 단서:주석 SHA-256`입니다. 목록은 `;`로 구분합니다.
4. **남은 근거:** `form_requests`는 공급자와 개발·법무가 확인할 항목입니다. `delivery_requests`에 따라 배포 담당자는 원본 전달과 수정·재포장을 구분해 실제 후보 해시·수신처·용도와 사본·변경 표시·귀속 위치를 대조합니다. 별도 담당자 기록을 입력받지 않으므로 39개 모두 `source_mapping`·`licensing`·`redistribution`은 `absent`, `status=hold`입니다. 양쪽 중 한쪽만 설명한 회신으로 해제하지 않습니다. **권리 충족 0/322, 두 계열과 `egov.3` 모두 보류**입니다.

### 현행 우선 39개: 기본·소스 JAR별 요청 · Phase 13

`--priority-review`는 `review-groups.csv`에서 `active_lines`가 있고 `priority=reconcile`인 GAV만 한 줄씩 내보냅니다. 부모 저장소·원본 태그 POM·공개판 캐시가 모두 필요하며 현행 입력 중 `recover`가 있으면 종료 2로 중단합니다. 2026-12-29 로컬 재대조에서 기존 다섯 CSV는 `build/phase12/41/`과 바이트 단위로 같았고, 새 표의 GAV 집합은 현행 우선 네 묶음의 구성원과 일치했습니다. **4.3.2 38개·Beta-2 1개 모두 `disposition=hold`**입니다. 나머지 283개도 해제되지 않습니다.

| 대상 | 기본 JAR `binary_actions` | 소스 JAR `sources_actions` |
| --- | --- | --- |
| Integration `5.5.20-egov.2` 중 SFTP 제외 36개 | 공개판과 다른 NOTICE 저작권 연도 `2009-2023` → `2009-2026`의 변경 근거 요청 | LICENSE·NOTICE 모두 미발견. 해당 버전의 원문과 제공 위치 요청 |
| 같은 버전 SFTP 1개 | 같은 연도 차이 외에 `JSCH_LICENSE.txt` 적용 코드·버전과 동봉 자료의 조건·면책 재현 확인 | JSch 본문만 공통. 소스 고지 유지와 별도로 주 LICENSE·NOTICE 제공 위치 요청 |
| Data Commons `2.7.18-egov.2` 1개 | 부모 선언의 수정분 적용 근거와 조건부 소스 제공 대상 확인 | 같은 검토에 더해 `ValueConverterRegistry.java` 첫 주석의 `https//` 표기 확인. 임의 정정 금지 |
| Data JPA `3.5.13-egov.2` 1개 | 부모 적용 범위와 NOTICE 제목 `2.7 M2` 불일치 해명 요청 | 기본 JAR과 같은 고지이므로 이쪽도 버전에 맞는 원문 요청 |

`priority-review.csv`의 GAV와 세 SHA-256으로 원본을 고정하고 `binary_texts`·`sources_texts`의 경로와 본문 해시를 각각 확인합니다. `public_*`는 **기본 JAR만** 대조한 근거입니다. `source_counts`의 첫 주석 조사 2,631개는 Apache 문구 2,292개, 단서 없음 338개, 별도 대조 1개입니다. `source_tasks`를 병행하며 `file_requests`의 `요청:경로:파일 SHA-256:첫 주석 SHA-256`은 `file-review.csv`에서 대응 클래스까지 찾는 키입니다. 담당자에게는 [세 판단별 근거](#담당자에게-요청할-근거)를 별도로 요청합니다. 이 표는 회신이나 승인 기록이 아닙니다.

### 현행 두 계열에서 먼저 확인할 근거 · Phase 12

2026-12-29에 `--release-poms`로 [네 태그의 원본 루트 POM과 BOM 12개](../artifacts/provenance.md)를 해시 대조하고 각 GAV의 태그 집합을 다시 계산했습니다(`tag_check=replayed`). `active_lines`는 그중 `v4.3.2-Final`과 `v5.1.0-Beta-2`에 해당하는 계열입니다. 이전 태그와 공유하는 MongoDB 1개·Spring AI 2개도 현행에 한 번씩 포함합니다. `-egov.1`이라고 제외하지 않습니다. **관리 대상이지 실제 설치 목록은 아닙니다.** 옵션을 생략하면 원장의 태그만 인용합니다(`recorded`).

[이전 25묶음](../contribution/phase11.md)에서 현행 계열, 부모 참조 경로, 제3자·파일별 단서와 공개판 고지 차이까지 나눴습니다. `review-groups.csv`는 현행을 먼저, 그 안에서 `priority` 순으로 정렬합니다. 표의 우선순위 네 열은 **묶음 수가 아니라 고유 GAV 수**입니다. 미조사 입력 복구(`recover`)는 0개입니다.

| `active_lines` | 묶음 | `reconcile` | `scope` | `copies` | `attribution` | 권리 충족 / 대상 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 11 | 38 | 26 | 20 | 0 | 0 / 84 |
| 5.1.0-Beta-2 | 12 | 1 | 30 | 50 | 18 | 0 / 99 |
| 빈칸(이전 태그만) | 12 | 38 | 24 | 60 | 17 | 0 / 139 |
| 전체 | 35 | 77 | 80 | 130 | 35 | 0 / 322 |

1. `reconcile` — 공급자에게 **서로 다른 근거**부터 확인합니다. Beta-2는 [JPA 제목 `2.7 M2`](notice-audit.md#jpa-한-좌표의-원본-식별값) 1개입니다. 4.3.2는 Integration 37개의 공개판 대비 저작권 연도 차이와 Data Commons 1개의 소스 URL 표기입니다. 이전 태그만의 38개도 같은 구성입니다. SFTP의 JSch 사본 차이 2개는 Integration에 이미 포함됩니다. 선언 미확정·부모 원문 미대조도 이 순서에서 확인합니다.
2. `scope` — 그 다음 부모 선언, 구성 요소 명칭, 조건부 소스 제공 문구, 별도 식별이 필요한 첫 주석의 적용 범위를 개발·법무가 대조합니다. 예를 들어 현행 MongoDB `3.4.18-egov.1`은 `parent_chain`의 두 단계가 맞아도 수정분의 적용 근거가 필요합니다. JPA·Commons도 `reconcile`과 함께 부모 범위를 확인합니다.
3. `copies` → `attribution` — 남은 좌표 중 주 라이선스 사본이 부족하면 제공 위치부터, 나머지는 고지와 변경 표시를 확인합니다. 우선순위는 법적 위험 등급이 아닙니다. `triage`는 아래의 **센터 배포 파일 기준** 첫 요청 그대로이며 `priority`가 병행 요청을 취소하지 않습니다.

`members`를 `;`로 나누어 `license-evidence.csv`의 GAV와 POM·기본·소스 JAR 해시를 찾고 `review_routes`·`follow_up`·`source_tasks`를 함께 확인합니다. 한 GAV는 한 묶음에만 있습니다. 같은 세 해시로 검토 기록 없는 `tools.rights_gate`와 연결한 결과 322개 모두 `pair=match`였지만 세 판단 모두 `absent`여서 **전부 보류**입니다. 같은 묶음에서 다른 좌표의 권리 판단을 복사하지 않습니다.

`--central`은 [공개 Integration 5.5.20·6.5.10 고정 캐시](integration.md)로 **기본 JAR끼리** [NOTICE 제목과 저작권 행](notice-audit.md)을 비교합니다. `public_gav`·`public_binary_sha256`·`public_notice_texts`(경로와 원본 해시)로 공개판을 찾습니다. 5.5.20의 센터판 74개는 `public_notice`와 `public_notice_copyright`가 모두 `conflict`(Pivotal `2009-2023` → `2009-2026`), 6.5.10의 82개는 각각 `title-version-only`와 `equal`입니다. 옵션 생략은 `not-checked`, 센터 고지 조사 불가는 `unknown`, 대상 밖은 빈칸입니다. 미대조를 일치로 취급하지 않습니다. 공개판을 수정 원본으로 확정하거나 고지를 교체하지 않습니다.

### 첫 주석에서 별도로 확인한 106개 파일

`--file-review`는 `other-clues`·`spdx-review`·`unreadable`의 **모든 파일**을 기록합니다. 이번에는 전부 `other-clues`로 12개 GAV의 106개 파일입니다. 4.3.2는 4개 GAV·35개 파일, Beta-2는 3개·35개, 이전 태그만은 5개·36개입니다. `file-review.csv`에서 `sources_sha256` → `source_entry`·`file_sha256` → `header_sha256`으로 첫 주석을 찾습니다. 아래 요청은 직접 읽은 주석 5종과 **해시가 같은 경우에만** 연결합니다.

| `request` | 파일 | 확인할 위치와 조건 |
| --- | ---: | --- |
| `check-asm-terms` | 97 | Spring Core의 `asm/` 96개와 `cglib/core/LocalVariablesSorter.java` 1개. ASM 표기 두 종류에서 소스 고지·조건·면책 유지, 바이너리 동봉 자료의 재현, 추천·홍보 제한 확인 |
| `check-permission-notice` | 4 | Security Crypto `BCrypt.java`의 저작권·허가 문구가 모든 사본에 남는지 확인 |
| `check-asf-notice` | 3 | Spring JCL `org/apache/commons/logging/Log.java`의 ASF 문구가 가리키는 원본 NOTICE와 귀속 대상 확인 |
| `resolve-apache-url` | 2 | Data Commons `ValueConverterRegistry.java`에 `https//`로 적힌 주소를 [Apache 공식 원문](https://www.apache.org/licenses/LICENSE-2.0)과 대조하고 공급자에게 적용 근거 확인. 임의 정정하지 않음 |

기본 JAR의 `binary_sha256`과 **같은 상대 경로에서 `.java`를 `.class`로 바꾼 항목**의 헤더와 해시(`class_entry`, `class_sha256`)도 확인했습니다. 이번에는 106개 모두 `class_check=same-path`입니다. 경로 미발견(`absent`), 기본 JAR 근거 미확인(`unknown`), Java 외 형식(`not-checked`)은 구분합니다. **경로 일치는 해당 소스로 빌드했다는 증명이나 라이선스의 확정이 아닙니다.** 내부 클래스·이동된 패키지·생성 코드는 추정하지 않습니다.

`source_tasks`는 위 요청과 별개로 파일별 적용 범위 확인(`check-file-scope`), 미식별 조건 대조(`identify-file-terms`), 근거 미발견 파일의 조건 요청(`request-file-terms`)을 병행합니다. 주석이 달라져 해시가 바뀌어도 미식별 파일을 검토에서 제외하지 않습니다.

### 빠진 근거와 서로 다른 근거 구분

`license_pair`·`notice_pair`는 각 종류별로 기본 JAR과 소스 JAR의 **본문 해시 집합**을 비교합니다. 경로와 반복 횟수는 비교에서만 제외합니다. `unknown`은 한쪽이라도 조사 불가, `both-missing`은 양쪽 미발견, `binary-only`·`sources-only`는 한쪽만 발견, `same`은 같은 비어 있지 않은 집합, `overlap`은 일부만 공통, `different`는 양쪽에 있으나 공통 본문이 없는 경우입니다.

- LICENSE는 `binary-only` 229건, `both-missing` 51건, `same` 40건, `overlap` 2건입니다. 두 SFTP 버전은 JSch 본문만 공통이고 소스 JAR에 주 라이선스 사본이 있는지 확인해야 합니다. 본문 차이 자체는 라이선스 충돌 판정이 아닙니다.
- NOTICE는 `binary-only` 231건, `both-missing` 88건, `same` 3건입니다. **양쪽 내용이 같아도** JPA의 제목과 배포 버전은 맞지 않습니다.
- `declaration_issue`는 모듈·부모 선언을 식별하지 못한 이유입니다. `unknown`(조사 불가), `absent`(선언 근거 미발견), `incomplete`(이름 또는 주소 누락), `multiple`(복수 표기), `name-url-mismatch`(이름과 주소 중 하나만 Apache 2.0 기준에 일치), `unrecognized`(그 밖의 미식별)로 구분합니다. 이번에는 322건 모두 빈칸이지만 부모 적용 여부 등은 별개입니다.

`triage`는 아래 순서로 **좌표별 첫 요청 하나**를 고릅니다. 합계는 322건입니다. 나머지 요청은 `review_routes`와 `follow_up`에 남습니다.

| 먼저 처리할 항목 | 건수 | 요청 |
| --- | ---: | --- |
| `recover-cache` | 0 | 읽지 못한 입력부터 복구 |
| `conflict` | 1 | 선언 이름·주소 또는 고지 제목 불일치 대조. 이번에는 JPA `3.5.13-egov.2`의 `2.7 M2` 제목 |
| `declaration` | 0 | 선언 미확정 또는 부모 원문 재대조 |
| `compare-texts` | 2 | SFTP의 공통 본문과 기본 JAR에만 있는 본문을 구분 |
| `both-copies` | 51 | 양쪽의 주 라이선스 사본 제공 위치 확인 |
| `one-copy` | 229 | 한쪽의 주 라이선스 사본 제공 위치 확인 |
| `supplier-notice` | 37 | 남은 고지 미발견 건의 원문 요청 |
| `manual-review` | 2 | Commons 두 버전의 부모 적용 범위·제3자 조건 확인 |

### 부모 선언 원문 대조

`parent_check=verified`인 Spring Data 4건에서 모듈부터 첫 선언까지 **상위 참조 6개, 서로 다른 부모 POM 4개**를 오프라인으로 대조했습니다. Commons 두 버전은 한 단계, MongoDB와 JPA는 센터 중간 부모를 거쳐 두 단계입니다. Commons·MongoDB는 `spring-data-parent:2.7.18`, JPA는 `spring-data-parent:3.5.13`에서 `Apache License, Version 2.0`과 [공식 주소](https://www.apache.org/licenses/LICENSE-2.0)를 함께 확인했습니다. `parent_chain`은 자식에 가까운 순서로 `GAV@SHA-256`을 나열하며, `parent_license_url`은 원문 대조 때만 채웁니다.

- `--parent-repository`는 [부모 POM 4개](notices.md#직접-라이선스-선언이-없는-spring-data-4건)를 보관한 Maven 저장소마다 한 번 지정합니다. 각 단계의 좌표·해시·참조와 부모의 `pom` 패키징을 확인하고, 중간에 다른 선언이 있거나 필수 POM 누락·동일 좌표 사본 간 불일치가 있으면 종료 코드 2로 중단합니다. 기존 CSV를 새 결과로 쓰지 마세요.
- `--priority-review` 없이 부모 저장소 옵션을 생략하면 자식 POM 해시에 연결된 조사 기록만 인용합니다(`recorded`, `parent-chain` 재대조 필요). 부모 근거가 없는 행의 `parent_check`는 비웁니다. `--output`의 기본값은 `build/phase15/54/license-evidence.csv`입니다. 나머지 출력은 같은 디렉터리에 서로 다른 파일명으로 지정합니다. `--redistribution-review`는 `--priority-review`가 필요합니다. 종료 0은 조사 완료이지 승인이 아닙니다. 입력·출력 오류(종료 2) 시 이전 표를 사용하지 말고 전부 다시 생성하세요.
- `verified`는 POM 문서 간 연결을 뜻합니다. `relativePath`를 따라 빌드하거나 Maven 유효 모델을 계산하지 않습니다. **센터 수정분에도 같은 조건이 적용되는지는 미확정**입니다.

### 검토 요청 나누기

`review_routes`를 `;`로 나눠 해당 담당자에게 `follow_up`과 원문 위치를 전달합니다. 한 좌표에 여러 요청이 있으므로 행 수를 더하지 않습니다.

| 요청 | 좌표 수 | 확인할 내용 |
| --- | ---: | --- |
| `parent-scope` | 4 | 공급자·법무: 부모의 선언이 해당 버전의 수정 파일에도 적용되는 근거 |
| `binary-copy` / `sources-copy` | 51 / 282 | 배포 담당자: 기본·소스 JAR별 주 라이선스 사본 제공 위치. 양쪽 미발견은 51건, 소스 쪽 282건은 미발견 280건과 단서 부족 2건입니다. |
| `compare-texts` | 2 | 공급자·법무: 양쪽에 있으나 본문 구성이 다른 LICENSE·NOTICE의 대상과 원문을 비교합니다. |
| `unidentified-license` | 2 | 법무: SFTP의 `JSCH_LICENSE.txt` 적용 대상. 기본 JAR에 주 라이선스 문구가 있어도 별도 검토합니다. |
| `supplier-notice` | 320 | 공급자: 소스 쪽 고지 미발견 319건과 JPA 제목 불일치 1건의 원문·대상 버전 |
| `compare-public-notice` | 74 | 공급자: 공개판과의 차이가 제목 버전에 그치지 않는 Integration 고지와 저작권 행 변경 근거. 74개 모두 `supplier-notice`와 중복됩니다. |
| `third-party` | 234 | 개발·법무: 실제 포함한 코드와 조건 대조. 이 중 소스 제공 관련 조건문은 70건, 소스 고지 유지·바이너리 재현·추천 제한 문구는 각각 69건입니다. |

`recover-cache`는 읽을 수 없는 입력 복구, `declaration`은 미확정 선언 대조 요청입니다(이번에는 각각 0건). 고지가 모두 보이는 Commons 2건도 `parent-scope`와 `third-party`에 해당합니다. 표시된 요청 외에 **모든 좌표에서** 수정분 권리와 실제 배포 구성을 별도 검토합니다.

이 표는 SPDX 문서나 최종 적용 라이선스 판정이 아닙니다. 검토 결정을 읽거나 만들지 않으며 `--reviews` 입력으로 사용할 수 없습니다.

## 담당자에게 요청할 근거

한 GAV의 POM·기본 JAR·소스 JAR **세 파일 모두**에 대해 아래 세 판단을 각각 받습니다. `evidence_gaps`와 `follow_up`을 함께 전달합니다. 고지 파일 미발견은 읽기 실패와 다릅니다. 미발견·제목 불일치·제3자 조건 등은 별도 원문과 적용 여부를 담당자가 확인하고 근거에 남겨야 합니다.

| `check` | 비공개 근거에 포함할 판단 |
| --- | --- |
| `source_mapping` | 원본 태그·커밋, 센터 수정 주체·변경 파일, 빌드 입력과 결과 해시의 대응. [매니페스트 단서](origins.md)나 `pair=match`만으로 동일 소스에서 빌드했다고 판단하지 않습니다. |
| `licensing` | 부모 선언의 적용 범위, 원저작자·수정 권리, 내장 코드별 버전·조건·원문 위치와 해시, 누락된 LICENSE·NOTICE의 대체 근거. Spring Data JPA `3.5.13-egov.2`의 NOTICE 제목 `2.7 M2` 등은 공급자에게 대조합니다. |
| `redistribution` | 실제 후보 묶음의 해시, 수신처·용도, [제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution)의 사본 제공·수정 표시·고지 유지 위치, 제3자 조건 이행과 미해결 사항 해소 여부. 소스 공개만 또는 바이너리만 허용한 결정으로 전체를 통과시키지 않습니다. |

## 비공개 최신 검토표 연결

권한 있는 별도 담당자가 관리하는 최신 결정만 `--reviews`로 지정합니다. 도구는 승인 기록을 만들거나 수정하지 않습니다. 저장소 밖의 접근 제한된 디렉터리에 UTF-8 CSV와 근거 문서를 두고, 근거 문서의 이름은 확장자 없이 해당 내용의 SHA-256 전체 값으로 합니다. JAR 자체를 검토 문서로 사용하지 않습니다.

```text
group,artifact,version,pom_sha256,binary_sha256,sources_sha256,assessment_sha256,check,scope,decision,requester,reviewer,reviewed_on,expires_on,evidence_sha256
```

- 처음 일곱 열은 조사 결과와 정확히 같아야 합니다. `assessment_sha256`은 해당 좌표의 소스 대응표와 권리 검토표 전체를 함께 고정합니다. 관리 태그·고지 해석 등이 달라져도 `stale`이므로 변경 사항을 다시 검토합니다. 기존 결정의 해시만 바꾸지 않습니다.
- GAV와 `check`마다 최신 한 행만 둡니다. 범위 밖 좌표·중복·알 수 없는 항목은 입력 오류입니다. 기록 누락은 `absent`, 철회·반려 등 `approved` 이외의 결정은 `not-approved`, `scope`가 정확히 `pom+binary+sources`가 아니면 `scope-mismatch`입니다.
- `requester`와 `reviewer`는 서로 다른 담당자 ID입니다. 영문·숫자로 시작하며 이후 `_.@-`도 허용합니다. 대소문자만 다른 ID도 동일인으로 봅니다. UTC 기준 `reviewed_on`부터 `expires_on`까지 양 끝을 포함합니다(`YYYY-MM-DD`). 근거 파일은 비어 있지 않은 일반 파일로, `evidence_sha256`과 내용이 일치해야 합니다.
- 근거 파일은 **판단별 UTF-8 JSON 객체**입니다. 최상위에는 `evidence_sha256`을 뺀 CSV의 모든 열을 같은 이름·같은 문자열 값으로 두고 `kind`와 `findings`만 추가합니다. `kind`는 `rights-review`입니다. `findings`에는 `pom`, `binary`, `sources` 세 키를 두며 각각 `sha256`(해당 파일의 원장값)과 `basis`(그 파일에 대한 해당 판단의 근거를 담은 비어 있지 않은 문자열)만 둡니다. 재배포는 원본 전달과 수정·재포장을 구분하고 실제 대상·용도·후보 해시와 조건 이행 근거를 각각 적습니다. 근거 내용의 적정성은 담당자가 판단합니다.
- 파일 해시가 맞아도 공급자 회신 자체, 자유 형식 문서, 다른 판단·버전·파일의 검토서, 중복 키나 불완전한 파일 범위는 `evidence-scope-mismatch`로 보류합니다. 회신을 승인서로 변환하지 마세요. 검토표의 해시를 바꾸는 것만으로는 검토 문서의 범위를 바꿀 수 없습니다.
- 담당자가 철회·정정 이력과 최신본을 대조한 후에만 아래와 같이 실행합니다. `REVIEWS`는 그 최신본의 절대 경로입니다.

```sh
python3 -m tools.rights_gate --repository build/phase3/maven --output build/phase7/rights-gate.csv --reviews "$REVIEWS" --require-approved
```

**한계:** 도구는 담당자 신원·권한, 근거 문서의 의미·진위, 최신본 여부를 인증하지 않습니다. 임의 작성한 입력을 신뢰하지 마세요. `approved`는 제공한 검토 기록과 조사 범위가 일치한다는 뜻입니다. 전체 제품·전이 의존성·재포장 결과나 다른 수신처로 확대할 수 없습니다. 실제 전달 직전에 배포 담당자가 후보 해시·대상·조건과 철회 여부를 별도로 확인합니다. 원본 파일·검토 기록·결과표는 외부에 게시하지 않습니다.

### 2026-12-30 미착수 그룹 재실행

기존 캐시로 권리 게이트를 다시 돌렸다. 조사는 종료 0이며 322개 좌표 모두 `hold`(승인 0개), `--require-approved`는 기대대로 종료 1이다. 경계 시험도 통과다. CSV는 `build/phase7/rights-gate-recheck-*.csv`에 남겼다. 보류 322개, 재개 조건은 그대로다.
