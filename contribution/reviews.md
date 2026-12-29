# 문서별 검토와 결정 이력

[검토용 ZIP](package.md)의 다섯 원문과 ZIP 밖의 [README PR 문안](readme-pr.md)·[센터 문의문](center-letter.md)을 각각 검토합니다. **`approved`는 그 문안에 대한 내부 동의입니다.** 센터의 승인이나 외부 제출 허가가 아닙니다. 댓글·PR을 올리거나 자료를 전달하기 전에는 [최종 승인 점검표](approval.md)를 별도로 확인합니다.

## 조회

저장소 루트에서 Python 3.12 이상으로 실행합니다. 문서 경로를 생략하면 일곱 건을 모두 봅니다. 네트워크 요청이나 파일 변경은 없습니다.

```sh
python3 -m tools.document_reviews check
python3 -m tools.document_reviews history
python3 -m tools.document_reviews history contribution/issue-503.md
python3 -m tools.document_reviews check contribution/issue-503.md --require-approved
```

- `check`는 현재 경로·SHA-256·상태를 보여 줍니다. 이력이 없으면 `pending`입니다. **기본 검사는 미승인 문서가 있어도 성공**합니다. 미승인 시 종료 코드 1이 필요하면 `--require-approved`를 붙입니다.
- `history`는 변경 전 결정과 철회된 결정도 기록 순서대로 보여 줍니다. **같은 경로의 마지막 결정 한 건**만 현재 바이트와 대조합니다. 내용이 달라지면 `pending`으로 돌아갑니다. 다른 경로나 더 오래된 결정에서 승인을 가져오지 않습니다. 중간에 새 결정이 없고 바이트를 그대로 복원한 경우에는 마지막 결정과 다시 일치합니다.
- ZIP 원문은 [허용 목록](../tools/submission.py)의 SHA-256과도 일치해야 합니다. 줄바꿈만 바뀌어도 해당 문서의 `check`와 `record`가 실패합니다. [원문 대조 절차](package.md)에 따라 목록을 갱신해도 새 바이트는 다시 검토해야 합니다. PR 문안과 센터 문의문은 ZIP에 넣지 않고 파일 자체의 SHA-256을 대조합니다. 문의문·댓글·PR 문안·패치는 서로 대신 승인할 수 없습니다.

## 사람의 결정 추가

1. `check`로 대상 경로와 SHA-256을 확인하고 검토할 사본의 값을 보관합니다. 원문·링크·공개 범위를 직접 확인합니다. 검토 도중 다른 사람이 편집할 수 있으므로 기록 직전에 다시 계산한 값으로 검토 당시의 값을 대체하지 않습니다.
2. 실제 결정을 내린 사람만 아래 변수에 검토한 SHA-256, 상태, 식별자(64자 이내), 이유(한 줄, 1,024자 이내)를 넣어 **한 문서씩** 기록합니다. `reviewing`은 검토 중, `changes-requested`는 수정 요청, `deferred`는 보류, `approved`는 문안 동의입니다. `pending`은 직접 기록하지 않습니다.

```sh
python3 -m tools.document_reviews record contribution/issue-503.md "$STATE" \
  --sha256 "$REVIEWED_SHA256" --reviewer "$REVIEWER" --reason "$REASON"
```

3. `history`와 `check`로 기록과 현재 상태를 대조합니다. 정정·철회 시 이전 행을 삭제하거나 고치지 않고 새 판단과 이유를 추가합니다. 예를 들어 승인 뒤에 `deferred`를 기록하면 즉시 보류가 됩니다.

[비공개 기록](document-reviews.csv)은 검토 시각(UTC), 경로, 원문 SHA-256, 상태, 검토자, 이유와 직전 기록에 연결한 해시를 보관합니다. 개인정보·인증 정보는 쓰지 않습니다. 이 파일은 ZIP에 넣지 않으며 권고별 `reviews/decisions.csv`와 무관합니다. 연결 해시는 중간 행의 삭제·수정·순서 변경을 점검하지만 서명이 아니며, 검토자의 신원이나 마지막 행 삭제·이력 전체 재작성을 확인할 수 없습니다. 변경 검토 시 신뢰하는 기존 사본과 비교해 끝에만 행이 추가됐는지 확인합니다.
