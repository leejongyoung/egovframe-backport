# 소스·바이너리 고지 본문 대조

2026-12-29 [귀속 고지 점검표](attribution.md)의 관리 모듈 322개를 다시 조사했습니다. **센터 소스 JAR에서 NOTICE를 찾지 못한 319개**와 **양쪽에 같은 NOTICE가 있지만 제목 버전이 다른 JPA 1개**를 구분해야 합니다. 또한 Integration은 공개판과 같은 종류의 JAR끼리 비교하면 바이너리 74개에서 저작권 연도가 다릅니다. 이 수는 앞의 319개와 중복됩니다. [재배포 검토](permissions.md)는 **322개 모두 보류**입니다.

## 클래스에서 소스와 저작권 고지 찾기 · Phase 13-43

2026-12-29 로컬 원본 대조에서 **322개 중 14개 GAV**는 기본 JAR의 일부 클래스를 소스 JAR의 같은 경로에 연결하지 못했습니다. 이 14개에서 **NOTICE의 저작권 행**은 기본 JAR에서만 발견 8개, 양쪽 미발견 4개, 양쪽 동일 2개입니다. 고지 일치 여부만으로 소스 대응을 판단할 수 없습니다.

`pairs[]`에서 `gav`와 `pom_sha256`, `binary.jar_sha256`, `sources.jar_sha256`을 [검토표](permissions.md)와 먼저 맞춥니다. `tags`는 [잠금 원장](../artifacts/provenance.md)에 기록된 관리 태그이지 소스 커밋이 아닙니다. `correspondence`는 기본 JAR의 클래스 경로에서 파일명만 [클래스 수준 SourceFile 속성](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.7.10)의 값으로 바꾸어 같은 GAV의 소스 경로와 대조한 결과입니다. 같은 파일명이라도 다른 디렉터리·모듈·버전에서 대신 찾지 않습니다.

| 기본 JAR 55,948개 클래스의 분류 | 클래스 | GAV | 먼저 확인할 자료 |
| --- | ---: | ---: | --- |
| `linked_classes` 경로 대응 | 48,896 | 전체에서 집계 | 해당 소스 리비전과 빌드 입력. 내부 클래스 등 여러 클래스가 같은 파일을 가리킬 수 있음 |
| `unlocated` 예상 경로 미발견 | 7,033 | 10 | `binary:trace-source`의 클래스 → 예상 소스 경로별 원본, 코드 이동·생성·인라인 처리 내역과 적용 고지 |
| `no_source_file` 속성 미선언 | 8 | 2 | Security Config `5.8.16-egov.1`·`.2`의 클래스별 생성 근거(`binary:identify-source-file`) |
| `versioned_root_only` 루트에만 동명 경로 | 11 | 2 | Reactor Core 10개·Spring Core 1개. `META-INF/versions/11`·`21`용 소스와 빌드 설정(`binary:trace-release-source`) |

