# 계열별 검토 근거와 미확인 사항

**2026-12-29 KST 재대조:** 기존 핵심 권고 38건의 대상 계열 **69건 모두 Spring 공개 목록과 원장이 일치**했다. [제품별 사용 조건과 확인 질문](README.md)은 있지만 [사람의 상태 기록](decisions.csv)은 0행, [독립 승인 이력](history.csv)은 **0/69**다. 문서의 질문이나 원장 일치는 사용 조건의 확인 결과가 아니다. 원장 밖에서 검토나 배정이 있었는지는 알 수 없다.

| 실행환경 | 조건·질문 있음 | 대기 | 검토 중 | 공급자 확인 필요 | 보류 | 문서 검토 완료 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4.3.2 | 31 | 31 | 0 | 0 | 0 | 0 |
| 5.1.0-Beta-2 | 38 | 38 | 0 | 0 | 0 | 0 |
| 합계 | **69** | **69** | **0** | **0** | **0** | **0** |

같은 권고라도 두 계열의 근거를 합치지 않는다. 공통 31건은 두 번, 두 번째 계열만 대상인 7건은 한 번 센다. [Boot](boot.md), [이전 권고](../advisories/prior.csv), [공식 조치 이력](../history/official.csv)은 이 집계에 포함하지 않는다.

## 15차 · 어느 계열과 관리 버전까지 독립 검토했는가

**2026-12-30 · 저장소 원장 기준.** 두 계열의 기존 문서 검토 69건에 연결된 관리 좌표는 48개다. 담당자가 기록한 출처는 0건, 같은 계열·제품에 해당하는 센터 공지와 FAQ 조치 목록의 기재는 각각 0건, 현재 근거와 일치하는 독립 승인은 **0/69**다. 서명된 배포 결정은 확인하지 않았으며 두 계열과 `egov.3`은 **HOLD**다.

| 실행환경 | Spring 제품 | 선언 버전 | 서로 다른 관리 좌표 | 독립 승인 / 검토 단위 |
| --- | --- | --- | ---: | ---: |
| 4.3.2 | Framework | `5.3.39-egov.2` | 10 | 0 / 16 |
| 4.3.2 | Integration | `5.5.20-egov.2` | 8 | 0 / 11 |
| 4.3.2 | Security | `5.8.16-egov.2` | 4 | 0 / 4 |
| 5.1.0-Beta-2 | Framework | `6.2.19-egov.2` | 10 | 0 / 19 |
| 5.1.0-Beta-2 | Integration | `6.5.10-egov.2` | 12 | 0 / 15 |
| 5.1.0-Beta-2 | Security | `6.5.11-egov.2` | 4 | 0 / 4 |

```sh
mise exec python@3.12.16 -- python -B -m tools.review_packet scope
```

- `families`에서 계열과 제품을 고른다. `units`는 문서 검토 단위 수다. `packages`는 같은 검토에서 참조한 [BOM](../compatibility/bom.csv)의 `그룹:모듈:버전`별 집계다. 한 검토가 여러 좌표를 참조해 좌표별 `units`의 합은 80이다. 실제 설치 파일 수나 별도 승인 횟수가 아니다.
- `recorded_references`는 [담당자 상태 기록](decisions.csv)에 출처가 있는 건수다. `supplier_listings`는 [공지](../history/official.csv)와 [FAQ](../history/faq.csv) 원장에 각각 기재된 건수다. 두 값은 독립 승인이 아니며, 기재가 없다고 공급자가 조치하지 않았다는 뜻도 아니다.
- `independent_reviews`는 현재 근거 해시와 [같은 계열의 마지막 이력](history.csv)이 일치하고 같은 PR에 담당자와 다른 검토자의 승인이 기록된 건수다. 철회·근거 변경은 제외한다. `history_problems`가 0이어도 대기 중인 건은 승인으로 세지 않는다. 다른 버전이나 계열로 승인을 옮기지 않는다.
- 종료 0은 오프라인 집계 성공이다. `snapshot_sha256`은 [배포 근거 잠금 명세](../artifacts/evidence-lock.json)의 식별값이지 승인 서명이 아니다. 이 명령은 실제 PR 승인·후보 파일에 대한 서명된 배포 결정(`signed_release_decision=not-verified`)을 검증하지 않으며 외부 전달이나 배포를 허가하지 않는다.

