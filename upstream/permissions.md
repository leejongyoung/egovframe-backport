# 파일별 소스 대응·라이선스·재배포 검토 관문

**2026-12-29 기준: 별도 검토 근거를 제공하지 않으면 322건 모두 보류입니다.** [네 태그의 관리 좌표](../artifacts/coordinates.csv) 중 POM 전용 BOM 12개는 제외합니다. 센터에서 내려받을 수 있다는 사실이나 [라이선스 조사 결과](rights.md)는 수정분의 출처 증명도, 외부 재배포에 대한 담당자 결정도 아닙니다.

2026-12-29에 상대·절대 경로로 같은 전용 캐시를 대조했다. 322개 좌표 모두 POM·기본 JAR·소스 JAR의 원장 검사가 일치했고, 라이선스 선언 근거는 모듈 직접 선언 318개와 부모 근거 4개였다. **재배포 승인 0개, 보류 322개**다. 소스 대응·라이선스·재배포의 별도 담당자 기록이 없었고 엄격 모드는 종료 코드 1이었다. 파일 일치는 수정 커밋이나 빌드 절차의 입증이 아니다.

## 오프라인 대조

저장소 루트에서 Python 3.12와 [기존 캐시](cache.md)를 사용합니다. 첫 명령은 보류 사유를 수집하고 두 번째는 한 건이라도 보류면 실패합니다. 검토 기록을 지정하지 않은 아래 두 번째 명령의 정상적인 결과는 **종료 코드 1**입니다.

```sh
python3 -m tools.rights_gate --repository build/phase3/maven --output build/phase7/rights-gate.csv
python3 -m tools.rights_gate --repository build/phase3/maven --output build/phase7/rights-gate.csv --require-approved
python3 -m unittest discover -s tests -p 'test_rights_gate.py'
```

- `0`: 조사 완료. 기본 모드의 성공은 승인과 무관합니다. `--require-approved`에서는 전체 행이 `approved`일 때만 성공합니다.
- `1`: 엄격 모드에서 `hold`가 있어 중단합니다. CSV의 `blockers`를 `;`로 나누어 확인합니다. 일부 좌표만 검토했더라도 나머지를 제외하지 않습니다.
- `2`: 입력·원장·해시 대조 또는 출력 오류입니다. 이전 CSV가 남아 있어도 사용하지 마세요. 출력은 캐시·검토 입력과 분리된 `build/phase7/` 아래 CSV만 지정합니다.

