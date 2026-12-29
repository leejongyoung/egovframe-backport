# Spring 공개 권고 대조표

표준프레임워크 실행환경별로 **무엇을 먼저 확인할지** 정리한 비공식 기여 자료다. `egov.3`은 다음 검토 묶음의 이름일 뿐 공식 배포 버전이 아니다. 한 행은 Spring 권고 한 건이며, 특정 시스템의 취약점이나 미조치 판정을 뜻하지 않는다.

| 파일 | 선정 범위 | 읽는 법 |
| --- | --- | --- |
| [egov.3.csv](egov.3.csv) | 2026-11-17 배포 공지 이후 [Spring 보안 권고 목록](https://spring.io/security/)에서 수집한 2026-11-19 공개분 90건과 2026-12-17 공개분 58건 | 서로 다른 CVE 148건. 선택 의존성, 버전 미확인, 두 실행환경 모두 대조 범위 밖인 권고도 남겼다. |
| [prior.csv](prior.csv) | 이전 공개분(2025-04-24~2026-08-20) 중 한쪽 이상에서 반영 여부를 다시 확인할 CVE 28건 | 과거 권고 전체가 아닌 별도 표본이다. 새 권고와 중복되지 않으며 미조치의 증거도 아니다. |

새 권고 중 `기존 BOM 백포팅 후보`는 4.3.2에서 **31건**, 5.1.0-Beta-2에서 **38건**이다. 31건은 두 실행환경에 공통이고 7건은 후자에만 해당한다. 두 수를 더해 고유 CVE 수로 세지 않는다. 이전 권고도 실행환경마다 판정이 다르다. 예를 들어 [CVE-2026-59270](https://spring.io/security/cve-2026-59270/)은 5.1.0-Beta-2의 `-egov.1` 조치 목록에 있지만 4.3.2에서는 반영 여부를 확인할 항목이다.

## 열과 근거

- `cve`, `published`(공개일), `project`, `severity`, `title`, `advisory`는 Spring 개별 권고의 식별자, 날짜, 제품군, 등급, 제목, 원문 주소다. `review`는 번호와 `|` 뒤 설명을 포함한 행 단위 검토 분류다. 등급이나 실행환경별 결론을 대신하지 않는다. `notes`는 우선 확인할 조건이다.
- `_43`은 [4.3.2](https://github.com/eGovFramework/egovframe-runtime/blob/v4.3.2-Final/pom.xml), `_51`은 [5.1.0-Beta-2](https://github.com/eGovFramework/egovframe-runtime/blob/v5.1.0-Beta-2/pom.xml)다. 같은 접미사의 `decision`(검토 구분), `version`(조사 기준 버전), `modules`(대조 모듈), `range`(해당 영향 범위), `fixes`(그 계열의 수정판과 지원 형태), `source`(버전 조사 근거)를 함께 읽는다. `range`의 양 끝은 포함하며 `이전`은 하한 버전을 특정하지 않은 표기다.
- `source`는 실행환경 POM, eGovFrame BOM, Spring 의존성 관리 POM 또는 [오픈소스 SW 현황](https://www.egovframe.go.kr/home/sub.do?menuNo=13) 등이다. [실행환경 기준선](../compatibility/runtime.csv)과 [BOM 관리 좌표](../compatibility/bom.csv)를 함께 본다. `artifacts`는 대표 Maven 좌표일 뿐이다. 계열별로 모듈이 달라질 수 있어 해당 `modules`를 우선한다. 관리 버전과 실제 배포 의존성은 다를 수 있다. 선택·전이 의존성, 버전 재정의, 테스트·빌드 전용 여부와 실제 기능 사용 조건을 따로 확인한다.
- `fixes`의 `enterprise`는 해당 계열의 상용 지원 수정판이다. `oss_fixes`는 다른 계열을 포함한 공개 수정판 참고값으로, 그대로 교체할 수 있다는 뜻이 아니다. 빈칸은 해당 대조값이나 메모를 기록하지 않았다는 뜻이지 안전 또는 수정판 부재의 증거가 아니다.

## 실행환경별 검토 구분

| `decision_43` / `decision_51` | 다음 확인 사항 |
| --- | --- |
| 기존 BOM 백포팅 후보 | Framework·Security·Integration의 기존 관리 계열에서 대조할 항목이다. 해당 모듈의 포함 여부와 기존 백포팅 내역을 확인한다. |
| 기존 개별 패치 검토 / 별도 모듈 패치 검토 | 개별 `-egov` 버전 적용 이력을 대조하거나 기존 세 BOM 밖의 모듈을 따로 검토한다. |
| Boot 별도 검토 / Boot 빌드 도구 확인 | 애플리케이션에 쓰이는 Boot 구성과 빌드 도구 사용 여부를 구분한다. |
| LDAP Core 별도 검토 / LDAP 테스트·부가 모듈 확인 | LDAP 핵심 모듈과 테스트·부가 모듈을 분리해 확인한다. |
| 선택 모듈·의존성 확인 | 관리 목록만으로 판단하지 않고 실제 포함된 모듈과 설정을 확인한다. |
| 개별 사용 버전 확인 / 기준선 미선정 | 개별 프로젝트에서 버전을 확인해야 하거나 해당 실행환경에 대조 기준을 잡지 않은 경우다. |
| 권고 버전 범위 밖 | 조사한 기준 버전이 권고 범위 밖이다. 다른 버전을 사용하는 환경에는 이 판단을 적용하지 않는다. |
| 이전 권고: 반영 여부 확인 / 공식 조치 목록에 포함 | 해당 실행환경에서 추가 근거가 필요하거나 [공식 조치 이력](../history/official.csv)에 명시된 경우다. 버전 숫자만으로 백포팅 반영 여부를 판단하지 않는다. |

## 갱신 절차

`기존 BOM 백포팅 후보` 계열을 바꾸면 [사용 조건·검토 상태](../reviews/README.md)의 같은 `(cve, line)`도 검토합니다. `python3 -m tools.reviews check`는 잘못된 계열·출처와 근거가 빠진 후보를 거부합니다.

1. Spring 목록과 개별 권고 원문에서 공개일·등급·영향 범위·지원 계열별 수정판을 확인한다. 두 파일에서 `cve`를 먼저 찾는다. 정정은 기존 행에 반영하고, 같은 ID의 내용이 다르면 원문을 대조한 뒤 정리한다. 새 표본을 추가할 때는 위 선정 범위와 집계도 함께 갱신한다.
2. [2026-11-17 표준프레임워크 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 실행환경별 조치 목록을 우선하고 [적용 방법 FAQ](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)는 보조 자료로 쓴다. 각 계열의 버전 근거와 대조 모듈을 별도로 기록한다. 한쪽 결론을 다른 쪽에 복사하지 않는다.
3. 두 CSV의 22열 순서와 기존 분류 문구를 유지한다. 날짜는 `YYYY-MM-DD`, 여러 좌표는 `groupId:artifactId`를 쉼표와 공백으로 구분한다. UTF-8(BOM 없음), LF로 저장하고 저장소 루트에서 `python3 tools/catalog.py check`와 `python3 tools/catalog.py summary`로 형식과 집계를 확인한다.