## 14차 · 센터가 조치를 공지한 항목과 독립 승인이 있는가

**2026-12-29 · 보관본 오프라인 대조.** 기존 38개 번호의 69행 중 Spring 공개 수정판 릴리스에 번호가 한 번이라도 나온 **53행**을 포함해, 같은 실행환경의 [센터 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)와 [FAQ](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944) 조치 목록에 실린 행은 각각 **0행**이었다. 센터 릴리스 본문의 번호 언급과 독립 승인 이력도 없었다. **목록에 없다는 사실은 미조치를 뜻하지 않는다.** 배포물 반영은 69행 모두 미확인, 두 계열과 `egov.3`은 HOLD다.

| Spring 제품 | 4.3.2 / Beta-2 대상 | OSS 릴리스 언급 전체 / 일부 / 없음 | 센터 공지 / FAQ / 릴리스 | 독립 승인 |
| --- | ---: | ---: | ---: | ---: |
| Framework | 16 / 19 | 23 / 0 / 12 | 0 / 0 / 0 | 0 / 35 |
| Integration | 11 / 15 | 24 / 2 / 0 | 0 / 0 / 0 | 0 / 26 |
| Security | 4 / 4 | 4 / 0 / 4 | 0 / 0 / 0 | 0 / 8 |

```sh
python3 -m tools.review_routes --input build/phase9/38/public-spring.json \
  --repository build/phase3/maven --repository build/phase10/24 \
  --vendor-data build/phase13/45/vendor.json \
  --center-html build/phase8/13/notice.html build/phase8/13/faq.html \
  --output build/phase14/55/routes.csv
```

