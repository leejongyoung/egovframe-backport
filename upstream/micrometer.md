# Micrometer 배포 파일의 리비전과 공개 태그 대조

2026-12-29 KST 기준, **8개 좌표 모두 POM·소스 JAR·바이너리 JAR의 리비전 선언이 서로 같지만, 공개 릴리스 태그의 커밋과 일치하는 좌표는 없습니다.** 선언된 세 리비전은 POM이 가리키는 공개 저장소에서 커밋을 확인하지 못했습니다. 8개 모두 수정 소스와 배포 바이너리의 대응은 미확인입니다.

## 공개 저장소 조회 결과

[센터 POM의 SCM](../artifacts/poms.csv)은 Micrometer 6개와 Tracing 2개가 서로 다른 저장소를 가리킵니다. 8개 모두 `scm/tag`가 없어 버전에서 `-egov.2`를 뺀 공개판을 **비교 기준**으로만 골랐습니다. 아래 태그는 실행환경 태그나 센터의 분기점이 아닙니다.

| 공개 릴리스 | 태그가 가리킨 커밋 SHA | 센터 배포 파일의 선언값 (공개 커밋 조회) | 좌표 수 |
|---|---|---|---:|
| [Micrometer v1.9.17](https://github.com/micrometer-metrics/micrometer/releases/tag/v1.9.17) | [`e487c85ac8079dffe0666381631a056ed734f3be`](https://github.com/micrometer-metrics/micrometer/commit/e487c85ac8079dffe0666381631a056ed734f3be) | [`8ce5d12994f6bf306bb78bccd5e6e7a734a314ff` · 404](https://github.com/micrometer-metrics/micrometer/commit/8ce5d12994f6bf306bb78bccd5e6e7a734a314ff) | 2 |
| [Micrometer v1.15.12](https://github.com/micrometer-metrics/micrometer/releases/tag/v1.15.12) | [`dc2e5e2ea33a41a271b4b40e796ef39f1ed056af`](https://github.com/micrometer-metrics/micrometer/commit/dc2e5e2ea33a41a271b4b40e796ef39f1ed056af) | [`d2178193ab7d70dcdaa7f2759b48d8d5a7b1ace3` · 404](https://github.com/micrometer-metrics/micrometer/commit/d2178193ab7d70dcdaa7f2759b48d8d5a7b1ace3) | 4 |
| [Tracing v1.5.12](https://github.com/micrometer-metrics/tracing/releases/tag/v1.5.12) | [`3160b19bcd7438e7176537998275f6fbbe427f3c`](https://github.com/micrometer-metrics/tracing/commit/3160b19bcd7438e7176537998275f6fbbe427f3c) | [`9e1e4472d6aeb808bf66d635b2dbc0682549d82b` · 404](https://github.com/micrometer-metrics/tracing/commit/9e1e4472d6aeb808bf66d635b2dbc0682549d82b) | 2 |

공개 릴리스 페이지의 커밋 링크와 `git ls-remote` 결과가 일치했습니다. 같은 저장소에서 태그 커밋 페이지는 HTTP 200, 선언값으로 조회한 페이지는 HTTP 404였습니다. **404는 해당 공개 URL에서 확인하지 못했다는 뜻**입니다. 다른 저장소의 존재 여부, 변경 내용이나 패치 적용 여부는 판단할 수 없습니다.

## 좌표별 원본

[관리 좌표](../artifacts/coordinates.csv)별로 [POM](../artifacts/poms.csv)·[소스](sources.csv)·[바이너리](../artifacts/checksums.csv)의 SHA-256과 캐시 24개가 일치했습니다. 각 POM의 `properties/nebula_Full_Change`와 두 JAR의 `META-INF/MANIFEST.MF` 주 섹션 `Full-Change`가 위 표의 같은 태그 행에 적힌 선언값입니다.

| 실행환경 태그 | GAV | 센터 원본 | 대조한 공개 태그 |
|---|---|---|---|
| `v4.3.2-Final` | `io.micrometer:micrometer-core:1.9.17-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.9.17-egov.2/micrometer-core-1.9.17-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.9.17-egov.2/micrometer-core-1.9.17-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.9.17-egov.2/micrometer-core-1.9.17-egov.2.jar) | `v1.9.17` |
| `v4.3.2-Final` | `io.micrometer:micrometer-registry-statsd:1.9.17-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-registry-statsd/1.9.17-egov.2/micrometer-registry-statsd-1.9.17-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-registry-statsd/1.9.17-egov.2/micrometer-registry-statsd-1.9.17-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-registry-statsd/1.9.17-egov.2/micrometer-registry-statsd-1.9.17-egov.2.jar) | `v1.9.17` |
| `v5.1.0-Beta-2` | `io.micrometer:micrometer-commons:1.15.12-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-commons/1.15.12-egov.2/micrometer-commons-1.15.12-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-commons/1.15.12-egov.2/micrometer-commons-1.15.12-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-commons/1.15.12-egov.2/micrometer-commons-1.15.12-egov.2.jar) | `v1.15.12` |
| `v5.1.0-Beta-2` | `io.micrometer:micrometer-core:1.15.12-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-core/1.15.12-egov.2/micrometer-core-1.15.12-egov.2.jar) | `v1.15.12` |
| `v5.1.0-Beta-2` | `io.micrometer:micrometer-observation:1.15.12-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-observation/1.15.12-egov.2/micrometer-observation-1.15.12-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-observation/1.15.12-egov.2/micrometer-observation-1.15.12-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-observation/1.15.12-egov.2/micrometer-observation-1.15.12-egov.2.jar) | `v1.15.12` |
| `v5.1.0-Beta-2` | `io.micrometer:micrometer-registry-statsd:1.15.12-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-registry-statsd/1.15.12-egov.2/micrometer-registry-statsd-1.15.12-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-registry-statsd/1.15.12-egov.2/micrometer-registry-statsd-1.15.12-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-registry-statsd/1.15.12-egov.2/micrometer-registry-statsd-1.15.12-egov.2.jar) | `v1.15.12` |
| `v5.1.0-Beta-2` | `io.micrometer:micrometer-tracing:1.5.12-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing/1.5.12-egov.2/micrometer-tracing-1.5.12-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing/1.5.12-egov.2/micrometer-tracing-1.5.12-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing/1.5.12-egov.2/micrometer-tracing-1.5.12-egov.2.jar) | `v1.5.12` |
| `v5.1.0-Beta-2` | `io.micrometer:micrometer-tracing-bridge-brave:1.5.12-egov.2` | [POM](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing-bridge-brave/1.5.12-egov.2/micrometer-tracing-bridge-brave-1.5.12-egov.2.pom) · [소스](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing-bridge-brave/1.5.12-egov.2/micrometer-tracing-bridge-brave-1.5.12-egov.2-sources.jar) · [바이너리](https://maven.egovframe.go.kr/maven/io/micrometer/micrometer-tracing-bridge-brave/1.5.12-egov.2/micrometer-tracing-bridge-brave-1.5.12-egov.2.jar) | `v1.5.12` |

## 다시 대조하기

저장소 루트에서 위 8개 GAV의 [검증 캐시](cache.md)를 준비합니다. 누락분은 `python3 -m tools.cache --repository build/phase3/maven --all --fetch GAV`로 좌표별로 받습니다. 다음은 네트워크 없이 [출처 목록](origins.csv)과 대조합니다.

```sh
python3 - <<'PY'
import csv
from pathlib import Path
from tools import phase2, reproducibility

