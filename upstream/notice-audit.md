# 소스·바이너리 고지 본문 대조

2026-12-29 [귀속 고지 점검표](attribution.md)의 관리 모듈 322개를 다시 조사했습니다. **센터 소스 JAR에서 NOTICE를 찾지 못한 319개**와 **양쪽에 같은 NOTICE가 있지만 제목 버전이 다른 JPA 1개**를 구분해야 합니다. 또한 Integration은 공개판과 같은 종류의 JAR끼리 비교하면 바이너리 74개에서 저작권 연도가 다릅니다. 이 수는 앞의 319개와 중복됩니다. [재배포 검토](permissions.md)는 **322개 모두 보류**입니다.

## 공급자 확인 단위 · Phase 11

[공급자 질문과 회신 기준](../contribution/rights-request.md)은 고지 파일 수가 아니라 **고유 GAV** 기준입니다. 2026-12-29에 [라이선스 표](permissions.md)와 `notice-audit.json`의 좌표·두 JAR 해시·종류별 비교를 맞추고 캐시의 POM·기본 JAR·소스 JAR 966개를 각 원장과, 고지 원문을 항목별 `raw_sha256`과 대조했습니다. 아래 다섯 행은 서로 겹치지 않습니다.

| LICENSE 비교 | NOTICE 비교 | GAV | 먼저 확인할 자료 |
| --- | --- | ---: | --- |
| 기본 JAR에만 | 기본 JAR에만 | 229 | 소스 배포 시 두 원문 제공 위치 |
| 일부 공통 | 기본 JAR에만 | 2 | SFTP의 JSch 외 주 라이선스와 소스 고지 |
| 양쪽 미발견 | 양쪽 미발견 | 51 | 두 배포 형태의 별도 동봉물·제공 경로 |
| 동일 | 양쪽 미발견 | 37 | 적용할 NOTICE 또는 해당 없음의 근거 |
| 동일 | 동일 | 3 | Commons 2개의 수정분 표시, JPA 1개의 제목 근거 |

따라서 소스 NOTICE 미발견은 `229+2+51+37=319`개, 제목 불일치를 더한 `supplier-notice`는 **320개**입니다. 소스의 주 라이선스 사본을 확인할 `sources-copy`는 `229+2+51=282`개로 앞의 319개에 포함됩니다. 아래 명령은 두 표를 만든 뒤 저장소 루트에서 교차표를 다시 계산합니다. `same`과 `overlap`은 이번 자료에서만 각각 `equal`과 `binary-extra`에 대응합니다.

```sh
mise exec python@3.12.16 -- python - <<'PY'
import csv, json
from collections import Counter
from pathlib import Path

root = Path("build/phase10")
with (root / "29/license-evidence.csv").open(encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
pairs = json.loads((root / "30/notice-audit.json").read_text(encoding="utf-8"))["pairs"]
by_gav = {p["gav"]: p for p in pairs}
assert len(by_gav) == len(pairs) == len(rows) == 322
labels = {"same": "equal", "overlap": "binary-extra",
          "both-missing": "absent", "binary-only": "binary-only"}
counts = Counter()
for r in rows:
    p = by_gav.pop(":".join(r[k] for k in ("group", "artifact", "version")))
    for side in ("binary", "sources"):
        assert r[side + "_sha256"] == p[side]["jar_sha256"]
    for kind in ("license", "notice"):
        assert labels[r[kind + "_pair"]] == p["comparison"][kind]
    counts[r["license_pair"], r["notice_pair"]] += 1
print(counts)
PY
```

## 같은 센터 좌표의 바이너리와 소스

231쌍은 바이너리에만 있는 고지 자료가 있습니다. 51쌍에서는 양쪽 모두 대상 파일을 찾지 못했습니다. 나머지 40쌍도 모든 종류의 고지가 일치한 것은 아닙니다.

| 근거(각 행 322쌍) | 양쪽 동일 | 바이너리에만 존재 | 공통분 외 바이너리 추가 | 양쪽 미발견 | 양쪽에 서로 다른 잔여분 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LICENSE 계열 | 40 | 229 | 2 | 51 | 0 |
| NOTICE 계열 | 3 | 231 | 0 | 88 | 0 |
| LICENSE·NOTICE 전체의 연도 있는 저작권 행 | 3 | 229 | 2 | 88 | 0 |
| 그중 NOTICE에서만 찾은 저작권 행 | 3 | 231 | 0 | 88 | 0 |

소스에만 있거나 소스 쪽에 추가된 경우는 모두 0쌍입니다. 저작권 행은 바이너리 469행(그중 NOTICE 266행), 소스 5행(그중 NOTICE 3행)입니다. 행별 건수를 더하면 같은 좌표가 중복됩니다.

