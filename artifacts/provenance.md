# 네 릴리스에서 관리 좌표 다시 확인하기

기준은 [실행환경 저장소](https://github.com/eGovFramework/egovframe-runtime)의 루트 `pom.xml`이다. [releases.csv](releases.csv)는 각 태그의 커밋과 원본 바이트의 SHA-256을 고정한다. `dependencyManagement`에서 `-egov.1` 또는 `-egov.2`가 붙은 직접 관리 항목과 import한 같은 계열 BOM의 관리 항목을 모았다. Maven 전체 의존성 그래프나 서버 설치 목록이 아니다.

| 태그 | 루트 POM | BOM | 모듈 | 그중 egov.1 |
| --- | --- | ---: | ---: | ---: |
| v4.3.1-Final | [5454aa0](https://github.com/eGovFramework/egovframe-runtime/blob/5454aa0501e17b2683617d5f80e60d9ece67e0c3/pom.xml) | 3 | 81 | 81 |
| v4.3.2-Final | [34c80d0](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml) | 3 | 84 | 1 |
| v5.1.0-Beta | [cd9938f](https://github.com/eGovFramework/egovframe-runtime/blob/cd9938f5471a0f17afc8fbb234b15703f1d8f918/pom.xml) | 2 | 61 | 61 |
| v5.1.0-Beta-2 | [617153f](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml) | 4 | 99 | 5 |

같은 `group:artifact:version`(GAV)은 [coordinates.csv](coordinates.csv)에 한 번만 두고 태그를 `;`로 연결한다. MongoDB 1개와 Spring AI 모듈 2개가 두 태그에서 같은 버전이다. 따라서 태그별 모듈 수를 단순 합산한 325개가 아니라 **322개 모듈 좌표와 BOM 12개**다. `egov.2` 차수에서도 이전 버전이 남아 있으므로 접미사만으로 태그를 추정하지 않는다.

## 검사 절차

저장소 루트에서 `python3 -m tools.phase2 check`를 실행하면 태그별 버전 충돌, [기존 핵심 BOM](../compatibility/bom.csv)과의 관계, 세 증거 목록의 좌표 누락·중복, 파일 종류에 맞는 공식 URL, 확인 상태와 해시·크기의 일관성을 검사한다. 이 단계는 네트워크를 사용하지 않고, 실제 파일을 다시 해시하지 않는다.

원본에서 목록을 독립적으로 대조하려면 다음 두 입력을 **원본 바이트 그대로** `build/release-poms/`에 둔다. 웹페이지 HTML이나 브라우저가 렌더링한 XML 텍스트는 원본이 아니다.

1. `releases.csv` 각 커밋의 `https://raw.githubusercontent.com/eGovFramework/egovframe-runtime/<commit>/pom.xml`을 `<tag>.xml`로 저장한다.
2. [poms.csv](poms.csv)에서 `artifact`가 `-bom`으로 끝나는 행의 `url`을 열어 원래 파일명 `<artifact>-<version>.pom`으로 저장한다. Maven 캐시의 동일한 파일도 쓸 수 있다.

```sh
python3 -m tools.phase2 check --inputs build/release-poms
```

검사는 두 종류의 원본 SHA-256을 먼저 비교하고, 메타데이터에서 다시 읽은 **좌표별 태그 집합 전체**가 기록과 다르면 중단한다. 이 파서는 위 네 릴리스의 직접 속성 참조와 단일 단계 BOM import 전용이다. 부모 상속·프로필·중첩 BOM을 쓰는 새 태그는 별도 검토한다. 새 태그 추가 시 기존 SHA-256을 덮어쓰지 말고 태그와 증거 목록, 기준선 및 SBOM 차이를 함께 검토한다.

바이너리 검사는 [JAR 대조](checksums.md), 소스 분류와 권리 검토는 [소스 현황](../upstream/README.md) 참조. 해시는 관측한 파일의 동일성을 확인하는 값이지 공급자의 서명이나 재배포 허가가 아니다.
