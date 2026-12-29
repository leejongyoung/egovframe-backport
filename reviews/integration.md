# Spring Integration 사용 조건 검토

[계열별 확인표](integration.csv)의 `advisory`는 각 조건의 Spring 원문이다. [공개 권고 원장](../advisories/egov.3.csv)에서 Integration 권고 15건 중 4.3.2는 11건, 5.1.0-Beta-2는 15건이 기존 BOM 후보다. **26행은 문서로 확인할 질문**이며 설치·노출이나 조치 판정이 아니다. JDBC 메시지 저장소, REST Control Bus, SFTP 키 폐기, ZIP 기본 작업 디렉터리 4건은 4.3.2의 관리 버전이 권고 범위 밖이라 두 번째 계열에만 있다.

## 메시지 흐름을 따라 문서 대조하기

먼저 [BOM](../compatibility/bom.csv)과 해당 애플리케이션의 의존성 명세를 구분한다. 다음으로 빈 정의나 연계 설계서에서 **입력 주체 → 수신 시 매핑 → 처리기·저장소 → 응답 경로**를 따라간다. 의존성만 있고 구성 근거가 없으면 사용 여부는 미확인으로 남긴다.

- **공통 처리 기능 3건**: [JSON 타입 식별자](https://spring.io/security/cve-2026-123882/)는 배열 원소와 제네릭 인수의 허용 범위, [내장 헤더 매퍼](https://spring.io/security/cve-2026-59494/)는 기본 신뢰 패키지와 하위 패키지의 경계가 질문이다. 같은 JSON 처리라도 두 정책은 다르다. [리액티브 집계](https://spring.io/security/cve-2026-59443/)는 일반 집계기 사용 기록이 아니라 기본 윈도 크기와 상관관계·순서 헤더의 출처가 근거다.
- **수신·연결 5건**: [MQTT v5](https://spring.io/security/cve-2026-59363/)의 사용자 속성과 [AMQP](https://spring.io/security/cve-2026-59365/)의 요청 헤더는 별도 매퍼를 거친다. 한쪽의 허용 목록을 다른 쪽의 근거로 쓰지 않는다. Redis 큐는 수신뿐 아니라 송신 게이트웨이의 응답 목록도 본다. FTPS는 서버 인증서와 호스트명 검증, XMPP는 TLS를 필수로 하는지 확인한다.
- **파일 처리 4건**: 원격 일괄 수신의 로컬 저장 위치, FTP 송신의 권한 변경 옵션, SFTP 호스트 키 폐기, ZIP 변환기의 임시 작업 위치는 서로 독립적이다. 예를 들어 SFTP 연결 설정만으로 일괄 수신 명령이나 경로 식을 사용하는지는 알 수 없다.
- **저장소·관리 기능 3건**: [JDBC](https://spring.io/security/cve-2026-59383/)는 Spring 빈의 속성 지정 뒤 클래스 로더 설정 단계가, [MongoDB](https://spring.io/security/cve-2026-59438/)는 초기화가 끝난 뒤 허용 목록을 추가하는지가 쟁점이다. 메서드명이 같아도 등록 시점을 따로 대조한다. [REST Control Bus](https://spring.io/security/cve-2026-59497/)는 일반 HTTP 연계와 달리 관리 컨트롤러를 켠 근거가 필요하다.

## 이전 공지와 구분하기

[센터 2026-11-17 공지](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972)의 [Integration 조치 이력](../history/official.csv)은 4.3.2에서 `egov.1` 1건·`egov.2` 3건, 5.1.0-Beta-2에서 각각 2건·3건이다. 두 계열 공통 4건에 후자만의 `CVE-2026-59307`이 더해진다. 이번 JDBC 권고는 그 이전 수정과 관련되지만, 이전 조치 기록을 새 권고의 완료 근거로 옮기지 않는다.

[이전 권고 재검토 목록](../advisories/prior.csv)의 Integration 10건도 별도다. 반영 여부를 확인할 항목은 4.3.2에서 6건, 5.1.0-Beta-2에서 9건이다. 예컨대 [이전 원격 파일 동기화 권고](https://spring.io/security/cve-2026-40987/)의 파일명과 [이번 MGET 권고](https://spring.io/security/cve-2026-59381/)의 로컬 디렉터리 결정식은 다른 확인 대상이다. 공지에 없다는 이유로 미조치로 세지 않는다.

## 수정판의 제공 경로

이번 권고 중 [11월 19일 공개분](https://spring.io/security/cve-2026-59443/)의 OSS 수정판은 7.1.3·7.0.8, [12월 17일 공개분](https://spring.io/security/cve-2026-123882/)은 7.2.1·7.1.4·7.0.9다. 반면 관리 버전 `5.5.20-egov.2`와 `6.5.10-egov.2`에 대응하는 업스트림 계열의 수정판은 해당 권고가 그 계열을 포함할 때 각각 11월 5.5.23·6.5.12, 12월 5.5.24·6.5.13으로 **Enterprise Support Only**다. 각 원문의 `Availability`와 [지원 안내](https://enterprise.spring.io/)를 대조한다. 공개 7.x를 기존 계열의 교체품으로 간주하거나 상용 수정판의 입수·재배포 권한 또는 센터 빌드 반영을 가정하지 않는다.
