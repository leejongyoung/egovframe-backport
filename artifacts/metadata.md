# 배포 POM의 좌표·유형·버전 대조

[네 릴리스의 관리 좌표](provenance.md) 334개를 기준으로 **모듈 POM 322개와 BOM 12개**를 모두 검사합니다. [소스·바이너리 대응 검사](../upstream/pairing.md)와 달리 JAR 파일은 필요 없습니다. [공식 배포 근거용 캐시](../upstream/cache.md)의 Maven 디렉터리 구조를 그대로 사용합니다.

저장소 루트에서 Python 3.12 이상으로 실행합니다. 캐시 경로에 심볼릭 링크나 `..`를 넣지 마세요. 파일을 받거나 수정하지 않으며 Maven도 실행하지 않습니다.

```sh
python3 -m tools.metadata --repository build/phase3/maven
python3 -m unittest discover -s tests -p 'test_metadata.py'
```

## 무엇을 대조하나요?

1. [근거 잠금](integrity.md)과 추적 목록의 무결성·공식 URL·좌표별 태그·버전부터 확인합니다. 각 POM은 일반 파일(최대 2 MiB)만 읽고 [원장](poms.csv)의 SHA-256과 일치할 때만 XML을 해석합니다. 개별 파일의 XML이 유효해 보여도 바이트가 다르면 실패합니다.
2. `modelVersion`은 `4.0.0`이어야 합니다. `groupId:artifactId:version`은 전체 버전 접미사까지 일치해야 합니다. 같은 파일의 `parent`에 완전한 좌표가 있어야 생략한 `groupId`·`version`을 상속합니다. 빈 값·중복·자기 참조는 허용하지 않습니다. 직접 선언한 자식 좌표가 우선합니다. `relativePath`를 따라가거나 부모 파일에서 라이선스·SCM을 가져오지 않습니다. [직접 선언 기록 규칙](README.md)에 따라 `license`, `license_url`, `scm`도 원장과 비교합니다.
3. [바이너리 원장](checksums.csv)에서 JAR 대상이면 `packaging`은 `jar` 또는 생략, 비대상 BOM이면 `pom`이어야 합니다. `nebula_Implementation_Title`과 `nebula_Implementation_Version`이 있으면 각각 `group#artifact;version`과 버전에 대조합니다.
4. 이번 12개 BOM에서는 같은 그룹·버전·태그 집합의 모듈이 `dependencyManagement`에 한 번씩 나타나야 합니다. 누락·추가·중복, 다른 버전, 중첩 import나 분류자 지정은 실패입니다. 일반 `dependencies`에서 `-egov.` 버전을 직접 지정한 의존성은 적어도 한 태그를 공유하는 등록 JAR이어야 하고, 같은 그룹이면 버전도 같아야 합니다. 태그별 관리 목록과 전이 의존성은 다르므로 **모든 태그에서 직접 관리될 필요는 없습니다**.

현재 캐시의 BOM 관리 항목은 303개이며, 직접 의존성 중 `-egov.` 버전을 명시한 항목은 432개입니다. 이는 선언 횟수이지 설치 모듈 수가 아닙니다. [Spring Data 부모 선언 4건](../upstream/notices.md) 중 `spring-data-mongodb`만 그룹과 버전을 부모에서 읽습니다. `spring-data-commons`처럼 부모가 다른 그룹이나 기본 버전을 쓸 수도 있습니다.

## 결과 읽기

`total`은 검사 대상 수, `jar`·`bom`은 원장 기준 유형별 수, `match`·`failed`는 일치·실패한 POM 수입니다. 근거 목록 오류는 캐시 검사 전에 중단합니다. 캐시 오류는 좌표순으로 각 POM의 첫 실패 사유를 표준 오류에 출력하고 다음 좌표를 계속 검사합니다. 모두 일치하면 종료 코드 `0`, 근거·캐시 불일치나 누락은 `1`, 인자 오류는 `2`입니다. 캐시 누락은 공식 저장소의 파일 부재를 뜻하지 않습니다.

검사 범위는 위 릴리스의 정적 선언입니다. 속성 치환, 프로필, 외부 부모나 Maven 유효 모델을 해석하지 않으며 서명·재배포 권한·실제 설치 버전을 입증하지 않습니다. 차이가 나면 원본과 원장을 보존하고 [캐시 재확인 절차](../upstream/cache.md)에 따라 출처를 확인합니다.
