# 공식 릴리스·공지 변경 추적

[실행환경 릴리스](https://github.com/eGovFramework/egovframe-runtime/releases)와 [웹 예제 릴리스](https://github.com/eGovFramework/egovframe-web-sample/releases)는 저장소별 GitHub Releases 첫 30건을, [센터 공지사항](https://www.egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6)은 고정 공지를 포함한 첫 화면을 비교합니다. 각 항목의 **제목·게시일·URL**만 남깁니다. 조회수나 작성자, 본문, 첨부 파일은 저장하지 않습니다. 상세 링크는 열지 않습니다.

2026-12-29 조회에서는 실행환경 13건, 웹 예제 4건, 공지 13건을 읽었습니다. 예를 들어 [실행환경 v5.1.0 Beta 2](https://github.com/eGovFramework/egovframe-runtime/releases/tag/v5.1.0-Beta-2)와 [센터 배포 공지 1972](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)는 각각 2026-11-17로 표시됩니다. GitHub는 공개일(UTC), 공지는 게시판 작성일 기준입니다. 베타도 포함하며 [개발 브랜치](runtime.md)나 태그만 있는 버전을 릴리스로 간주하지 않습니다.

[예약 작업](../.github/workflows/upstream.yml)은 월요일 07:17 KST 또는 수동으로 실행합니다. 같은 워크플로의 `main` 최근 성공 실행에서 보관 중인 `upstream-observations`가 있으면 목록과 [Maven 관측 기록](../artifacts/changes.md)을 대조합니다. 첫 실행이거나 보관 기한이 지나면 현재 목록을 수집하고 이전 자료가 없다고 표시합니다. 별도 승인 없이 원장이나 저장소 파일을 수정하지 않습니다.

새 비공개 산출물은 30일 보관합니다. `releases.json`은 수집한 목록, `changes.json`은 두 시점이 있을 때만 만드는 차이입니다. 목록 집계와 별도로 `runtime.json`은 [실행환경 트리·태그](runtime.md)를, `notice-drift.json`은 [공지·FAQ 조치 목록](../history/reconciliation.md)을 검토 기준과 대조합니다. 게시판에서 상세 링크를 따라가는 대신 고정 URL 두 곳의 조치 항목만 확인합니다. GitHub 작업 요약에는 원문 대신 개수와 대조 상태를 남깁니다. 항목 변경이나 조회 실패 경고는 사람이 검토하며 원장 수정이나 신규 릴리스 판정을 뜻하지 않습니다.

## 수집과 비교

저장소 루트에서 Python 3.12 이상으로 실행합니다. 최초 실행과 다음 실행에 **서로 다른 파일명**을 사용하세요. 예약 실행은 매번 첫 명령으로 새 파일을 만들고, 지난 성공 실행의 파일을 별도로 내려받은 경우에만 비교합니다.

```sh
python3 -m tools.release_history snapshot --online --output build/releases/current.json
python3 -m tools.release_history compare build/releases/previous.json build/releases/current.json
```

- `snapshot`은 `--online`을 명시해야만 공개 목록 세 곳을 인증 없이 HTTPS GET으로 한 번씩 읽습니다. 리디렉션을 따르지 않으며 응답당 4 MiB까지 받습니다. 목록이 비거나 필요한 항목이 잘못되면 스냅샷을 만들지 않습니다. 오류를 전체 삭제로 처리하지 마세요.
- `build/` 아래 새 `.json` 파일만 만들며 기존 파일을 덮어쓰지 않습니다. 항목을 URL순으로 정렬하고 목록의 SHA-256을 파일에 넣어 표준 출력에도 표시합니다. 조회 시각은 파일명이나 실행 기록으로 관리하세요. 해시는 우발적인 손상 확인용이며 공식 서명은 아닙니다.
- `compare`는 로컬 일반 파일 두 개의 형식과 해시를 확인한 뒤 출처별 JSON 차이를 표준 출력에 씁니다. 네트워크를 쓰지 않습니다. 성공은 `0`, `--strict`를 추가하면 차이가 있을 때만 `1`, 명령 또는 입력·조회 오류는 `2`입니다.
- `added`는 이번 목록에만, `missing`은 이전 목록에만 있는 링크입니다. URL 자체가 바뀌면 두 곳에 나뉘어 표시됩니다. `changed`는 같은 링크의 제목·게시일이 바뀐 경우로 `before`와 `after`를 함께 보여 줍니다. 순서만 바뀌면 차이가 없습니다.

`missing`은 고정 해제나 다음 페이지 이동일 수도 있습니다. 본문만 바뀌거나 수집 사이에 게시됐다 사라진 글은 감지하지 못합니다. 조치 여부는 공식 원문과 [기존 이력](../history/README.md)을 대조해 판단하고, 비교 결과로 기존 원장을 자동 변경하지 마세요.