[센터 Maven](https://maven.egovframe.go.kr/maven/)에 접속하지 않고 [POM](../artifacts/poms.csv)·[기본 JAR](../artifacts/checksums.csv)·[소스 JAR](sources.csv)의 원장과 캐시를 [소스 대응표](pairing.md)와 [귀속 고지 조사](attribution.md) 방식으로 다시 대조합니다. 출력의 세 SHA-256은 **원장값**입니다. `pair`가 `match`가 아니거나 실제 해시 확인 실패, 라이선스 선언 미확정, 고지 읽기 실패가 있으면 검토 기록으로 덮어쓸 수 없습니다. 현재 자동 대조 가능한 선언은 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) 직접 선언과 확인한 부모 근거에 한정합니다.

## SPDX 선언과 LICENSE·NOTICE 근거 분리

```sh
python3 -m tools.license_evidence --repository build/phase3/maven
python3 -m unittest discover -s tests -p 'test_license_evidence.py'
```

`build/phase8/11/license-evidence.csv`는 [귀속 고지 조사](attribution.md)의 좌표·파일 해시·본문 경로·본문 해시를 유지합니다. 검토표와 연결할 때는 GAV와 세 파일의 SHA-256을 모두 대조하세요. 2026-12-29에 같은 캐시로 확인한 결과는 다음과 같습니다.

- `declared_spdx`: 모듈 POM의 이름과 공식 주소가 함께 맞는 318개만 [Apache-2.0](https://spdx.org/licenses/Apache-2.0.html)입니다. [부모만 확인한 4개](notices.md#직접-라이선스-선언이-없는-spring-data-4건)는 `parent_spdx`에만 표시합니다. `NOASSERTION`은 해당 열에서 식별자를 확정하지 않았다는 뜻입니다. 복수 선언이나 이름·주소 불일치, 미확인 선언을 JAR 문구로 보충하지 않습니다.
- `binary_apache_text`·`sources_apache_text`: LICENSE 계열 본문 하나에 Apache 2.0과 [제4조 관련 네 문구](notices.md)가 함께 있는 `phrases`는 각각 271개·40개입니다. 전문 일치를 뜻하지 않습니다. `absent`는 후보 미발견(51개·280개), `unknown`은 조사 불가(각 0개)입니다. 소스 2개의 `insufficient`는 `JSCH_LICENSE.txt`만 있어 주 라이선스 사본을 별도로 확인해야 합니다. NOTICE의 Apache 표기는 세지 않습니다.
- `review_reasons`의 `evidence-gaps` 320개는 `evidence_gaps`에서 파일별 미발견·미식별·제목 불일치 등을 확인합니다. 나머지 2개도 부모 적용 범위와 제3자 조건 확인이 필요합니다. `third-party-clues`는 내장 코드나 조건의 단서이지 해당 라이선스의 확정이 아닙니다. `follow_up`에 따라 **322개 모두 수동 검토**합니다.

이 표는 SPDX 문서나 최종 적용 라이선스 판정이 아닙니다. 검토 결정을 읽거나 만들지 않으며 `--reviews` 입력으로 사용할 수 없습니다.

## 담당자에게 요청할 근거

한 GAV의 POM·기본 JAR·소스 JAR **세 파일 모두**에 대해 아래 세 판단을 각각 받습니다. `evidence_gaps`와 `follow_up`을 함께 전달합니다. 고지 파일 미발견은 읽기 실패와 다릅니다. 미발견·제목 불일치·제3자 조건 등은 별도 원문과 적용 여부를 담당자가 확인하고 근거에 남겨야 합니다.

| `check` | 비공개 근거에 포함할 판단 |
| --- | --- |
| `source_mapping` | 원본 태그·커밋, 센터 수정 주체·변경 파일, 빌드 입력과 결과 해시의 대응. [매니페스트 단서](origins.md)나 `pair=match`만으로 동일 소스에서 빌드했다고 판단하지 않습니다. |
| `licensing` | 부모 선언의 적용 범위, 원저작자·수정 권리, 내장 코드별 버전·조건·원문 위치와 해시, 누락된 LICENSE·NOTICE의 대체 근거. Spring Data JPA `3.5.13-egov.2`의 NOTICE 제목 `2.7 M2` 등은 공급자에게 대조합니다. |
| `redistribution` | 실제 후보 묶음의 해시, 수신처·용도, [제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution)의 사본 제공·수정 표시·고지 유지 위치, 제3자 조건 이행과 미해결 사항 해소 여부. 소스 공개만 또는 바이너리만 허용한 결정으로 전체를 통과시키지 않습니다. |

## 비공개 최신 검토표 연결

권한 있는 별도 담당자가 관리하는 최신 결정만 `--reviews`로 지정합니다. 도구는 승인 기록을 만들거나 수정하지 않습니다. 저장소 밖의 접근 제한된 디렉터리에 UTF-8 CSV와 근거 문서를 두고, 근거 문서의 이름은 확장자 없이 해당 내용의 SHA-256 전체 값으로 합니다. JAR 자체를 검토 문서로 사용하지 않습니다.

```text
group,artifact,version,pom_sha256,binary_sha256,sources_sha256,assessment_sha256,check,scope,decision,requester,reviewer,reviewed_on,expires_on,evidence_sha256
```

- 처음 일곱 열은 조사 결과와 정확히 같아야 합니다. `assessment_sha256`은 해당 좌표의 소스 대응표와 권리 검토표 전체를 함께 고정합니다. 관리 태그·고지 해석 등이 달라져도 `stale`이므로 변경 사항을 다시 검토합니다. 기존 결정의 해시만 바꾸지 않습니다.
- GAV와 `check`마다 최신 한 행만 둡니다. 범위 밖 좌표·중복·알 수 없는 항목은 입력 오류입니다. 기록 누락은 `absent`, 철회·반려 등 `approved` 이외의 결정은 `not-approved`, `scope`가 정확히 `pom+binary+sources`가 아니면 `scope-mismatch`입니다.
- `requester`와 `reviewer`는 서로 다른 담당자 ID입니다. 영문·숫자로 시작하며 이후 `_.@-`도 허용합니다. 대소문자만 다른 ID도 동일인으로 봅니다. UTC 기준 `reviewed_on`부터 `expires_on`까지 양 끝을 포함합니다(`YYYY-MM-DD`). 근거 파일은 비어 있지 않은 일반 파일로, `evidence_sha256`과 내용이 일치해야 합니다.
- 담당자가 철회·정정 이력과 최신본을 대조한 후에만 아래와 같이 실행합니다. `REVIEWS`는 그 최신본의 절대 경로입니다.

```sh
python3 -m tools.rights_gate --repository build/phase3/maven --output build/phase7/rights-gate.csv --reviews "$REVIEWS" --require-approved
```

**한계:** 도구는 담당자 신원·권한, 근거 문서의 의미·진위, 최신본 여부를 인증하지 않습니다. 임의 작성한 입력을 신뢰하지 마세요. `approved`는 제공한 검토 기록과 조사 범위가 일치한다는 뜻입니다. 전체 제품·전이 의존성·재포장 결과나 다른 수신처로 확대할 수 없습니다. 실제 전달 직전에 배포 담당자가 후보 해시·대상·조건과 철회 여부를 별도로 확인합니다. 원본 파일·검토 기록·결과표는 외부에 게시하지 않습니다.
