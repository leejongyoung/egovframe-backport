# 배포 근거 잠금과 검증 빌드 영수증

[잠금 명세](evidence-lock.json)는 검토자가 채택한 공개 자료의 **관측값**을 고정한다. 이 저장소의 비공식 기록이며, 공급자 서명이나 배포 승인서가 아니다. 두 자료를 구분한다.

- **잠금 명세**: 원본을 조사해 작성한 CSV와 실행환경 태그별 루트 POM의 기준값이다. 현재 빌드가 선택한 라이브러리 목록이 아니다.
- **빌드 영수증**: 한 계열의 Maven 시험 클래스 경로에서 만든 [검증 SBOM](../sbom/README.md)을 위 기준과 비교한 결과다. 운영 설치 상태, 패치 효과, 테스트 통과나 재배포 권한을 증명하지 않는다.

## 1. 기준값 확인

저장소 루트에서 Python 3.12 이상으로 실행한다. 모든 명령은 오프라인이며 파일을 내려받지 않는다.

```sh
python3 -m tools.provenance check
```

`files`에는 [릴리스](releases.csv), [관리 좌표](coordinates.csv), [POM](poms.csv), [바이너리](checksums.csv), [소스](../upstream/sources.csv), [실행환경](../compatibility/runtime.csv), [핵심 BOM](../compatibility/bom.csv) **7개 파일 전체**의 SHA-256과 바이트 수를 둔다. 줄바꿈만 바뀌어도 다르다. `releases`는 `v4.3.1-Final`, `v4.3.2-Final`, `v5.1.0-Beta`, `v5.1.0-Beta-2`의 실행환경 커밋, 그 커밋에 고정한 루트 POM URL, SHA-256과 바이트 수다. 공지 판단, 검토 상태, 로컬 캐시와 생성한 SBOM은 이 명세에 넣지 않는다.

기본 검사는 CSV를 다시 해시하고 태그·관리 버전·파일별 공식 URL·확인 상태·해시와 핵심 BOM의 연결을 대조한다. POM 전용 BOM을 제외하고 같은 좌표의 POM·바이너리·소스 중 하나라도 근거가 없거나 해시가 서로 같으면 중단한다. 태그와 커밋·해시는 릴리스 CSV와 대조한다. `snapshot_sha256`은 해당 필드를 제외한 명세(키 정렬, 공백 두 칸 들여쓰기, UTF-8, 마지막 LF 포함)의 해시로, 크기 등 기록값의 단순 변경을 찾는 용도다. **원본 파일이 없는 기본 검사에서는 루트 POM 크기를 다시 측정하지 않는다.**

[원본 준비 절차](provenance.md)에 따라 네 루트 XML과 import한 BOM POM 12개를 보관한 경우 아래처럼 실행한다. 이 검사는 원본의 해시, 루트 파일 크기와 원본에서 읽은 좌표별 태그 집합도 확인한다. 전체 Maven JAR을 다시 읽는 작업은 [배포 파일 캐시](../upstream/cache.md)에서 별도로 수행한다.

```sh
python3 -m tools.provenance check --inputs build/release-poms
```

## 2. 변경 승인 절차

1. 불일치가 나면 자동 갱신하지 않는다. 기존에 검토한 명세와 신뢰할 수 있는 별도 사본을 기준으로 원본 URL·커밋, 달라진 좌표와 파일을 확인한다. 동일한 좌표에서 다른 바이트가 관측되면 기존 근거를 유지하고 변경 사유와 제공처를 확인할 때까지 보류한다.
2. 원본과 근거 CSV를 대조한 뒤에만 후보를 생성한다. `refresh`에는 원본 대조가 필수다. `build/` 아래 JSON에만 쓰며 추적 중인 명세는 교체하지 않는다.

   ```sh
   python3 -m tools.provenance refresh --inputs build/release-poms --output build/phase3/evidence-lock.json
   diff -u artifacts/evidence-lock.json build/phase3/evidence-lock.json
   ```

3. 변경 사유, 원본 링크, 이전·새 관측값과 좌표 차이를 근거 CSV와 함께 별도 검토자에게 제시한다. 승인한 경우에만 후보를 `artifacts/evidence-lock.json`에 반영하고 두 검사를 다시 실행한다. 원본 파일과 캐시는 제출하지 않는다. 잠금 명세와 근거·검사 코드가 함께 바뀌면 자체 대조만으로 진위를 판단할 수 없으므로, 변경 전 신뢰 기준과 독립된 원본 확인이 필요하다.

## 3. 검증 SBOM별 영수증 발급과 재검사

[검증 SBOM 생성 명령](../sbom/README.md)을 해당 Maven 프로필로 실행하고 그 빌드에서 생성한 JSON을 사용한다. 한 계열만 검증했다면 해당 계열만 실행한다. 다른 빌드의 기록을 보존하려면 `--output`에 서로 다른 파일을 지정한다.

```sh
for line in 4.3.2 5.1.0-Beta-2; do
  python3 -m tools.provenance receipt --line "$line" \
    --sbom "build/sbom/verification-resolved-$line.cdx.json" \
    --output "build/phase3/receipt-$line.json" || exit 1
  python3 -m tools.provenance receipt --line "$line" \
    --sbom "build/sbom/verification-resolved-$line.cdx.json" \
    --verify "build/phase3/receipt-$line.json" || exit 1
done
```

`--verify`는 잠금 검사부터 다시 수행하고 재계산한 영수증과 기존 파일을 바이트 단위로 비교한다. SBOM 원본과 영수증을 한 쌍으로 보관한다. 같은 입력은 같은 결과를 낸다. 같은 의존성이라도 SBOM의 공백·순서가 바뀌면 원본 해시가 달라진다.

- `verification_resolved`와 `evidence_lock`은 각각 입력 SBOM과 잠금 명세의 SHA-256·크기다. `line`별로 `4.3.2`는 `v4.3.2-Final`, `5.1.0-Beta-2`는 `v5.1.0-Beta-2`만 허용한다. `runtime_pom.commit`은 관리 기준인 **실행환경** 커밋이다. 개별 Spring 수정 소스의 빌드 커밋을 가리키지 않는다.
- `matched`는 Maven PURL과 검증 SBOM의 JAR SHA-256을 기록하고 `distribution`에 공식 Maven URL과 관측한 SHA-256·바이트 수를 연결한다. 태그별 관리 좌표와 해시를 모두 대조한다. `-egov.1` 유지 여부도 버전 접미사가 아닌 태그로 결정한다.
- `out_of_scope`는 해당 계열이 관리하지 않는 일반 의존성의 PURL과 SBOM 해시다. 공식 배포 파일과 대조한 것으로 세지 않는다. 관리 대상의 다른 버전·classifier, 미등록 `-egov.` 좌표, 중복, 해시 불일치, 일치한 JAR이 하나도 없는 입력은 오류다.

입력은 이 저장소 `tools.sbom`의 CycloneDX 1.6 `verification-resolved` 형식만 받는다. 관리 목록이나 임의의 다른 생성기 출력은 받지 않는다. 영수증은 주어진 SBOM을 대조할 뿐 클래스 경로의 완전성이나 빌드 실행 사실을 인증하지 않는다. 필요하면 신뢰하는 빌드에서 SBOM을 다시 만들고 비교한다.
