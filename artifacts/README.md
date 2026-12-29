# 관리 좌표와 POM 근거

[coordinates.csv](coordinates.csv)는 실행환경 태그 `v4.3.1-Final`, `v4.3.2-Final`, `v5.1.0-Beta`, `v5.1.0-Beta-2`의 관리 버전과 관련 BOM에서 수집한 좌표입니다. `group`, `artifact`, `version`(GAV)이 같은 항목은 한 행으로 합치고 `tags`에 해당 태그를 `;`로 구분했습니다. 관리 목록은 애플리케이션의 실제 의존성 목록이 아닙니다.

## 공개 POM 확인 결과

2026-12-29에 [표준프레임워크 Maven 저장소](https://maven.egovframe.go.kr/maven/)에서 각 좌표의 `.pom`을 브라우저로 조회했습니다. [poms.csv](poms.csv)의 `url`이 요청 주소입니다. HTTP 200 응답의 XML과 좌표를 대조한 결과 **334건 모두 `found`**였습니다. BOM 12건도 POM 조사에 포함했습니다. JAR은 이 조사에 사용하지 않았습니다.

- `sha256`: XML을 다시 저장하거나 줄바꿈을 바꾸기 전 POM 파일 바이트에서 직접 계산했습니다. 센터가 발표한 해시나 서명 검증 결과가 아닙니다. [바이너리 JAR 근거](checksums.md)와 구분합니다.
- `license`, `license_url`: 해당 POM의 `project/licenses/license`에 직접 기재된 이름과 링크입니다. 복수 선언은 순서대로 `;`로 구분합니다. 330건에 Apache 2.0 관련 선언이 있으며 원문의 표기와 URL을 유지했습니다.
- `scm`: `project/scm`의 `url`을 우선하고 없으면 `connection`, `developerConnection` 순으로 기록합니다. 330건에 `url`이 있습니다. 원 프로젝트 저장소 주소만으로 센터 수정 소스의 위치, 커밋 또는 배포물과의 일치를 확인할 수 없습니다.

다음 4건에는 라이선스와 SCM이 직접 선언되지 않아 해당 칸을 비웠습니다. 부모 POM의 선언을 가져오거나 프로젝트 이름으로 이용 조건을 추정하지 않았습니다. 빈칸은 무허가 또는 자유 이용을 뜻하지 않습니다.

| `org.springframework.data` 모듈 | 버전 |
|---|---|
| `spring-data-commons` | `2.7.18-egov.1`, `2.7.18-egov.2` |
| `spring-data-jpa` | `3.5.13-egov.2` |
| `spring-data-mongodb` | `3.4.18-egov.1` |

`spring-data-jpa`에는 [프로젝트 홈페이지](https://projects.spring.io/spring-data-jpa)만 명시되어 있어 SCM으로 취급하지 않았습니다.

기존 원장과 원본 파일을 대조할 때는 [Maven 메타데이터 검사](metadata.md)를 실행합니다. [빌드 환경 명세](build-environment.md)와 [시험 산출물 구분](boundary.md)은 별도의 확인 기준입니다.

## 로컬 캐시에서 다시 만들기

저장소 루트에서 Python 3.12 이상으로 실행합니다. 공개 저장소에서 받은 POM을 Maven 디렉터리 구조 그대로 보관한 캐시를 지정합니다. 예를 들어 `build/maven`을 루트로 쓰면 첫 좌표의 파일은 `build/maven/io/micrometer/micrometer-commons/1.15.12-egov.2/micrometer-commons-1.15.12-egov.2.pom`입니다. 원본 파일은 이 저장소에 포함하지 않습니다.

```sh
python3 -m tools.inventory --cache build/maven --output build/poms.csv
diff -u artifacts/poms.csv build/poms.csv
```

`--coordinates`로 동일 형식의 다른 좌표 CSV를 지정할 수 있습니다. 기본 입력은 `artifacts/coordinates.csv`, 기본 출력은 `build/poms.csv`입니다. 도구는 네트워크에 접속하지 않으며 캐시에 없는 파일을 다운로드하지 않습니다. 다른 저장소에서 채운 캐시도 같은 경로를 쓸 수 있으므로, 차이가 나면 출처와 원본 바이트를 확인한 뒤 반영합니다. 출력의 `url`은 공식 조회 주소이며 캐시의 출처를 증명하지 않습니다.

POM의 `groupId`·`version`이 생략된 경우 같은 파일의 `parent`에서 좌표만 읽습니다. 부모 파일 조회, 속성 치환, 프로필 활성화는 하지 않습니다. 캐시 누락, 읽기 실패, XML 오류 또는 좌표 불일치는 `unknown`이며 해시와 선언 칸을 비웁니다. `missing`은 공개 저장소에서 HTTP 404 또는 410을 직접 확인한 경우에만 쓰므로 오프라인 도구는 이 상태를 생성하지 않습니다.