- Integration SFTP `5.5.20-egov.1`·`.2`는 `JSCH_LICENSE.txt`가 공통이지만 바이너리에 별도 LICENSE와 NOTICE가 있습니다. 소스에서 찾은 JSch 저작권 행을 모듈의 NOTICE 근거로 세지 않습니다. 전체 저작권 행(`copyright`)에서는 바이너리 추가, NOTICE 내 저작권 행(`notice_copyright`)에서는 바이너리에만 존재합니다.
- 37쌍은 LICENSE만 일치하고 NOTICE와 저작권 행은 양쪽 미발견입니다. 세 종류가 모두 일치한 것은 Data Commons `2.7.18-egov.1`·`.2`와 Data JPA `3.5.13-egov.2`입니다. 이 중 JPA의 양쪽 NOTICE는 **2.7 M2**를 가리킵니다. 두 본문이 같아도 배포 버전과 맞지 않을 수 있어 공급자 확인이 필요합니다.

## NOTICE 제목과 배포 버전

같은 JAR 쌍의 본문 일치 여부와 별개로, 각 NOTICE의 첫 행 끝에서 버전을 읽어 [관리 좌표](../artifacts/coordinates.csv)의 버전과 대조합니다. `title_versions`는 제목별 건수이며 `absent`만 파일이 없는 JAR 수입니다. 이번에는 각 JAR에 NOTICE가 최대 한 개입니다.

| `version_check` 또는 미발견 | 바이너리 | 소스 | 판독 |
| --- | ---: | ---: | --- |
| `exact` | 223 | 0 | `-egov.N`까지 일치 |
| `base` | 2 | 2 | Data Commons의 기본 버전만 일치. 센터 수정분 표시는 별도 확인 |
| `conflict` | 1 | 1 | 같은 JPA 좌표의 두 파일. 기대 `3.5.13-egov.2`, 관측 `2.7 M2` |
| `unparsed` | 8 | 0 | Micrometer 제목에 판독 가능한 버전이 없음 |
| `absent` | 88 | 319 | 대상 파일 미발견 |

첫 행 끝에서 공백 뒤 숫자 두세 부분을 점으로 이은 버전과 선택적인 `-egov.N`·` M숫자`를 읽습니다. 뒤에 괄호로 표기된 숫자·점 형식의 릴리스 계열은 비교하지 않습니다. 다른 행의 구성 요소 번호로 보완하지 않습니다. `title_version`은 읽은 버전이고 빈 값은 미판독입니다. 제목의 제품명이나 대상 코드까지 확인한 결과는 아닙니다.

### JPA 한 좌표의 원본 식별값

`org.springframework.data:spring-data-jpa:3.5.13-egov.2`의 두 JAR 루트 `notice.txt` 첫 행은 모두 `Spring Data JPA 2.7 M2 (2021.2.0)`, 둘째 행은 `Copyright (c) [2011-2019] Pivotal Software, Inc.`입니다. 경로와 원본 바이트가 같습니다. 버전 표기가 다른 원인이나 실제 포함된 코드의 버전은 이 두 행으로 판정하지 않습니다.

