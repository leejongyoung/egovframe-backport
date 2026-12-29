# 재배포 전 귀속 고지 점검표

실제로 배포할 파일을 먼저 정하고 **같은 GAV와 SHA-256**으로 이 표를 찾습니다. 네 실행환경 태그의 [관리 좌표](../artifacts/coordinates.csv) 중 BOM 12개를 뺀 322개가 대상입니다. 전이 의존성·내장 코드·제품에서 추가한 파일은 별도로 조사해야 합니다. 이 표는 LICENSE나 NOTICE의 사본도, 반입·배포 승인서도 아닙니다.

## 오프라인 생성

[검증 캐시](cache.md)에 모듈 POM과 두 종류의 JAR을 준비한 뒤 저장소 루트에서 실행합니다. 첫 명령은 BOM까지 포함한 캐시 전체를 대조합니다.

```sh
python3 -m tools.cache --repository build/phase3/maven --all
python3 -m tools.attribution --repository build/phase3/maven --output build/phase4/attribution.csv
python3 -m unittest discover -s tests -p 'test_attribution.py'
```

CSV는 `group,artifact,version`당 한 행입니다. 출력 성공은 조사 완료나 허가를 뜻하지 않습니다. 네트워크에 접속하거나 JAR·본문을 복사하지 않습니다. 파일명별 근거와 검색 한계는 [고지 본문 대조](notices.md)를 참조하세요.

- `pom_sha256`, `binary_sha256`, `sources_sha256`은 **원장 기준값**입니다. 파일을 읽지 못하면 값이 있어도 `unknown`입니다. 해시가 다르거나 POM의 좌표·직접 선언이 원장과 다르면 새 CSV를 쓰기 전에 중단합니다. 이전 결과를 이번 조사에 쓰지 마세요.
- `pom_evidence`: `direct`는 모듈 POM의 선언(`pom_license`, `pom_license_url`), `parent`는 별도 조사한 부모의 선언입니다. `parent_chain`은 자식에 가까운 순서의 `GAV@SHA-256` 목록이며 `parent_license`는 마지막 부모의 선언입니다. [부모 4개 조사 기록](notices.md)을 **확인한 자식 POM 해시**에만 연결합니다. 이번 실행에서 부모를 다시 받거나 Maven 유효 모델을 계산하지 않습니다. `absent`는 읽은 모듈 POM에 직접 선언이 없고 연결할 부모 근거도 없는 경우입니다. 캐시나 기준 해시가 없으면 `unknown`입니다.
- `binary_`와 `sources_`의 `license`, `notice`는 각각 `present`(본문 확인), `absent`(대상 파일명 미발견), `unknown`(조사 불가)입니다. 한 종류에 여러 파일이 있으면 읽을 수 없는 하나라도 `unknown`으로 표시합니다. `texts`는 `종류:경로:원본 본문 SHA-256:문구 식별자 또는 unknown` 목록입니다. 목록 구분자는 `;`입니다. `Apache-2.0`은 문구 단서입니다. NOTICE의 Apache 표기나 별도 구성 요소의 LICENSE만으로 주 라이선스 사본이 있다고 보지 않습니다.
- `evidence_gaps`에서 미확인·미발견·미식별·버전 의문부터 처리합니다. `check-apache-text`는 LICENSE 계열 본문은 있으나 Apache 표기와 제4조의 네 단서가 한 본문에 함께 잡히지 않은 경우입니다. `component_hints`는 알려진 본문 해시에서 읽은 명칭이고, `third_party_terms`는 [문구별 단서](notices.md)입니다. 빈칸은 제3자 코드나 의무가 없다는 뜻이 아닙니다. **모든 행의 `review`는 사람이 확인할 일**입니다.

## 먼저 확인할 예외

2026-12-29 [POM 원장](../artifacts/poms.csv)과 고지 본문 조사 기준으로 직접 선언은 모듈 318개, 부모 근거만 있는 것은 Spring Data 4개입니다. 바이너리와 소스 양쪽 모두 LICENSE·NOTICE를 찾지 못한 **51개**는 Security 5.8.16 계열 40개, AI 5개, Batch 4개, Reactor 3.4.41과 Data MongoDB 각 1개입니다. 이와 별도로 Security 6.5.11 계열 36개와 Reactor 3.7.19는 양쪽에 LICENSE만 있습니다. 파일 미발견을 고지 의무 면제로 처리하지 마세요.