repo = Path('build/phase3/maven').resolve()
tags = phase2.releases(Path('artifacts/releases.csv'))
pins = phase2.coordinates(Path('artifacts/coordinates.csv'), tags)
tables = {s: phase2.evidence(phase2.ROOT, s, pins) for s in phase2.EVIDENCE}
with open('upstream/origins.csv', encoding='utf-8', newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['group'] == 'io.micrometer']
expected = {k for k in pins if k[0] == 'io.micrometer'}
assert len(rows) == len(expected) == 8
for row in rows:
    gav = tuple(row[k] for k in phase2.GAV)
    expected.remove(gav)
    actual = reproducibility.module(repo, gav, tables)
    for field in ('pom_check', 'source_check', 'jar_check', 'revision_check'):
        assert actual[field] == 'match', (gav, field, actual[field])
    for field in ('pom_revision', 'source_revision', 'jar_revision'):
        assert actual[field] == row[field], (gav, field)
    print(':'.join(gav), tables['.pom'][gav]['scm'], actual['pom_revision'])
PY
```

공개 태그와 커밋은 별도로 조회합니다. `^{}` 행이 있으면 태그 객체 대신 그 행의 커밋을 비교합니다. `curl`은 선언값, 공개 태그 커밋 순으로 HTTP 상태를 표시합니다. 요청 실패나 접근 제한은 404로 세지 않습니다.

```sh
while read -r project tag declared released; do
  url="https://github.com/micrometer-metrics/$project"
  git ls-remote --exit-code --tags "$url.git" "refs/tags/$tag" "refs/tags/$tag^{}"
  for sha in "$declared" "$released"; do
    curl -sSL --max-time 15 -o /dev/null -w '%{http_code} %{url_effective}\n' "$url/commit/$sha"
  done
done <<'REFS'
micrometer v1.9.17 8ce5d12994f6bf306bb78bccd5e6e7a734a314ff e487c85ac8079dffe0666381631a056ed734f3be
micrometer v1.15.12 d2178193ab7d70dcdaa7f2759b48d8d5a7b1ace3 dc2e5e2ea33a41a271b4b40e796ef39f1ed056af
tracing v1.5.12 9e1e4472d6aeb808bf66d635b2dbc0682549d82b 3160b19bcd7438e7176537998275f6fbbe427f3c
REFS
```

같은 값을 세 번 기록해도 독립적인 빌드 증거는 아닙니다. [소스 대응 확인](origins.md)에는 센터가 사용한 저장소·고정 커밋, 기준판과의 차이 및 미커밋 변경 유무, 빌드 입력·명령과 두 JAR의 SHA-256을 연결하는 [빌드 기록](../artifacts/reproducibility.md)이 필요합니다. 여기서는 재빌드하지 않았습니다.