| 센터 파일 | SHA-256 |
| --- | --- |
| [POM](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2.pom) | `44e713b35fbde2ff16944568d3ec59cc5cc4968aa6d1e0c379d00fcc161fbefc` |
| [기본 JAR](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2.jar) | `3e5c4052972a459c48e175eb9a6608b88bbd91a947a2049a8ec866b2ced203af` |
| [소스 JAR](https://maven.egovframe.go.kr/maven/org/springframework/data/spring-data-jpa/3.5.13-egov.2/spring-data-jpa-3.5.13-egov.2-sources.jar) | `d8184ab081762d66d2adbb771cbb810502b6696f693e8de8967ffdb674f76740` |
| 각 `notice.txt` | `fcd558a5cc07c4536c46bb383405ec5d8c9cfd71d6ddbc7e40230bb82ef1c069` |

## Integration 공개판과 같은 종류의 JAR 대조

2026-12-29 [공개 5.5.20](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/5.5.20/spring-integration-bom-5.5.20.pom)·[공개 6.5.10](https://repo.maven.apache.org/maven2/org/springframework/integration/spring-integration-bom/6.5.10/spring-integration-bom-6.5.10.pom)의 [고정한 비교 자료](integration.md)를 사용했습니다. 공개 모듈 78개를 각각 센터 1·2차와 비교한 156건입니다. 공개판은 비교 기준이며 센터 수정의 원본으로 확정한 것은 아닙니다.

| 기본 버전 | 센터 좌표 수 | 바이너리 NOTICE | 바이너리 NOTICE의 저작권 행 |
| --- | ---: | --- | --- |
| `5.5.20` | 74 | 제목 버전 외에도 차이(`conflict`) | Pivotal의 연도가 공개 `2009-2023` → 센터 `2009-2026` |
| `6.5.10` | 82 | 제목 버전만 다름(`title-version-only`) | 동일(`equal`) |

바이너리 LICENSE는 156건 모두 같습니다. **소스 NOTICE는 공개판과 센터판 모두 156건 미발견**입니다. 따라서 공개 소스에 있던 파일이 센터 소스에서 빠졌다는 근거가 아닙니다. 소스 LICENSE와 그 안의 저작권 행은 SFTP 2건만 양쪽에 있고 동일합니다. 나머지 154건은 양쪽 미발견입니다. 연도 변경은 공급자에게 수정 근거와 해당 버전의 배포 고지를 요청할 단서입니다. 원문을 임의로 교체하지 않습니다.

`integration.public`에 공개 좌표별 JAR·본문·행 근거를 한 번씩 기록합니다. `pairs[].integration.public_gav`로 비교 대상을 찾고 `binary`·`sources`별 결과를 `integration.summary`와 대조합니다. 분류는 공개판 대비 센터판의 출현 횟수 기준입니다.

- `absent`는 양쪽 미발견, `equal`은 양쪽에서 발견하고 동일한 경우입니다. 공통분 외에 공개판에만 남으면 `missing`, 센터판에만 남으면 `additional`, 양쪽에 다른 잔여분이 있으면 `conflict`입니다.
- NOTICE가 서로 다르면 **제목 버전이 해당 센터 버전과 정확히 맞는 경우에만** 그 버전을 기본 버전으로 바꾼 비교용 해시(`base_title_sha256`)로 잔여분을 재분류합니다. 이때만 같아지면 `title-version-only`입니다. 제목의 다른 글자, 본문 속 버전, 연도, 저작권 행은 바꾸지 않습니다. 기존 본문 해시와 센터 내부 비교에는 이 예외를 적용하지 않습니다.

## 오프라인 재현

```sh
python3 -m tools.notice_audit --repository build/phase3/maven \
  --central build/phase9/15/central --output build/phase10/30/notice-audit.json
python3 -m unittest discover -s tests -p 'test_notice_audit.py'
```

`--central`을 생략하면 센터 322쌍과 제목 버전만 대조하고 `integration`을 생성하지 않습니다. 지정하면 [Integration 조사](integration.md)와 같은 공개판 BOM 2개·JAR 156개의 경로와 해시 목록을 검증합니다. 두 모드 모두 네트워크에 접속하지 않습니다. 출력은 입력 캐시 밖의 `build/` 아래 JSON으로 지정합니다.

`summary`는 센터 내부 비교의 종류별 집계이고 `pairs`에는 좌표, 기존 `evidence_gaps`·`component_hints`, 양쪽 JAR 해시, 항목 경로와 본문 원본·정규화 SHA-256, 저작권 행의 출처 종류(`kind`)·행 번호와 행 해시가 남습니다. [본문 조사](notices.md)와 같은 파일명·크기 제한을 적용합니다. JAR 조사 불가나 해시 불일치는 미발견으로 세지 않고 출력을 중단합니다. 실패 시 이전 파일을 사용하지 마세요.

UTF-8 선두 BOM을 제거하고 CRLF·CR을 LF로 바꿉니다. 끝 개행, 공백, 대소문자, 연도, 문장 순서는 그대로 둡니다. 이번 자료에서 정규화로 해시가 바뀐 본문은 없습니다. 저작권 행은 고지 본문에서 `Copyright` 뒤에 선택적 `(c)`·여는 대괄호와 네 자리 연도가 오거나 `©` 뒤에 네 자리 연도가 오는 행 전체를 비교합니다. 소스 코드 머리말이나 연도 없는 표기, 다음 행의 권리자까지 조사한 결과는 아닙니다.

`comparison`은 종류별로 경로·행 번호와 무관하게 해시별 출현 횟수를 비교합니다. 양쪽 미발견은 `absent`, 한쪽만 있으면 `binary-only` 또는 `sources-only`, 양쪽에 있고 모두 같으면 `equal`입니다. 공통분을 빼고 한쪽에만 남으면 `binary-extra` 또는 `sources-extra`, 양쪽에 남으면 `conflict`입니다. 이는 본문 차이의 분류이지 법적 충돌·위반이나 재배포 허가 판정이 아닙니다. 실제 포함 코드와 배포 문서, 수정 표시 및 권리 관계는 322개 모두 별도로 검토합니다.
