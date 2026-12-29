# Spring Framework 사용 조건 검토

[조건표](framework.csv)는 [공개 권고 원장](../advisories/egov.3.csv)의 Spring Framework 후보 19건을 실행환경별로 나눈 35행이다. 4.3.2의 `5.3.39-egov.2`와 5.1.0-Beta-2의 `6.2.19-egov.2`에 공통인 16건 외에 [끝 슬래시 리다이렉트](https://spring.io/security/cve-2026-59394/), [문자열 스트림 디코딩](https://spring.io/security/cve-2026-59418/), [HTTP 클라이언트 관측](https://spring.io/security/cve-2026-59419/)은 5.3 기준 버전이 권고 범위 밖이어서 후자에만 기록했다. 후보 선정은 배포 애플리케이션의 기능 사용 여부와 별개다.

## 이전 조치와 구분하기

[센터의 2026-11-17 배포 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)에서 [Framework 이력](../history/official.csv)만 세면 4.3.2는 이전 10건과 추가 28건, 5.1.0-Beta-2는 이전 0건과 추가 17건이다. 이번 19건은 모두 그 공지 뒤에 공개됐으며 공지 목록과 CVE 번호가 겹치지 않는다. **기능이 같아도 이전 조치 기록을 새 권고에 옮기지 않는다.**

- 5.1.0-Beta-2의 추가 목록에 있는 CVE-2026-47891과 CVE-2026-47883은 각각 [WebFlux XML 후속 권고](https://spring.io/security/cve-2026-59393/)와 [UrlHandlerFilter 후속 권고](https://spring.io/security/cve-2026-59394/)의 선행 건이다. XML은 요청뿐 아니라 응답 디코더의 Aalto 사용도 확인한다. 필터는 등록 여부보다 리다이렉트를 선택했는지가 중요하다.
- 4.3.2의 이전 목록에는 CVE-2026-41850이 있다. [새 SpEL 연산 한도 권고](https://spring.io/security/cve-2026-59431/)는 연산 집계 방식 변경으로 기존 업무식도 한도를 넘을 수 있다고 설명한다. 업무식 작성 권한과 호환성 기준을 먼저 확인하고, [암시적 타입 변환 권고](https://spring.io/security/cve-2026-59430/)에 대해서는 평가 컨텍스트와 변환기 목록까지 별도로 확인한다.

## 같은 설정 문서에서 따로 볼 항목

바인딩은 요청 객체 하나마다 **어떻게 접근하는지**, **어떤 필드를 제외하는지**, **패턴을 어떻게 쓰는지**로 나눈다. [직접 필드 접근](https://spring.io/security/cve-2026-123897/)은 배열·목록 필드가 대상인지, [인덱스 속성 제한](https://spring.io/security/cve-2026-59374/)은 정확한 이름 외에 추가 제한이 있는지, [필드 패턴](https://spring.io/security/cve-2026-59496/)은 한 패턴에 별표가 여러 개인지가 기준이다. 마지막 권고는 설명 말미에서 단일 별표를 명시적으로 제외한다.

메시징은 엔드포인트 등록표만으로 판단하지 않는다. [직접 등록한 핸들러의 출처 검사](https://spring.io/security/cve-2026-59390/)와 [허용 출처 패턴](https://spring.io/security/cve-2026-59495/)은 서로 다른 질문이다. 연결 이후에는 [외부 브로커 릴레이와 목적지 인가](https://spring.io/security/cve-2026-59391/)는 브로커 연결도에서, [SockJS와 사용자별 전송](https://spring.io/security/cve-2026-59392/)은 알림 수신자 명세에서 확인한다.

## 공개일과 수정본 제공 경로

- **2026-11-19 공개 13건**: [Spring의 수정 버전 표](https://spring.io/security/cve-2026-59374/)처럼 OSS는 7.0.11이다. 조건표에 해당하는 5.3 계열 10건의 5.3.51과 6.2 계열 13건의 6.2.21은 `Enterprise Support Only`다.
- **2026-12-17 공개 6건**: 5.3.52와 6.2.22는 모두 상용 지원 전용이다. [직접 필드 접근](https://spring.io/security/cve-2026-123897/)의 OSS 표기는 7.0.11이고, 나머지 5건은 [정적 리소스 버전 전략](https://spring.io/security/cve-2026-59451/)처럼 7.0.12와 7.1.1이다. 공개일만으로 OSS 버전을 일괄 배정할 수 없다.

따라서 35행 모두 현재 계열의 공개 수정본을 가리키지 않는다. 7.x OSS 버전은 Spring의 별도 계열 정보이지 `-egov` 대체 버전이 아니다. 현재 계열을 유지할 때는 각 행의 원문 `Mitigation`과 [상용 지원](https://enterprise.spring.io/) 대상 여부, 센터의 후속 배포 공지를 따로 확인한다. 이 기록은 지원 권한이나 실제 적용 여부를 증명하지 않는다.
