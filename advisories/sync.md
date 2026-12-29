# Spring 공개 권고 목록 동기화

[Spring 보안 권고 목록](https://spring.io/security/)의 [공개 JSON](https://spring.io/page-data/security/page-data.json) 한 파일을 검토용 JSON으로 변환한다. 원문에 있는 과거 권고도 모두 포함한다. HTML을 수집하거나 개별 권고·수정판을 다운로드하지 않는다. 실행환경과의 대조, 취약 여부 판단, [검토 CSV](README.md) 갱신은 하지 않는다.

## 실행

저장소 루트에서 Python 3.12 이상으로 실행한다. 재현하려면 공개 JSON 원본을 `build/spring-index.json`에 저장하고 같은 파일을 다시 사용한다. `--input`에는 URL이 아닌 로컬 파일 경로를 넣는다.

```sh
python3 -m tools.sync --input build/spring-index.json --output build/advisories.json
```

최신 공개 목록이 필요할 때만 다음 명령을 대신 쓴다. `--online`은 위 고정 주소에만 접속하며 리디렉션을 따르지 않는다. 내려받은 원본은 별도 저장하지 않는다. `--input`과 `--online` 중 정확히 하나를 지정해야 한다.

```sh
python3 -m tools.sync --online --output build/advisories.json
```

출력은 저장소 `build/` 아래의 `.json` 파일로 제한한다. 기본값은 `build/advisories.json`이다. 입력과 같은 경로는 쓸 수 없다. 전체 변환과 임시 파일 기록이 성공해야 기존 출력을 교체한다. 실패 시 종료 상태가 0이 아니므로 기존 파일을 새 결과로 사용하지 않는다.

## 결과 읽기

UTF-8 JSON 배열로, `cve` 오름차순이다. 공개 목록의 `result.data.cves.nodes`에서 각 `fields`를 읽고 `affected` 안의 JSON 문자열을 한 번 더 해석한다.

- `cve`는 대문자 식별자, `published`는 Spring 공개일(`YYYY-MM-DD`), `project`는 프로젝트명, `severity`는 대문자 등급, `advisory`는 Spring 개별 권고 주소다.
- `artifacts`는 대표 모듈 목록이다. `versions`의 각 범위에 별도 `artifacts`가 있으면 그 범위에서만 읽는다. 목록을 합치거나 다른 범위에 복사하지 않는다.
- `introduced`와 `last-affected`는 원문에 있는 경계만 남긴다. `fixes`의 버전과 `availability` 등 세부 값도 원문대로 둔다. 대표 모듈이나 수정판 목록이 없으면 빈 배열로 기록한다. 빈 배열이나 생략된 경계는 안전하다거나 수정판이 없다는 증거가 아니다.

같은 CVE의 정규화 결과가 일치하면 한 번만 기록한다. 내용이 다르면 어느 쪽도 임의로 선택하지 않고 중단한다. 빈 목록, 잘못된 날짜, 손상된 `affected` 등도 오류다. 오류 메시지의 `nodes[n]`은 0부터 시작하는 원본 위치다. 원본과 개별 권고를 대조한 뒤 [수동 갱신 절차](README.md#갱신-절차)를 따른다.