- `--center-html`은 보관한 `--vendor-data`와 함께 쓴다. 이번 입력은 [센터 원문 두 건의 해시](../history/reconciliation.md#센터-본문이-바뀌었는지-확인하기)와 아래 13차 공급자 자료의 해시가 각각 같았다. 새 원격 조회나 이후 정정 여부 확인은 아니다.
- `notice_action`·`faq_action`은 `(line, cve)`가 해당 상세 목록에 있으면 제품까지 대조해 차수를 적고, 없으면 `not-listed`로 표시한다. 설명 속 인용과 다른 계열의 조치 내역은 제외한다. 원문별 `notice_sha256`·`faq_sha256`을 함께 남긴다. 목록 누락·표기 건수 불일치·제품 불일치는 대조를 중단한다.
- `oss_mention_scope`는 권고가 명시한 공개판 중 번호를 언급한 릴리스가 전체(`all`), 일부(`some`), 없음(`none`) 중 어디에 해당하는지 표시한다. 같은 계열 구독 수정판은 모두 공개 문서 목록에 있었지만, 이는 센터 조치나 사용 권한의 증거가 아니다.
- `decision_source`는 69행 모두 비어 있고 `source_relation=absent`다. `history_problem`이 없어도 `independent_review=pending`이면 독립 승인 근거가 없다. 공급자 자료로 담당자 결정이나 승인 기록을 채우지 않는다.

## 13차 · 공급자 릴리스에서 번호를 찾을 수 있는가

**2026-12-29 · 기존 38개 번호, 69행 한정.** Spring 권고에 적힌 공개 수정판 중 한 판 이상에서 해당 번호를 언급한 릴리스 본문은 **53행**에 연결됐다. 센터 [4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v4.3.2-Final)과 [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)의 릴리스 본문에는 **0행**이었다. 두 센터 릴리스의 게시일은 11월 17일(UTC)로 [권고 공개일](../advisories/evidence.md)보다 이르다. **번호가 없어도 미반영으로 판정하지 않는다. 언급이 있어도 센터판이나 실제 배포물의 수정 반영은 입증되지 않는다.** 69행 모두 `remediation=unverified`이며 두 계열과 `egov.3`은 HOLD다.

| 실행환경 | 권고에 기재된 모든 OSS 판에서 언급 | 일부 판에서만 언급 | 어느 판에도 언급 없음 | 합계 |
| --- | ---: | ---: | ---: | ---: |
| 4.3.2 | 22 | 1 | 8 | 31 |
| 5.1.0-Beta-2 | 29 | 1 | 8 | 38 |
| 합계 | **51** | **2** | **16** | **69** |

- **일부 언급 2행** — [Integration 59494](https://spring.io/security/cve-2026-59494/)는 [7.2.1](https://github.com/spring-projects/spring-integration/releases/tag/v7.2.1)·[7.1.4](https://github.com/spring-projects/spring-integration/releases/tag/v7.1.4)에 있고 [7.0.9](https://github.com/spring-projects/spring-integration/releases/tag/v7.0.9)에는 없다. 같은 제품의 다른 판으로 근거를 옮기지 않는다.
- **언급 없음 16행** — 양쪽 공통 8개 번호다. Framework [7.0.11](https://github.com/spring-projects/spring-framework/releases/tag/v7.0.11)은 `123897`, [7.1.1](https://github.com/spring-projects/spring-framework/releases/tag/v7.1.1)·[7.0.12](https://github.com/spring-projects/spring-framework/releases/tag/v7.0.12)는 `123889·123896·59451·59495·59496`, Security [7.1.3](https://github.com/spring-projects/spring-security/releases/tag/7.1.3)·[7.0.9](https://github.com/spring-projects/spring-security/releases/tag/7.0.9)는 `59273·59400`이다. 번호는 `CVE-2026-` 뒤의 값이다. 릴리스 본문에 없다는 이유로 권고의 수정판 표기를 지우지 않는다.
- **전환 조합** — 아래 12차 대조에서 판 번호가 일치한 54행 중 48행(4.1.3), 15행 중 5행(4.1.4)에서 해당 **제품** 릴리스 본문에도 번호가 있었다. 4.1.4의 `later` 54행은 언급 0행이다. 후속판의 포함 여부와 실제 배포 좌표·사용 조건은 별도 근거가 필요하다.
- **같은 계열 유지** — [Framework](https://enterprise.spring.io/page-data/projects/spring-framework/page-data.json)·[Security](https://enterprise.spring.io/page-data/projects/spring-security/page-data.json)·[Integration](https://enterprise.spring.io/page-data/projects/spring-integration/page-data.json)의 공개 자료에서 관리 계열 6개의 최초 공개·OSS 종료·Enterprise 종료 월이 [지원표](../compatibility/support.csv)와 일치했다. 권고에 기재된 구독 수정판 10개(제품과 버전의 쌍) 모두 해당 제품 `documentation[].version`에 있었다. 문서 목록은 그 번호에 대한 조치 내역이나 구독 권한이 아니다.

저장소 루트에서 아래처럼 실행한다. 처음 수집할 때만 `--online`을 추가한다. 이때 공개된 Spring Enterprise 제품 자료 3개와 공식 GitHub 릴리스 13개(권고의 OSS 판 10개, 추가 비교용 [Security 7.1.4](https://github.com/spring-projects/spring-security/releases/tag/7.1.4), 센터 2개)를 읽는다. Spring 권고 원장은 기존 정규화본과 대조한다. 상용 문서 본문·소스·바이너리나 연결된 이슈는 조회하지 않는다.

```sh
python3 -m tools.review_routes --input build/phase9/38/public-spring.json \
  --repository build/phase3/maven --repository build/phase10/24 \
  --vendor-data build/phase13/45/vendor.json --output build/phase13/45/routes.csv
```

`--vendor-data`는 공개 일정·문서 버전, 릴리스별 게시 시각과 기존 번호 중 언급 목록을 보관한다. 이번 정규화본의 SHA-256은 `7e46c0e065b26e20b02082359991c7368546037eed261763c143d032124ce03a`다. 다시 수집할 때는 새 경로를 사용한다. 저장본으로 재실행하면 네트워크 없이 다음 열을 붙인다.

- `vendor_source`에서 `vendor_schedule`(세 월 값 `same`/`changed`)과 `enterprise_documentation`(같은 제품의 해당 수정판 `listed`/`not-listed`)을 확인한다. `changed`이면 지원표를 다시 확인한다. 기존 일정과 전환 경로는 자동 수정하지 않는다.
- `oss_mentions`·`oss_not_mentioned`는 `oss_fixes`의 제품 릴리스 링크를 언급 유무로 나눈다. `center_release`·`center_mention`은 센터 태그, `boot_<판>_product_mention`은 Boot 4.1.3·4.1.4가 관리하는 제품판의 결과다. `mentioned`는 GitHub 릴리스 `body`에서 해당 번호 전체가 발견됐다는 뜻이다(대소문자 무시, 링크 포함). 본문 누락·태그 불일치·조회 실패는 `not-mentioned`로 세지 않고 중단한다.

## 12차 · 같은 계열 유지와 공개 전환 대조

**2026-12-29 기준 · 두 계열 모두 HOLD.** 기존 69건에는 각각 같은 계열의 구독 수정판과 다른 계열의 공개 수정판이 있다. 아래는 공개 수정판 번호가 [Boot 원본 BOM이 가져오는 제품 버전](../compatibility/upgrade.md)과 **정확히 같고**, 해당 검토 단위의 모듈이 모두 그 제품 BOM에 있으며 Boot와 제품의 OSS 지원이 종료 전인 경우다. **수정 반영 건수가 아니다.**

| 실행환경 | 검토 단위 | Boot 4.1.3과 일치 | Boot 4.1.4와 일치 |
| --- | ---: | ---: | ---: |
| 4.3.2 | 31 | 24 | 7 |
| 5.1.0-Beta-2 | 38 | 30 | 8 |
| 합계 | **69** | **54** | **15** |

이번 대조에서는 한 행에 한 판씩 일치했다. 54건과 15건을 합쳐 **한 Boot 조합이 69건을 해결했다거나 두 조합을 섞어 써도 된다고 해석하지 않는다.** 예를 들어 Security `7.1.3`이 명시된 행에서 Boot 4.1.4의 `7.1.4`는 번호가 이후라는 뜻의 `later`일 뿐이다. 반영 여부는 그 릴리스의 근거를 따로 확인한다.

저장소 루트에서 보관한 [Spring 정규화본](../advisories/evidence.md)과 읽기 전용 Maven 저장소를 지정한다. 아래는 이번 오프라인 실행 경로다. 네트워크 조회나 상용 자료 접근은 없다.

```sh
python3 -m tools.review_routes --input build/phase9/38/public-spring.json \
  --repository build/phase3/maven --repository build/phase10/24 \
  --output build/phase12/42/routes.csv
```

- **입력** — `review_coverage`의 `(cve, line)`과 원문·관리 좌표·수정판·검토 이력을 사용한다. Spring 대조가 `same`이 아니거나 센터 관리 좌표가 다르면 출력을 교체하지 않는다. [센터 6개](../compatibility/bom.csv)와 [공개 8개](../tools/upgrade_compatibility.py) POM은 고정 SHA-256과 대조한다. 공개 8개는 Boot 2개와 각각의 제품 BOM 3개다.
- **유지** — `center_family_end`·`center_calendar`는 4.x·5.x 센터 서비스 일정이다. 개별 태그나 베타의 지원 보장이 아니다. `upstream_oss`는 관리 버전의 원본 Spring 계열 일정이고, `fixes`·`enterprise_end`·`enterprise_calendar`는 같은 제품 계열의 구독 수정판과 [지원 일정](../compatibility/support.md)이다. `enterprise_source_access=restricted-unverified`는 상용 소스 접근·사용 권한 미확인이다. 센터 지원이나 공개된 버전 번호로 권한을 대신하지 않는다.
- **전환** — `boot_<판>_version`은 제품 관리 버전이다. `comparison`은 `oss_fixes`와의 정확한 일치(`exact`), 같은 마이너에서 앞·뒤 번호(`earlier`·`later`), 같은 마이너에 여러 번호가 있지만 불일치(`other-patch`), 해당 마이너 기재 없음(`different-lineage`)을 구별한다. 다른 계열이면 번호 순서를 비교하지 않는다.
- **경로** — `route`는 Boot나 제품의 OSS 지원 종료(`unsupported`)를 우선 표시한다. 지원 기간이 불명확하거나 모듈이 없거나 정확히 같은 번호여도 모듈을 대조하지 못하면 `unavailable`이다. 나머지는 번호 비교값을 표시한다. `public_exact_routes`에는 위 표의 세 조건을 만족한 Boot 판만 적는다. 지원 종료 월만 알려진 경우 그 달을 종료 전으로 세지 않는다.
- **남은 근거** — `maintenance_needs`는 현 계열 유지에 필요한 자료, 각 판의 `needs`는 전환 시 확인할 자료다. `role`·`check`·`remaining`으로 해당 계열의 담당 역할·질문·검토 절차를 찾는다. 후속판이면 해당 수정이 포함됐다는 공급자 근거가 추가로 필요하다.
- **판단 한계** — `remediation=unverified`는 센터판과 실제 배포물의 수정 반영을 판정하지 않았다는 뜻이다. 공개 전환은 Java·Servlet과 실제 소비자의 호환성 검토가 별도로 필요하다. 이 출력은 검토 상태나 승인 이력을 바꾸지 않는다.

### 같은 69행에서 Boot 판별로 읽기

| 공개 Boot | 제품 버전 비교 (`comparison`) | 지원·모듈까지 고려한 결과 (`route`) |
| --- | --- | --- |
| [2.7.18](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/2.7.18/spring-boot-dependencies-2.7.18.pom) | 다른 계열 69 | OSS 종료 69 |
| [3.5.16](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/3.5.16/spring-boot-dependencies-3.5.16.pom) | 다른 계열 69 | OSS 종료 69 |
| [4.0.11](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.0.11/spring-boot-dependencies-4.0.11.pom) | 일치 15, 이후 54 | OSS 종료 69 |
| 4.1.3 | 일치 54, 이전 15 | 일치 54, 이전 15 |
| 4.1.4 | 일치 15, 이후 54 | 일치 15, 이후 54 |
| [4.2.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom) | 일치 15, 다른 계열 54 | 모듈 미대조 15, 다른 계열 54 |

4.1.3·4.1.4만 제품 BOM까지 대조해 `missing_modules`에 누락 좌표를 적었다. 나머지 네 판은 [공개 BOM 관리값·지원 일정](../compatibility/support.md)만 사용했다. 이때 빈 `missing_modules`는 누락 없음이 아니라 **미대조**다. 예를 들어 [CVE-2026-59451](https://spring.io/security/cve-2026-59451/)에서 4.0.11의 Framework 7.0.12는 번호가 같아도 Boot 지원이 끝났고, 4.2.1의 7.1.1은 모듈 근거가 부족하다. 어느 쪽도 `public_exact_routes`에 들어가지 않는다.

## 역할별 검토 대기열

2026-12-29에 아래 여섯 표의 **Spring 원문 링크·관리 계열 수정판·OSS 수정판**을 원장과 대조했다. 원장과 연결된 행은 69개다. 같은 계열의 수정판은 모두 **Enterprise 전용**이고 OSS 열은 다른 계열의 공개판이다. 어느 쪽도 센터 `-egov.2`에 수정이 들어갔다는 근거가 아니다.

| 배정할 역할 | 4.3.2 대기 (HIGH) | 5.1.0-Beta-2 대기 (HIGH) | 먼저 준비할 자료 |
| --- | ---: | ---: | --- |
| 메시지 연계 담당자 | [Integration 5.5](integration-5.md) 11 (4) | [Integration 6.5](integration-6.md) 15 (6) | 실제 선택된 어댑터와 메시지 흐름 명세 |
| 애플리케이션 구성 담당자 | [Framework 5.3](framework-53.md) 16 (2) | [Framework 6.2](framework-62.md) 19 (2) | 웹 구성·바인딩·표현식 등 사용 기능의 설정 |
| 인증·인가 설정 담당자 | [Security 5.8](security-5.md) 4 (1) | [Security 6.5](security-6.md) 4 (1) | 인증 경로별 정책과 적용한 변환기·매처 |
| 합계 | **31 (7)** | **38 (9)** | **독립 검토 기록 필요 69건** |

저장소 루트에서 Python 3.12 이상으로 실행한다. 네트워크 연결 없이 현재 원장과 표를 검사하고 `build/` 아래에 조회용 CSV를 만든다.

```sh
python3 -m tools.review_coverage --output build/phase10/23/coverage.csv
```

1. `history_problem`이 있으면 그 사유부터 확인한다. 공개 목록을 함께 대조했다면 `recheck`도 본다. 이번에는 [이전 수집본](../advisories/evidence.md)을 다시 사용한 결과 69건 모두 `same`, 재확인 사유 0건이었다. 새 원격 조회 결과는 아니다.
2. `role`과 `line`을 고른다. 현재 `state=pending` 중 `severity=HIGH`인 **16건**부터 배정하고 나머지 53건도 같은 방식으로 진행한다. `role`은 추천 역할이지 배정 기록이 아니다. `condition`과 `check`를 실제 배포 명세에 대조하고 `remaining`에 필요한 근거를 준비한다.
3. `fix_evidence`는 위 표 중 해당 권고의 행(`파일#L줄번호`)이다. `advisory`의 버전 표에서 `range`와 `fixes`를 확인하고, `oss_fixes`는 별도로 대조한다. 예를 들어 [CVE-2026-59331](https://spring.io/security/cve-2026-59331/)은 4.3.2에서 `5.8.29`, Beta-2에서 `6.5.13`이 구독 수정판이다. `7.1.3 / 7.0.9`는 OSS 전환 검토용이지 현재 BOM에 넣을 버전이 아니다.
4. `independent_review=pending`이면 담당자와 다른 검토자가 [같은 계열의 근거와 PR](README.md#담당자와-독립-검토자의-이력)을 확인해야 한다. 상태가 `reviewed`여도 담당자 이력만으로는 바뀌지 않는다. `recorded`는 현재 상태·근거 해시와 맞는 독립 승인 이력이 있다는 뜻일 뿐이다. PR의 실제 승인이나 배포 판단은 별도다.

도구는 조건표와 여섯 표의 후보 행이 `(cve, line)`마다 하나씩인지, 첫 열의 Spring 링크와 마지막 세 열의 구독 수정판·OSS 수정판·정상 업무 확인 자료를 검사한다. 확인 자료는 기재 여부만 본다. [잠금 명세](../artifacts/evidence-lock.json)와 태그·관리 좌표·POM 등 저장소 안의 원장도 대조한다. 표와 원장이 일치해도 원문을 직접 읽은 독립 검토를 대신하지 않는다.

## 바뀐 근거부터 찾기

- **14:40** [Spring 공개 목록](https://spring.io/page-data/security/page-data.json)을 다시 받아 [이전 대조](../advisories/evidence.md)의 정규화본과 비교했다. 두 입력의 SHA-256은 `d8ff425f24fe1aaa97c5513f6a947dc54a4cbbf7a43e736f8be3eea01d239d6c`로 같았다. 기존 38건 중 정정된 구조화 항목은 0건이었다. 4.3.2 **31/31**, Beta-2 **38/38**이 원장과 일치했고 차이·제한·누락, 검토 이력 불일치도 각각 0건이었다. 두 입력 사이에 개별 권고 본문까지 같았다는 뜻은 아니다.
- **14:43** 별도로 두 태그의 루트 POM과 센터 BOM 6개를 HTTPS로 다시 받아 [태그별 해시](../artifacts/releases.csv)와 [POM 해시](../artifacts/poms.csv)에 대조했다. 8개 모두 일치했다. 태그의 인용 줄에 관리 버전이 있고 해당 BOM을 가져오는지 확인한 뒤 [4.3.2](line43.md) **35개**, [Beta-2](line51.md) **45개** 모듈 참조를 각각 BOM의 그룹·이름·버전과 대조했다. 80개는 중복 포함 참조 수다. 아래 CSV 명령은 이 원격 POM 검사를 실행하지 않는다.

새로 수집할 때는 `tools.sync --online`에 **새 경로**를 지정한다. 이미 받은 정규화 JSON이 있으면 첫 명령을 생략한다. `--previous`는 이전 파일을 보관한 경우에만 지정한다. 나머지 명령은 오프라인이다.

```sh
python3 -m tools.sync --online --output build/phase10/23/public-spring.json
python3 -m tools.review_coverage --input build/phase10/23/public-spring.json \
  --previous build/phase9/38/public-spring.json --output build/phase10/23/refresh.csv
python3 -m tools.reviews check
```

`--input`을 지정하면 기본 이력 검사에 공개 목록 대조가 추가된다. 먼저 **`recheck`가 비어 있지 않은 행**을 골라 같은 `(cve, line)`의 `advisory`·`check`와 대조한다. 사유가 여러 개면 모두 확인한다. 9차 대조를 그대로 재현할 때는 첫 명령을 생략하고 `--input build/phase9/38/public-spring.json --previous build/phase8/13/public-spring.json`을 쓴다.

| 열 | 읽는 방법 |
| --- | --- |
| `comparison` | 이번 입력과 원장의 대조 결과다. `same` 일치, `changed` 차이, `limited` 근거 제한, `missing` 식별자 누락이다. 누락은 철회가 아니라 입력 범위·원문 확인 사유다. |
| `differences`, `limited` | 차이는 JSON의 `ledger`와 `spring` 값으로, 대조할 수 없는 항목은 필드명으로 표시한다. 둘이 함께 있으면 `changed`다. 공개일·제품·등급·대표 좌표·공개 수정판은 공통이다. 버전 구간·모듈·수정판은 해당 계열의 `_43` 또는 `_51`만 본다. |
| `revisions` | 이전 입력과 이번 입력에서 위 비교값·근거 제한이 바뀐 필드다. `present`는 한쪽에만 있는 번호다. 이번 값이 원장과 같아도 직전 입력과 달라졌으면 재확인한다. 전체 구간별 변경 전후는 [권고별 대조](../advisories/evidence.md)에서 찾는다. |
| `input_sha256`, `previous_sha256` | 각 정규화 파일의 식별값이다. 이전 해시가 비었으면 이전 입력과 비교하지 않았다. 수집 시각·최신성이나 서명을 보증하지 않는다. |
| `history_problem` | 같은 계열의 마지막 이력과 현재 상태·근거 해시를 대조한 결과다. 불일치하면 `python3 -m tools.reviews history CVE-2026-59331 4.3.2`처럼 해당 번호와 계열을 조회한다. 대기 중인 건에 이력이 없어도 오류가 아니다. |

`recheck`는 **추가 대조 사유**이고 `remaining`은 **현재 상태에 따른 작업**이다. 원문 변경이 발견돼도 과거 상태나 승인을 자동으로 고치지 않는다. [재검토 절차](README.md#다시-검토할-때)를 따른다. CSV 생성 성공은 차이 없음이나 검토 통과가 아니다. 전체 이력 검사에는 `tools.reviews check`를 사용한다.

## 한 건의 근거를 따라가기

`coverage.csv`는 **같은 `(cve, line)`에서 어떤 문서까지 연결되고 무엇이 더 필요한지** [검토 대기열](README.md)과 같은 순서로 보여 준다. 화면의 미완료는 전체에서 `reviewed`만 뺀 수로, 보류를 포함하되 대기와 따로 센다. 독립 검토가 남은 건수와는 다를 수 있다.

1. `advisory`에서 공개 원문을, `runtime_source`에서 [해당 태그의 관리 버전](../compatibility/runtime.csv)을 찾는다. `coordinates`는 모듈마다 버전을 붙인 Maven 좌표다. [권고 원장](../advisories/egov.3.csv)의 계열별 버전 출처가 각 좌표의 [BOM 원문](../compatibility/bom.csv)과 일치해야 `bom_source`로 표시한다. 이는 저장소 안의 값 비교이며 원격 문서의 최신성 검사가 아니다.
2. `check`는 [Framework](framework.csv)·[Security](security.csv)·[Integration](integration.csv) 조건표의 해당 계열 질문이다. 담당자는 필요한 설정 문서·배포 명세에서 확인한 사실과 미확인 사항을 나눈다. `reason`과 `decision_source`는 같은 계열의 상태 기록에서만 가져온다. 빈 출처를 권고나 BOM 주소로 채우지 않는다.
3. `source_relation`으로 담당자가 인용한 문서를 구별한다. `absent`는 기록 없음, `advisory`·`runtime`·`bom`은 위 세 문서 중 하나, `other`는 다른 주소다. `#` 뒤의 절 위치만 빼고 비교하며 원래 링크는 유지한다. **다른 주소가 독립 검토를 증명하지도, 같은 주소가 근거 부족을 뜻하지도 않는다.** 별도 검토자는 원문에서 결론을 직접 대조하고 [해당 변경의 PR](README.md#한-건을-맡고-승인하기)에서 승인 기록을 확인한다.

예를 들어 [CVE-2026-59331](https://spring.io/security/cve-2026-59331/)의 `spring-security-rsocket`은 [4.3.2 태그](https://github.com/eGovFramework/egovframe-runtime/blob/v4.3.2-Final/pom.xml#L82)의 [5.8.16-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/5.8.16-egov.2/spring-security-bom-5.8.16-egov.2.pom)과 [5.1.0-Beta-2 태그](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml#L74)의 [6.5.11-egov.2 BOM](https://maven.egovframe.go.kr/maven/org/springframework/security/spring-security-bom/6.5.11-egov.2/spring-security-bom-6.5.11-egov.2.pom)을 각각 본다. 두 BOM에 좌표가 있어도 RSocket 접속 정책과 기본 인증 변환기 교체 여부는 알 수 없다. 한쪽의 확인 결과를 다른 쪽에 옮기지 않는다.

## `state`와 `remaining`으로 다음 자료 고르기

| 상태 | 확인할 내용 |
| --- | --- |
| `pending` | 상태 행 없음. 해당 계열의 `check`에 대한 대조 결과와 공개 출처를 확보하고 별도 검토자에게 원문 대조를 요청한다. |
| `reviewing` | 기록된 근거로 어디까지 대조했는지 확인하고 남은 질문과 결론을 별도 검토자가 재확인한다. |
| `needs-confirmation` | `reason`에 남은 질문에 대한 공급자의 답변과 적용 계열을 확인할 공개 원문이 필요하다. 기존 인용만으로 종결하지 않는다. |
| `deferred` | 보류 사유와 재검토 조건을 `reason`에서 확인한다. 조건 충족 시 다시 대조한다. 미배정 대기로 돌리거나 완료로 세지 않는다. |
| `reviewed` | 원장상 문서 대조 완료다. 도구는 PR의 독립 승인 여부를 검사하지 않는다. |

출력은 `build/` 아래의 조회용 UTF-8 CSV다. 표 계산기에서는 모든 열을 텍스트로 가져온다. 검증 실패 시 이전 파일을 최신 결과로 쓰지 않는다. 도구는 상태를 추가하거나 승인하지 않으며, 실제 사용·노출·패치 반영이나 공급자의 조치 여부를 판정하지 않는다.

### 2026-12-30 미착수 그룹 재실행

검토 패킷 집계를 다시 돌렸다. 종료 0이며 독립 승인 0건, 계열별 이력 문제 0건으로 기존 기록과 같다. 서명된 배포 결정은 미검증(`not-verified`)이고 HOLD 유지다.
