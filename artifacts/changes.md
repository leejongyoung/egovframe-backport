# 공식 Maven 배포 변경 감지

[실행환경 태그별 관리 좌표](provenance.md)와 [공식 Maven 저장소](https://maven.egovframe.go.kr/maven/)에서 관측한 파일을 구분합니다. 버전 목록이 바뀌었는지, **같은 버전의 배포 파일 바이트가 바뀌었는지**를 따로 확인합니다. 원장과 [근거 잠금](integrity.md)은 수정하지 않습니다.

## 관측 범위

- `spring-framework-bom`, `spring-security-bom`, `spring-integration-bom`, `spring-batch-bom`, `spring-core`의 `groupId:artifactId`별 `maven-metadata.xml` 5개
- `4.3.2`와 `5.1.0-Beta-2`에서 관리하는 [BOM POM](poms.csv) 7개와 대표 [spring-core JAR](checksums.csv) 2개

`--online`일 때만 고정된 공식 HTTPS 주소별로 GET을 한 번씩 보냅니다(현재 총 14회). 디렉터리 탐색, 리다이렉트, 재시도, 새 버전 자동 다운로드는 하지 않습니다. XML은 2 MiB, 대표 JAR은 4 MiB가 상한입니다. 전체 모듈이나 서비스에 설치된 파일을 검사하는 절차가 아닙니다.

## 관측과 비교

저장소 루트에서 Python 3.12 이상으로 실행합니다. 첫 실행은 원장과 대조합니다.

```sh
history=build/phase5/maven-changes
after=$(python3 -m tools.maven_changes snapshot --history "$history" --online)
python3 -m tools.maven_changes compare --history "$history" "$after" > "$history/report.md"
```

다음 실행에서는 이전 ID를 지정하면 원장 대조에 두 시점의 차이도 추가됩니다. 다른 작업 환경에서 실행한다면 이전 ID와 해당 `<ID>.json`을 함께 보관·복원하세요.

```sh
before=$after
after=$(python3 -m tools.maven_changes snapshot --history "$history" --online)
python3 -m tools.maven_changes compare --history "$history" --before "$before" "$after" --strict
```

네트워크 없이 [기존 캐시](../upstream/cache.md)만 읽으려면 `--online` 대신 `--repository build/phase3/maven`을 사용합니다. 버전 목록은 해당 모듈 디렉터리의 `maven-metadata.xml`만 읽습니다. 로컬 누락은 서버의 파일 부재가 아니며 캐시 대조만으로 현재 배포 상태를 판단할 수 없습니다.

`<ID>.json`에는 출처 구분, 근거 잠금 ID, URL별 SHA-256·크기와 정렬한 버전 목록 또는 확인 실패 사유를 기록합니다. 원본 JAR과 POM은 저장하지 않습니다. ID는 기록 자체의 SHA-256입니다. 같은 내용은 같은 ID를 재사용하고 손상된 기록은 덮어쓰지 않습니다. 실행 시각과 순서는 별도로 실행 결과에 남기세요. 비교는 오프라인이며 잠금이나 관측 범위가 다르면 중단합니다.

[주간 작업](../.github/workflows/upstream.yml)에서 `upstream-observations`의 `maven-id.txt`, `<ID>.json`과 `maven.md`를 함께 내려받을 수 있습니다. 원장과의 대조는 매번 수행하고, 같은 잠금의 이전 기록이 있을 때만 관측 간 차이도 봅니다. 확인 불가는 경고로 표시합니다. 작업 성공이 모든 URL의 응답 성공이나 새 기준 승인을 의미하지 않습니다.

2026-12-29 조회에서 고정 POM 7개·JAR 2개는 원장과 일치했고 버전 목록 5개는 HTTP 404였습니다. 따라서 이 관측만으로는 신규 버전 유무를 판단할 수 없습니다. 공개 시점은 [릴리스 및 공지](../upstream/releases.md)와 함께 확인합니다.

## 판정

- 처음에는 네 태그의 원장에 없는 버전을 표시합니다. 이전 목록도 있으면 추가·제외된 버전을 비교합니다. 목록에서 사라진 것이 곧 파일 삭제를 의미하지 않습니다. 버전 집합이 같아도 정렬 순서나 갱신 시각 등 XML 바이트가 달라지면 별도로 표시합니다.
- 고정 POM·JAR은 매번 원장의 SHA-256과 대조합니다. 같은 버전에서 값이 다르면 이전 관측과 같아도 경고합니다. 원래 값으로 돌아온 경우도 두 시점 비교에 표시합니다. 변경 시 두 기록을 보존하고 [배포 근거 확인 절차](integrity.md)로 검토하세요. 해시만으로 변경 이유나 공식 릴리스를 확정할 수 없습니다.
- HTTP 오류, 잘못된 응답, 빈 버전 목록 등은 **확인 불가**입니다. 다른 URL의 파일 대조는 계속합니다. 전부 확인 불가여도 기록을 남기므로 `snapshot`의 성공은 조회 성공이 아니라 기록 저장 성공입니다.
- `compare`는 기본적으로 보고서를 출력하면 `0`입니다. `--strict`에서는 변경·검토 대상이 있으면 `1`, 그 밖에 확인 불가가 있으면 `3`, 둘 다 없으면 `0`입니다. 인자·잠금·보관 기록 오류는 `2`입니다. 확인 불가가 섞인 실행을 새 기준으로 자동 채택하지 마세요.
