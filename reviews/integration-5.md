# 실행환경 4.3.2의 Spring Integration 5.5 공식 수정 이력

2026-12-29 확인. [공개 권고 원장](../advisories/egov.3.csv)의 Spring Integration 15건 중 4.3.2의 기존 BOM 후보 **11건 모두 5.5 수정판은 구독 전용이고 OSS 수정판은 7.x에 있다.** 나머지 4건은 [제품별 대조](integration.md)에서 4.3.2의 기준 버전이 권고 범위 밖이다. 이 비교는 [검토 상태](coverage.md)나 배포 보류(HOLD)를 바꾸지 않는다.

## 유지보수 주체와 제공 경로

- **Spring OSS:** [지원표](https://spring.io/projects/spring-integration#support)의 [5.5.x 원자료](https://spring.io/page-data/projects/spring-integration/page-data.json)는 최초 공개 **2021-05**, OSS 종료 **2023-06**이다. 그보다 늦은 [2023-11-22 발표](https://spring.io/blog/2023/11/22/spring-integration-6-2-goes-ga)는 `5.5.20`을 마지막 OSS 릴리스라고 명시한다. 발표일을 지원 종료일로 바꾸지 않는다.
- **Spring Enterprise:** 같은 표의 5.5.x 종료 월은 **2029-06**이다. [지원 정책](https://spring.io/support-policy/)은 Boot와 지원 일정을 연결하며 2.7처럼 메이저의 마지막 마이너에 Enterprise 5년을 추가한다. [5.5.23·5.5.24 문서 목록](https://enterprise.spring.io/page-data/projects/spring-integration/page-data.json)은 [구독 저장소](https://enterprise.spring.io/lts-releases/) 접근이나 재배포 허가가 아니다. 실제 배포 좌표와 센터판 혼용 시 지원 범위를 공급자에게 확인한다.
- **표준프레임워크센터:** [공지 1971](https://www.egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1971)과 [2026-11-13 사무국 재게시](https://open.egovframe.org/oc/support/noticeItem.do?nttId=21217)에서 4.x 서비스 종료도 **2029-06**이다. 이후 오류 개선·보안패치·백포팅·적용 점검·호환성 확인은 종료한다. Spring 구독과 별개이며, 개별 수정 일정은 센터 후속 공지와 배포본에서 확인한다.

## 4.3.2의 권고별 수정판과 업무 확인표

[v4.3.2-Final](https://github.com/eGovFramework/egovframe-runtime/blob/34c80d0f2c1dd6aaa491481e27a9961fa7222fb9/pom.xml#L83-L84)이 가져오는 [센터 BOM `org.springframework.integration:spring-integration-bom:5.5.20-egov.2`](https://maven.egovframe.go.kr/maven/org/springframework/integration/spring-integration-bom/5.5.20-egov.2/spring-integration-bom-5.5.20-egov.2.pom)이 기준이다. [관리 모듈](../compatibility/bom.csv) 37개 중 아래 8종은 `spring-integration-`을 생략했다. [모듈별 질문](line43.md)과 [조건표](integration.csv)의 `(cve, 4.3.2)`로 실제 사용하는 기능을 먼저 가린다.

날짜는 **권고 공개일**이다. 각 Spring 원문의 `Availability`에서 5.5는 `Enterprise Support Only`, 공개판은 `OSS`만 옮겼다. 원본 구간의 상한은 11월 9건이 `5.5.22`, 12월 2건이 `5.5.23`이다. 하한은 MGET `5.5.0`, MQTT `5.5.5`만 명시됐다. 이 구간은 센터 수정본에 대한 판정이 아니다.

| Spring 권고 | 공개일 | 모듈 | 5.5 구독 | OSS | 변경 전후 비교할 정상 업무 결과 |
| --- | --- | --- | --- | --- | --- |
| [CVE-2026-59443](https://spring.io/security/cve-2026-59443/) | 2026-11-19 | `core` | 5.5.23 | 7.1.3 / 7.0.8 | 리액티브 집계의 업무 그룹별 건수와 완료 시점 |
| [CVE-2026-59381](https://spring.io/security/cve-2026-59381/) | 2026-11-19 | `file` | 5.5.23 | 7.1.3 / 7.0.8 | MGET 파일 목록과 지정 루트 아래의 실제 저장 위치 |
| [CVE-2026-59416](https://spring.io/security/cve-2026-59416/) | 2026-11-19 | `ftp` | 5.5.23 | 7.1.3 / 7.0.8 | FTP·FTPS 송신 파일명과 전송 후 권한 |
| [CVE-2026-59444](https://spring.io/security/cve-2026-59444/) | 2026-11-19 | `redis` | 5.5.23 | 7.1.3 / 7.0.8 | Redis 큐의 기존 요청·응답 직렬화 형식과 복원 값 |
| [CVE-2026-59363](https://spring.io/security/cve-2026-59363/) | 2026-11-19 | `mqtt` | 5.5.23 | 7.1.3 / 7.0.8 | MQTT v5 구독별 업무 속성과 수신 헤더의 대응 |
| [CVE-2026-59364](https://spring.io/security/cve-2026-59364/) | 2026-11-19 | `ftp` | 5.5.23 | 7.1.3 / 7.0.8 | FTPS 연계처별 인증서 신뢰 체인·호스트명 확인과 정상 접속 |
| [CVE-2026-59365](https://spring.io/security/cve-2026-59365/) | 2026-11-19 | `amqp` | 5.5.23 | 7.1.3 / 7.0.8 | AMQP 요청 헤더와 내부 응답·오류 채널 연결 |
| [CVE-2026-59438](https://spring.io/security/cve-2026-59438/) | 2026-11-19 | `mongodb` | 5.5.23 | 7.1.3 / 7.0.8 | MongoDB 저장소 초기화 후 등록한 업무 형식의 메시지 복원 |
| [CVE-2026-59405](https://spring.io/security/cve-2026-59405/) | 2026-11-19 | `xmpp` | 5.5.23 | 7.1.3 / 7.0.8 | XMPP의 TLS 필수 설정과 정상 로그인·송수신 |
| [CVE-2026-123882](https://spring.io/security/cve-2026-123882/) | 2026-12-17 | `core` | 5.5.24 | 7.2.1 / 7.1.4 / 7.0.9 | JSON 업무 배열·제네릭 컬렉션의 원소 타입과 값 |
| [CVE-2026-59494](https://spring.io/security/cve-2026-59494/) | 2026-12-17 | `core` | 5.5.24 | 7.2.1 / 7.1.4 / 7.0.9 | 내장 헤더의 허용 패키지별 업무 타입 복원 |

## 센터 조치와 이전 권고를 구분하는 기준

[2026-11-17 공지 1972](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972) 2절의 [4.3.2 Integration 이력](../history/official.csv)은 아래 **4건**이다. [FAQ 0944](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944)의 [추가 3건](../history/faq.csv)은 `egov.2`와 일치한다. [보관 원문 대조](../history/reconciliation.md)에서 위 11건과 같은 번호는 없다. 아래 번호는 모두 `CVE-2026-` 뒤의 숫자다.

- `egov.1`: [59324](https://spring.io/security/cve-2026-59324/)는 `fluxTransform` 이력으로, 이번 리액티브 집계와 다른 단계다.
- `egov.2`: [47856](https://spring.io/security/cve-2026-47856/) JSON 변환, [59322](https://spring.io/security/cve-2026-59322/) 내장 헤더 매퍼, [59292](https://spring.io/security/cve-2026-59292/) 메타데이터 파일이다. 앞의 두 기능이 12월 권고와 겹쳐도 이전 이력으로 새 권고의 반영을 판단하지 않는다.

네 권고의 Spring 공개일은 2026-08-20, 수정판은 5.5.22(구독), 7.1.1·7.0.6(OSS)이다. **같은 수정판에 실린 권고 전체가 센터 조치 목록인 것은 아니다.** [이전 권고 원장](../advisories/prior.csv)의 4.3.2 반영 여부 확인 6건 중 [Syslog](https://spring.io/security/cve-2026-47859/)·[UDP](https://spring.io/security/cve-2026-47861/)·[HTTP](https://spring.io/security/cve-2026-47864/)·[JMS](https://spring.io/security/cve-2026-47880/)·[스크립트](https://spring.io/security/cve-2026-59321/) 5건도 같은 공개일·수정판이다. 나머지 [파일 동기화](https://spring.io/security/cve-2026-40987/)는 2026-06-10 공개, 5.5.21(구독), 7.0.5·6.5.9(OSS)로 이번 MGET과 구분한다. 공지에 없다는 이유로 미조치로 세지 않는다.

## 배포 조합을 선택할 때

1. **4.3.2 유지:** [Boot 2.7.18 원본 BOM](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/2.7.18/spring-boot-dependencies-2.7.18.pom)과 [Batch Integration 4.3.10](https://repo.maven.apache.org/maven2/org/springframework/batch/spring-batch-integration/4.3.10/spring-batch-integration-4.3.10.pom)은 원본 `5.5.20`을 가리킨다. [센터판과 원본 대조](../upstream/integration.md)에서 `core` 소스가 다르므로 원본으로 되돌리는 것을 수정으로 보지 않는다. 소비자 의존성 트리와 배포 JAR에서 Core·어댑터의 실제 버전을 확인하고, 후속 배포 시 공지의 권고 번호와 태그·BOM·파일 해시를 맞춘다.
2. **OSS 전환:** [지원 일정](../compatibility/support.md)상 Integration 7.0.x의 OSS 종료 월은 2026-12다. [Boot 4.1.4](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.1.4/spring-boot-dependencies-4.1.4.pom)의 Integration 7.1.4·Framework 7.0.12 또는 [Boot 4.2.1](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-dependencies/4.2.1/spring-boot-dependencies-4.2.1.pom)의 7.2.1·7.1.1은 공개 조합 예시이지 4.3.2의 단일 JAR 교체안이 아니다. [Java 8·`javax`](../compatibility/runtime.csv)에서 [6.0 전환 안내](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-5.x-to-6.0-Migration-Guide)의 Java 17·Jakarta, SFTP 목록 타입과 XMPP 매퍼 변경을 거쳐 [7.0 전환 안내](https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-6.x-to-7.0-Migration-Guide)의 Jackson 3 기본값과 재시도 API를 점검한다. [Boot 전환 기준](boot.md)에 따라 격리 환경에서 컴파일·기동, 위 표의 업무 결과와 이전 배포본 복구를 확인한다.
