# 센터 배포 모듈의 POM·소스·바이너리 연결 명세

[네 실행환경 태그의 관리 좌표](provenance.md)에서 POM 전용 BOM 12개를 제외한 **322개 모듈**을 한 번씩 내보냅니다. `group:artifact:version`이 같으면 두 태그에서 관리해도 한 항목입니다. `-egov.1`과 `-egov.2`는 다른 버전입니다.

저장소 루트에서 Python 3.12로 실행합니다. 네트워크나 Maven 캐시는 필요 없습니다. 두 번째 명령은 `jq`로 MVC 모듈 한 건을 조회하는 예입니다.

```sh
python3 -m tools.module_manifest --output build/phase8/10/modules.json
jq '.modules[] | select(.group == "org.springframework" and .artifact == "spring-webmvc" and .version == "6.2.19-egov.2")' build/phase8/10/modules.json
```

- `modules[].tags`로 `runtime_poms`에서 **실행환경** 커밋과 루트 POM을 찾습니다. 이 커밋은 Spring 수정본의 커밋이 아닙니다.
- 각 모듈의 `pom`·`source`·`binary`에는 각각 [POM](poms.csv)·[소스 JAR](../upstream/sources.csv)·[기본 JAR](checksums.csv)의 센터 URL과 SHA-256이 있습니다. JAR의 `implementation_version`은 직접 선언한 값입니다. `not-declared`면 관리 버전으로 채우지 않습니다.
- `pom.scm`은 POM의 저장소 단서입니다. `revision`은 POM의 `nebula_Full_Change` 또는 JAR의 `Full-Change`에서 읽은 40자리 값이며, 없으면 `null`입니다. `revision_check=match`인 Micrometer 8건은 **세 선언이 같다**는 뜻입니다. 나머지 314건은 `insufficient`입니다. 저장소 커밋을 확인하거나 해당 소스로 바이너리를 만들었다고 입증한 건은 없습니다(`assessment=insufficient-evidence`).

`evidence_lock`과 `origins`는 각각 [잠금 명세](evidence-lock.json)와 별도 [출처 목록](../upstream/origins.csv)의 크기와 SHA-256입니다. 잠금 불일치, 파일 근거 누락, 중복 좌표, 태그·버전·리비전 충돌이 있으면 기존 출력을 교체하지 않습니다. 파일 자체를 다시 대조하려면 [소스·바이너리 대응 검사](../upstream/pairing.md)와 [출처 목록 재계산](../upstream/origins.md)을 따릅니다. 생성한 JSON은 `build/`에만 둡니다.
