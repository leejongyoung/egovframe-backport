# 모듈별 수정 소스 출처 단서

[출처 목록](origins.csv)은 네 실행환경 태그의 관리 좌표 중 BOM 12개를 제외한 **고유 모듈 322개**를 담습니다. `group,artifact,version`(GAV)으로 [POM과 SCM 주소](../artifacts/poms.csv), [소스 JAR](sources.csv), [바이너리 JAR](../artifacts/checksums.csv)의 URL과 SHA-256을 찾을 수 있습니다. 해시는 관측한 파일을 식별합니다. **이 소스로 이 바이너리를 빌드했다는 증거는 아닙니다.**

## 한 행에서 확인할 수 있는 것

- `tags`는 이 좌표를 관리하는 [실행환경 태그](../artifacts/releases.csv)입니다. `spring-ai-commons`, `spring-ai-model`, `spring-data-mongodb` 각 한 좌표는 태그가 둘이어서 `;`로 연결합니다. 태그별 325행을 합칠 때 실행환경 커밋과 루트 POM 속성만 구분하고, 목록에서 생략한 빌드 속성까지 모듈 관측값이 모두 같아야 합니다.
- `scm=match`는 POM의 SCM 주소가 기존 목록과 같다는 뜻입니다(318개). 4개는 직접 선언이 없습니다. `scm_tag`는 322개 모두 `not-declared`입니다. 실행환경 태그를 수정 소스의 태그로 간주하지 않습니다.
- `binary_version`과 `source_version`은 각 JAR 주 매니페스트의 `Implementation-Version`입니다. 바이너리 322개와 소스 8개에서 관리 버전과 일치하며 나머지 소스는 `not-declared`입니다.
- `pom_revision`은 `nebula_Full_Change`, `source_revision`과 `jar_revision`은 각 JAR의 `Full-Change`에서 얻은 40자리 16진수입니다. 빈칸은 해당 형식의 값이 없다는 뜻입니다. `revision_check=match`는 Micrometer 8개에서 세 선언이 같다는 뜻이며, 나머지 314개는 `insufficient`입니다. 저장소의 실제 커밋이나 센터 수정 내역을 확인한 것은 아닙니다.
- `source_root_build`와 `source_embedded_pom`은 소스 JAR 최상위 빌드 파일과 `META-INF/maven` 아래 해당 모듈 POM의 존재 여부입니다. 최상위 빌드 파일은 모두 `absent`입니다. 재빌드는 수행하지 않았고 322개 모두 `assessment=insufficient-evidence`입니다. 수정 소스의 고정 커밋과 해당 배포 파일을 연결하는 빌드 기록은 [이슈 #503](https://github.com/eGovFramework/egovframe-runtime/issues/503)의 확인 대상입니다.

## 다시 만들고 대조하기

저장소 루트에서 [검증 캐시](cache.md)와 태그별 원본 XML을 준비한 뒤 [소스 대응표](pairing.md)와 [재현 근거](../artifacts/reproducibility.md)를 같은 입력으로 만듭니다.

```sh
python3 -m tools.pairs --repository build/phase3/maven --output build/phase3/pairs.csv
python3 -m tools.reproducibility --repository build/phase3/maven --output build/phase3/reproducibility.csv
python3 -m tools.origins check
```

`check`는 두 CSV에서 목록을 다시 계산해 저장된 파일과 바이트 단위로 대조합니다. 입력 위치가 다르면 `--pairs 파일 --reproducibility 파일`로 지정합니다. 누락·중복, 고정 해시나 태그 불일치, 리비전 충돌은 목록을 쓰기 전에 오류로 처리합니다. 근거 변경을 검토한 경우에만 `python3 -m tools.origins write`로 갱신합니다. 출력은 GAV 순서, UTF-8, LF로 고정합니다.