| 확인 대상 | 원문에서 확인한 단서와 다음 조치 |
| --- | --- |
| Spring Data | Commons `2.7.18-egov.1`·`.2`와 JPA `3.5.13-egov.2`는 양쪽에 두 종류 모두 있습니다. 단, JPA 양쪽 NOTICE 제목은 **Spring Data JPA 2.7 M2 (2021.2.0)**입니다. `check-jpa-2.7-M2`는 해당 본문의 재확인 표시입니다. 임의 수정하지 말고 공급자에게 해당 버전의 원문을 요청합니다. MongoDB `3.4.18-egov.1`은 양쪽 모두 미발견입니다. 부모 선언으로 대체하지 않습니다. |
| Integration SFTP `5.5.20-egov.1`·`.2` | `JSCH_LICENSE.txt`는 양쪽에 있고 소스에서는 이 파일만 발견했습니다. 바이너리의 주 LICENSE와 분리합니다. 과거 LGPL에서 BSD 계열로 전환했다는 설명만으로 적용 버전을 정하지 않습니다. 실제 JSch 버전, JCraft 등 저작권, 소스의 조건·면책 유지, 바이너리 문서 재현, 추천·홍보 제한을 대조합니다. |
| Framework 바이너리 67개 | 공통 LICENSE에 ASM, CGLIB, Objenesis가 있고 6.2.19에는 JavaPoet도 나옵니다. ASM 관련 INRIA·France Telecom·OW2 및 Objenesis 귀속 문구까지 확인합니다. 공통 본문이 각 모듈의 실제 내장 목록은 아닙니다. Framework 67개와 Data 6개 본문에 있는 조건부 소스 제공 문구도 대상 코드·수정분과 적용 조건부터 확인합니다. |
| Micrometer 바이너리 8개 | NOTICE의 수정 부분 표시는 Netty 로깅, `StringUtils.isBlank`, `JsonUtf8Writer`, `org.springframework.lang`을 가리킵니다. 해당 부분의 원저작자·고지와 제품 포함 여부를 대조합니다. 이 문구가 센터의 변경 내역을 설명하지는 않습니다. |

## 실제 배포본에 붙일 자료

1. **변경 근거 확보** — 원본 버전·해시, 수정 주체, 기준 커밋과 변경 파일 목록을 공급자에게 확인합니다. [소스·바이너리 대응](pairing.md)만으로 변경 파일이 확정되지 않습니다. 자체 변경분과 공급자 변경분을 나누어 각 수정 파일에 변경 사실이 눈에 띄게 표시됐는지 확인합니다(`mark-changes`). 버전 접미사나 별도 변경 일지만으로 대신하지 않습니다.
2. **[Apache 2.0 제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution) 대조** — 수령자에게 라이선스 사본을 제공하고(`license-copy`), 배포하는 파생 소스에는 관련 저작권·특허·상표·귀속 고지를 유지합니다(`retain-source-notices`). 원본에 NOTICE가 있으면 해당 부분의 귀속 고지를 읽을 수 있도록 파생물의 NOTICE, 함께 배포하는 소스·문서 또는 통상 고지를 표시하는 제품 화면 중 한 곳에 포함합니다(`notice-attribution`). 추가 설명은 원문과 구분하고 라이선스 조건을 바꾸지 않습니다.
3. **제3자별로 대조** — 소스·바이너리별 조건, 저작권자, 면책문, 수정분의 소스 제공 조건, 추천 제한을 해당 버전의 원문과 비교합니다. 배포 묶음에서 이름이 같은 LICENSE·NOTICE가 서로 덮어쓰이지 않았는지 최종 파일을 다시 열어 확인합니다.
4. **검토 이력 남기기** — 배포 후보 해시와 함께 `GAV / 구성 요소·버전 / 원문 위치·해시 / 변경 파일·표시 위치 / 배포물 안의 고지 경로 / 미해결 사항 / 검토자·검토일`을 내부 검토 기록에 남깁니다. 근거가 부족하거나 조건이 충돌하면 반입·배포를 보류하고 공급자와 법무·배포 담당자에게 확인합니다. 이 저장소에는 배포 묶음이나 원본 JAR을 추가하지 않습니다.
