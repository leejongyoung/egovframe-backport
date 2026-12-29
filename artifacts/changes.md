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

## 실행환경 기술 문의의 게시 파일 대조

`--supplier`는 [기술 문의](../contribution/supplier.md)의 4.3.2·5.1.0 루트 POM 2개와 Validation 0.9·MVC 4.3.2·MVC 5.1.0의 POM·소스 JAR·기본 JAR 9개만 대조합니다. [실행환경 원장](build-inputs.json)의 `runtime_comparisons`에서 해당 11개 URL·크기·SHA-256으로 별도 잠금을 만듭니다. 빠진 기준이 있으면 조회 전에 중단합니다. 기본 관측이나 주간 작업에는 이 대상을 추가하지 않습니다.

보관한 두 관측을 **재조회 없이** 대조하려면 다음과 같이 실행합니다. 캐시와 공식 저장소 관측의 ID를 직접 지정합니다.

```sh
history=build/phase15/supplier
cached=0dfb7eb96d01043e2c7726495e29626018a1a74865b87f7e6b4d29ad844849ab
current=b3d8c5cd09924779fa95fc219ffe290fea135468436f3a5904fa86b9abebb3eb
mise exec python@3.12.16 -- python -B -m tools.maven_changes compare --supplier --paired \
  --history "$history" --before "$cached" "$current"
```

`--paired`는 `--strict`를 따로 쓰지 않아도 엄격하게 판정합니다. `--before`에는 캐시, 뒤에는 공식 저장소 기록만 받습니다. 두 기록의 ID·근거 잠금·URL 목록이 유효해야 하며, 출처를 뒤집거나 행을 누락·추가·중복하면 종료 `2`입니다. 루트 POM과 V43·M43·M51의 파일 종류별로 원장 SHA-256·크기를 양쪽에 각각 대조합니다. 두 기록이 서로 같아도 원장과 다르면 종료 `1`이며, 소스와 기본 JAR의 값을 맞바꿔도 통과하지 않습니다. 불일치 없이 확인 불가만 있으면 종료 `3`입니다.

새 기록이 필요할 때만 앞의 `snapshot` 명령에 `--supplier`와 해당 `--history`를 지정합니다. 캐시는 `--repository build/phase7/center`, 공식 저장소는 `--online`으로 따로 관측합니다.

`--online`은 고정 주소 11개에만 GET을 보냅니다. 캐시와 같은 시점의 파일이라고 가정하지 않습니다. 소스와 기본 JAR은 파일명으로 구분합니다. 잘못된 종류의 JAR을 받으면 변경이 아니라 확인 불가로 표시합니다. 같은 SHA-256에 다른 크기가 기록되면 근거 오류입니다. 전부 같아도 첫 Beta와 Beta-2 중 어느 차수에 같은 `5.1.0` 주소로 게시했는지, 어떤 입력과 명령으로 빌드했는지는 확인되지 않습니다.

### 실행환경 기술 문의 한 건과 두 질문의 내부 대조

위 `history`, `cached`, `current`를 그대로 사용합니다. [기술 문의](../contribution/supplier.md)의 본문만 분리합니다. **HOLD · 미발송**이며, 첫 명령은 새 디렉터리에만 씁니다. 둘째 명령은 지금의 문안·원장·두 관측으로 다시 계산해 기존 파일을 대조합니다.

```sh
packet=build/phase16/01/dispatch
mise exec python@3.12.16 -- python -B -m tools.letter_review --dispatch "$packet" \
  --history "$history" --paired "$cached" "$current"
mise exec python@3.12.16 -- python -B -m tools.letter_review --verify-dispatch "$packet" \
  --history "$history" --paired "$cached" "$current"
```

- `inquiry.md`는 V43 조립 → M43 컴파일 입력(1번), M51 게시 이력(2번)을 묻는 한 문안입니다. `inventory.json`의 `letter`에서 문안 SHA-256을, `questions`의 `requests`에서 각 좌표·파일 종류·URL·바이트·SHA-256을 확인합니다. `reference`의 두 루트 POM은 대조 전용입니다.
- 파일별 `reply_slots`는 [회신 기록](../contribution/supplier.md#실행환경-기술-회신의-오프라인-대조)의 `files[URL][차수]`에 대응합니다. 요청 파일 9개 중 M51 세 파일은 `Beta`와 `Beta-2`를 따로 확인합니다. 관측 해시는 최종 게시본과 대조할 값이지 각 차수의 답변이 아닙니다.
- 두 관측이 서로 같아도 원장과 다르거나 확인할 수 없는 파일이 있으면 중단합니다. 문안을 고쳤거나 목록과 문안이 다른 시점의 것이면 기존 묶음은 보존하고 새 경로에서 다시 검토합니다. 이 검사는 현재 서버·중복 문의·실제 회신·공개 가능 여부를 확인하지 않습니다. 내부 목록은 첨부하지 않으며 [최종 승인](../contribution/approval.md)은 문안 한 건·수신처 한 곳마다 별도로 필요합니다.

## 판정

- 처음에는 네 태그의 원장에 없는 버전을 표시합니다. 이전 목록도 있으면 추가·제외된 버전을 비교합니다. 목록에서 사라진 것이 곧 파일 삭제를 의미하지 않습니다. 버전 집합이 같아도 정렬 순서나 갱신 시각 등 XML 바이트가 달라지면 별도로 표시합니다.
- 고정 POM·JAR은 매번 원장의 SHA-256과 대조합니다. 같은 버전에서 값이 다르면 이전 관측과 같아도 경고합니다. 원래 값으로 돌아온 경우도 두 시점 비교에 표시합니다. 변경 시 두 기록을 보존하고 [배포 근거 확인 절차](integrity.md)로 검토하세요. 해시만으로 변경 이유나 공식 릴리스를 확정할 수 없습니다.
- HTTP 오류, 잘못된 응답, 빈 버전 목록 등은 **확인 불가**입니다. 다른 URL의 파일 대조는 계속합니다. 전부 확인 불가여도 기록을 남기므로 `snapshot`의 성공은 조회 성공이 아니라 기록 저장 성공입니다.
- `compare`는 기본적으로 보고서를 출력하면 `0`입니다. `--strict`에서는 변경·검토 대상이 있으면 `1`, 그 밖에 확인 불가가 있으면 `3`, 둘 다 없으면 `0`입니다. 인자·잠금·보관 기록 오류는 `2`입니다. 확인 불가가 섞인 실행을 새 기준으로 자동 채택하지 마세요.