- `unlocated`의 **GAV별 예상 경로**를 중복 없이 세면 3,518건입니다. 클래스 기준 Micrometer StatsD `io/micrometer/shaded/` 아래 6,512개, Spring Core 5.3의 `cglib`·`objenesis` 아래 478개입니다. 나머지 43개는 Context 3개·Data Commons 12개·MongoDB 28개입니다. 경로만으로 외부 코드의 출처나 누락 사유를 확정하지 않습니다.
- 반대로 소스 34,926개 중 33,497개에 경로가 연결됐습니다(`referenced_sources`). 연결되지 않은 `unreferenced` 1,429개는 모두 216개 GAV의 `package-info.java`입니다. 패키지 설명·주석과 클래스 생성 조건부터 봅니다(`sources:verify-package-info`). 다른 파일이면 빌드 포함 범위를 확인합니다(`sources:verify-build-inputs`). 클래스가 사라졌다는 판정이 아닙니다.
- **Data Commons 두 판**은 고지와 저작권 행이 같아도 각각 클래스 6개의 예상 소스 경로 5개가 보이지 않습니다. 반대로 **JPA**는 877개 클래스와 199개 소스 경로가 모두 연결되지만 [NOTICE 제목](#jpa-한-좌표의-원본-식별값)은 양쪽 모두 다른 버전입니다. [파일·선언 대조](pairing.md)나 이 경로 대조는 해당 소스에서 실제로 빌드했다는 증명이 아닙니다.

`pairs[].follow_up`은 **병행 요청**입니다. `binary:`와 `sources:` 각각에서 주 라이선스 사본 확인(`locate-main-license`) 51·282개, NOTICE 위치 또는 비대상 근거(`locate-notice`) 88·319개, 정확한 배포 버전으로 확인되지 않는 제목(`verify-title`) 11·3개입니다. 제목의 `base`·`unparsed`와 실제 `conflict`는 아래처럼 구별합니다. 공개판까지 비교하면 `binary:reconcile-public-notice` 74개에서 변경 근거도 요청합니다. 최상위 `follow_up`은 요청별 GAV 수이며, `correspondence`는 파일·경로 수입니다. 이 결과로 반입·재배포 보류를 해제하지 않습니다.

## 공급자 확인 단위 · Phase 12-48

[공급자 질문과 회신 기준](../contribution/rights-request.md)은 **11차 25묶음 → 고유 GAV → 원본 세 파일 → 배포 형태별 고지** 순으로 읽습니다. 네 태그에서 중복과 POM 전용 BOM을 제외했습니다. 묶음 번호는 `build/phase11/39/review-groups.csv`(SHA-256 `79ee449fee73506a45f6e3b84533f6ce8c791a9075cc60b28660842cc87bf1ad`)의 헤더를 제외한 순번입니다.

[12차 우선순위표](permissions.md)의 **35묶음**은 현행 4.3.2 11묶음·Beta-2 12묶음·이전 태그 전용 12묶음입니다. `build/phase12/41`의 두 표와 대조하니 322개 모두 11차와 같은 GAV·관리 태그·세 파일 해시·양쪽 고지 목록이었습니다. 예를 들어 11차 08은 12차에 Commons `.2`(현행)와 `.1`(이전)로 분리됩니다. `active_lines`와 `priority`는 **검토 순서**를 정합니다. 현행 우선 대조 39개에 대한 회신도 **개별 GAV·세 원본 해시·명시한 형태**에만 연결합니다.

2026-12-29에 캐시의 POM·기본 JAR·소스 JAR **966개**를 각 원장과 대조했습니다. 센터 두 JAR의 경로·종류·원문 `raw_sha256`은 **기본 507건·소스 45건** 모두 11차 표와 맞았습니다. 공개판 비교를 포함해 오프라인에서 다시 계산한 보고서도 10차 `notice-audit.json`과 내용이 같았습니다. 아래 다섯 행은 서로 겹치지 않습니다.

| 번호 | LICENSE 비교 | NOTICE 비교 | GAV | 먼저 필요한 근거 |
| --- | --- | --- | ---: | --- |
| 01–04 | 양쪽 미발견 | 양쪽 미발견 | 51 | 두 형태 각각의 사본·고지 제공 위치 |
| 05–06 | 일부 공통 | 기본 JAR에만 | 2 | SFTP의 JSch 외 주 라이선스와 소스 고지 |
| 07–08 | 동일 | 동일 | 3 | JPA 1개 제목의 근거, Commons 2개의 수정분 표시 |
| 09–22 | 기본 JAR에만 | 기본 JAR에만 | 229 | 소스 배포 시 두 원문 제공 위치 |
| 23–25 | 동일 | 양쪽 미발견 | 37 | 각 형태에 적용할 NOTICE 또는 비대상 근거 |

- `sources-copy`는 `51+2+229=282`개, `binary-copy`는 그중 51개입니다. `supplier-notice`는 소스 NOTICE 미발견 `51+2+229+37=319`개와 **07 한 건**으로 총 320개입니다. 첫 요청(`triage`)이 `supplier-notice`인 37개와 구분합니다.
- 부모 적용 범위는 04·07·08의 4개, 제3자 단서는 05–22의 234개입니다. 공개판과 연도가 다른 기본 JAR 74개는 05·06·09·10입니다. 모두 병행 질문이므로 합산하지 않습니다. 첫 주석과 소스 JAR의 별도 사본도 서로 대체하지 않습니다.

### 보관한 묶음과 원본 다시 연결하기

저장소 루트에서 기존 11차 표와 아래 오프라인 캐시를 읽습니다. 원본을 교체하거나 묶음 번호를 새로 매기지 않습니다. `same`과 `overlap`은 이번 자료에서만 각각 `equal`과 `binary-extra`에 대응합니다.

```sh
mise exec python@3.12.16 -- python - <<'PY'
import csv, hashlib
from collections import Counter, defaultdict
from pathlib import Path
from tools import cache, notice_audit

root = Path("build/phase11/39")
repo = Path("build/phase3/maven")
def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)

def gav(r):
    return ":".join(r[k] for k in ("group", "artifact", "version"))

groups = root / "review-groups.csv"
assert hashlib.sha256(groups.read_bytes()).hexdigest() == "79ee449fee73506a45f6e3b84533f6ce8c791a9075cc60b28660842cc87bf1ad"
members = {}
for n, group in enumerate(rows(groups), 1):
    names = group["members"].split(";")
    assert len(names) == int(group["modules"])
    for name in names:
        assert name not in members
        members[name] = n, group

files = {"pom": ("artifacts/poms.csv", ".pom"), "binary": ("artifacts/checksums.csv", ".jar"),
         "sources": ("upstream/sources.csv", "-sources.jar")}
pins = {s: {gav(r): r["sha256"] for r in rows(path) if r["status"] == "found"}
        for s, (path, _) in files.items()}
findings = defaultdict(set)
for h in rows(root / "source-headers.csv"):
    assert h["sources_sha256"] == pins["sources"][gav(h)]
    findings[gav(h)].add(h["finding"])

current = Path("build/phase12/41")
queue = {}
for g in rows(current / "review-groups.csv"):
    names = g["members"].split(";")
    assert len(names) == int(g["modules"]) and g["tag_check"] == "replayed"
    for name in names:
        assert name not in queue
        queue[name] = g
latest = {}
priorities = Counter()
for r in rows(current / "license-evidence.csv"):
    name = gav(r)
    g = queue.pop(name)
    assert all(r[k] == g[k] for k in g.keys() & r.keys())
    latest[name] = r
    priorities[g["active_lines"], g["priority"]] += 1

pairs = notice_audit.report(repo, Path("build/phase9/15/central"))["pairs"]
by_gav = {p["gav"]: p for p in pairs}
assert len(by_gav) == len(pairs)
labels = {"same": "equal", "overlap": "binary-extra",
          "both-missing": "absent", "binary-only": "binary-only"}
counts = Counter()
for r in rows(root / "license-evidence.csv"):
    name = gav(r)
    n, group = members.pop(name)
    now = latest.pop(name)
    assert all(r[k] == now[k] for k in ("tags", "pom_sha256", "binary_sha256",
                                        "sources_sha256", "binary_texts", "sources_texts"))
    p = by_gav.pop(name)
    assert all(r[k] == group[k] for k in group.keys() & r.keys())
    assert findings.pop(name) == set(group["source_findings"].split(";"))
    for side, (_, suffix) in files.items():
        sha = pins[side][name]
        path = repo / cache.Pin(tuple(name.split(":")), suffix, sha).relative
        with path.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == sha == r[side + "_sha256"]
        if side == "pom":
            continue
        assert sha == p[side]["jar_sha256"]
        texts = Counter(tuple(t.split(":")[:3]) for t in r[side + "_texts"].split(";") if t)
        assert texts == Counter((k, t["path"], t["raw_sha256"])
                                for k in ("license", "notice") for t in p[side][k])
    for kind in ("license", "notice"):
        assert labels[r[kind + "_pair"]] == p["comparison"][kind]
    counts[n, r["license_pair"], r["notice_pair"]] += 1
assert not (members or by_gav or findings or queue or latest)
print(priorities)
for key, count in sorted(counts.items()):
    print(*key, count)
PY
```

캐시·표가 없거나 대조에 실패하면 해당 결과를 사용하지 않습니다. 보관표가 없을 때는 [현행 조사](permissions.md)에서 좌표·원본 해시부터 다시 대조하며, 현행 표의 순서만으로 위 번호를 복원하지 않습니다.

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

### SFTP 두 좌표의 원본 식별값

`org.springframework.integration:spring-integration-sftp`의 두 판은 양쪽 JAR 루트의 `JSCH_LICENSE.txt` 원문 SHA-256이 모두 `4afb520a4a6173d207cc6c456c491b6a149a23c0f1e25d7f012e8671b1023bf3`입니다. 그러나 기본 JAR에만 `META-INF/LICENSE.txt`(`aac73b3148f6d1d7111dbca32099f68d26c644c6813ae1e4f05f6579aa2663fe`)와 `META-INF/notice.txt`가 있습니다. **JSch 원문이 같아도 두 배포나 두 형태를 묶어 답변 처리하지 않습니다.**

| 파일 · SHA-256 | 05 · `5.5.20-egov.2` | 06 · `5.5.20-egov.1` |
| --- | --- | --- |
| [POM](../artifacts/poms.csv) | `fab664b2cd11f52f73e53d4af752ad88069a9a5d19ece76b136775fee467b088` | `6a79959f0725b0ca71e4c2dc0781b1dfb0bba6a1d2c07a0f90e7b9b700528082` |
| [기본 JAR](../artifacts/checksums.csv) | `6096c17bd54b4c48556401fb23a1c1f9b0cf6ea476c359bbfd09c746a630f827` | `5a77695cf162cba60a175b4d1f67a7c664bdc70abbd68372e4183727d258bbf1` |
| [소스 JAR](sources.csv) | `5f7c61562c9d348c14faf020a5a90dd6efaf1e950af012b9f3445fb7b4863e57` | `45616928a89203ec0ebec81f551cfaf305d9ed426ffafdeba5b50de348201916` |
| 기본 JAR의 `META-INF/notice.txt` | `1151d6e602c51a04213c3f41d13e7af9a50bfa7ececbb74524f3d389e82b9da3` | `58802b1daa5ddb8536135f49863dfaa0abc6d12a0f0e47c712fa1a8402ffd04c` |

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
mise exec python@3.12.16 -- python -B -m tools.notice_audit --repository build/phase3/maven \
  --central build/phase9/15/central --output build/phase13/43/notice-audit.json
mise exec python@3.12.16 -- python -B -m unittest discover -s tests -p 'test_notice_audit.py'
```

`--central`을 생략하면 센터 322쌍의 소스 경로와 고지를 대조하되 `integration`과 공개판 관련 요청은 생성하지 않습니다. 지정하면 [Integration 조사](integration.md)와 같은 공개판 BOM 2개·JAR 156개의 경로와 해시 목록을 검증합니다. 두 모드 모두 네트워크에 접속하지 않습니다. 출력은 입력 캐시 밖의 `build/` 아래 JSON으로 지정합니다. 완료는 종료 코드 `0`이며, 입력·대조 실패(`1`) 시 기존 보고서를 사용하지 않습니다.

`summary`는 센터 내부 비교의 종류별 집계이고 `pairs`에는 좌표, 기존 `evidence_gaps`·`component_hints`, 양쪽 JAR 해시, 항목 경로와 본문 원본·정규화 SHA-256, 저작권 행의 출처 종류(`kind`)·행 번호와 행 해시가 남습니다. [본문 조사](notices.md)와 같은 파일명·크기 제한을 적용합니다. 소스 경로는 `.java`·`.kt`·`.groovy`·`.scala`·`.aj` 대상입니다. POM·JAR 조사 불가, 해시 불일치나 클래스 속성 판독 오류는 미발견으로 세지 않고 출력을 중단합니다.

UTF-8 선두 BOM을 제거하고 CRLF·CR을 LF로 바꿉니다. 끝 개행, 공백, 대소문자, 연도, 문장 순서는 그대로 둡니다. 이번 자료에서 정규화로 해시가 바뀐 본문은 없습니다. 저작권 행은 고지 본문에서 `Copyright` 뒤에 선택적 `(c)`·여는 대괄호와 네 자리 연도가 오거나 `©` 뒤에 네 자리 연도가 오는 행 전체를 비교합니다. 소스 코드 머리말이나 연도 없는 표기, 다음 행의 권리자까지 조사한 결과는 아닙니다.

`comparison`은 종류별로 경로·행 번호와 무관하게 해시별 출현 횟수를 비교합니다. 양쪽 미발견은 `absent`, 한쪽만 있으면 `binary-only` 또는 `sources-only`, 양쪽에 있고 모두 같으면 `equal`입니다. 공통분을 빼고 한쪽에만 남으면 `binary-extra` 또는 `sources-extra`, 양쪽에 남으면 `conflict`입니다. 이는 본문 차이의 분류이지 법적 충돌·위반이나 재배포 허가 판정이 아닙니다. 실제 포함 코드와 배포 문서, 수정 표시 및 권리 관계는 322개 모두 별도로 검토합니다.
