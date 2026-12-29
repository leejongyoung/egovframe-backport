# 배포 근거용 로컬 Maven 캐시

[관리 좌표](../artifacts/coordinates.csv)에서 필요한 파일만 골라 **기록된 URL·SHA-256과 일치하는 원본 바이트**를 로컬에 보관합니다. 기본 대상은 [소스 JAR](sources.csv) 322개입니다. `--all`은 [바이너리 JAR](../artifacts/checksums.csv) 322개와 [POM](../artifacts/poms.csv) 334개를 더해 총 978개를 검사합니다. POM 전용 BOM 12개에는 JAR을 요청하지 않습니다.

## 검사와 갱신

저장소 루트에서 Python 3.12 이상으로 실행합니다. macOS·Linux에서 심볼릭 링크가 없는 전용 경로와 하드 링크를 지원하는 파일 시스템을 사용하세요. `--repository`는 필수이며, Maven 기본 캐시를 자동으로 선택하지 않습니다.

```sh
# 한 좌표의 소스만 받거나 기존 파일을 검사합니다.
python3 -m tools.cache --repository build/phase3/maven --fetch io.micrometer:micrometer-commons:1.15.12-egov.2

# 소스 전체를 채웁니다. 필요한 경우에만 POM과 바이너리도 받습니다.
python3 -m tools.cache --repository build/phase3/maven --fetch
python3 -m tools.cache --repository build/phase3/maven --all --fetch

# 오프라인 재검사: 캐시에 쓰지 않습니다.
python3 -m tools.cache --repository build/phase3/maven
python3 -m tools.cache --repository build/phase3/maven --all
```

- 좌표는 `group:artifact:version` 전체가 정확히 일치해야 합니다. 생략하면 네 릴리스의 중복을 제거한 전체 좌표가 대상입니다. BOM 한 건을 지정할 때는 `--all`을 붙입니다.
- **`--fetch`만 네트워크에 접속합니다.** 캐시에 없는 파일에 한해 [공식 Maven 저장소](https://maven.egovframe.go.kr/maven/)의 고정 HTTPS 주소로 요청합니다. 리디렉션을 따르지 않으며 HTTP 200 응답만 검사합니다. `Retry-After`가 없는 502·503·504 응답에는 1초 뒤 한 번만 재시도합니다. 중단 후 같은 명령을 다시 실행하면 기존 파일은 대조만 하고 누락분만 받습니다. 소스와 바이너리를 모두 원하면 처음부터 `--all --fetch` 한 번이면 됩니다.
- `total`은 대상 파일 수, `match`는 기존 일치, `fetched`는 새로 검증·저장한 수, `missing`은 오프라인 누락, `failed`는 불일치·읽기·다운로드 등 실패 수입니다. 종료 코드는 모두 일치하거나 저장되면 `0`, 누락·실패가 있으면 `1`, 인자·좌표·기준 목록 오류는 `2`입니다. 실패한 상대 경로와 사유는 표준 오류로 출력됩니다.

## 검사 범위와 불일치 처리

원본을 순차적으로 읽어 JAR은 64 MiB, POM은 2 MiB로 제한하고 SHA-256을 대조합니다. 바이너리는 기록된 바이트 수도 비교합니다. ZIP 중앙 디렉터리와 로컬 헤더를 확인한 뒤 소스에는 [지원하는 소스 파일](README.md), 바이너리에는 `.class`가 하나 이상 있어야 합니다(빈 항목 제외). 압축 본문은 풀거나 실행하지 않습니다. POM은 [같은 파일의 부모 선언까지](../artifacts/README.md) 참조해 XML의 좌표를 확인합니다.

검사를 통과한 임시 파일만 같은 디렉터리에서 최종 이름으로 공개합니다. 기존 파일은 해시가 다르더라도 교체하지 않습니다. 링크나 `..`가 포함된 경로는 사용하지 마세요. 불일치가 나면 해당 파일을 보존하고 좌표·출처·기록된 해시를 확인하세요. 필요하면 `--repository build/phase3/recheck`처럼 **다른 빈 경로**에 해당 좌표만 `--fetch`로 다시 받아 대조합니다. 차이가 해소되지 않으면 반입을 보류합니다. 캐시 값으로 기준 CSV를 자동 갱신하지 않습니다.

일치는 이 저장소에서 관측한 바이트와 같다는 뜻입니다. 센터 서명, 소스와 바이너리의 빌드 대응, 패치 효과나 재배포 권한을 보장하지 않습니다. 캐시·추출물·개인 경로가 담긴 로그를 커밋하거나 배포하지 마세요.
