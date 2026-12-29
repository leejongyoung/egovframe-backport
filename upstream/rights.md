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
