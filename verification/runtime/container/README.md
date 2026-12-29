# 실행환경 전체 빌드의 오프라인 재실행

**이미지 준비와 캐시 채우기만 온라인으로 한다.** 실제 실행은 로컬 이미지 ID, `--pull=never`, `--network=none`, Maven `-o`를 함께 쓴다. 4.3.2 원본의 `FieldChecks` 컴파일 오류를 성공으로 바꾸거나 대조군으로 자동 재시도하지 않는다.

2026-12-29에 Linux arm64 컨테이너에서 네트워크를 끄고 세 차례 실행했다. Temurin 8u504 원본은 31개 중 30개 성공, MVC만 `FieldChecks` 누락으로 실패했다. 같은 이미지에서 센터 validation을 쓴 대조군은 30/30, Temurin 17.0.20.1에서 Beta-2는 34/34 성공했다. 호스트와 실패 원인 및 성공 프로젝트 수가 같았다. 이 실험은 시험을 생략한 패키징 확인이며 [파일 비교](../../../artifacts/rebuild-report.md)는 별도 호스트 빌드로 수행했다.

## 1. 공식 이미지 준비

2026-12-29 기준 [Dockerfile](Dockerfile)은 Docker Official Image `library/maven`의 **다중 플랫폼 인덱스**를 SHA-256으로 고정했다. 태그가 이동해도 같은 인덱스를 요청한다. 로컬 Linux 컨테이너 엔진과 BuildKit, Python 3.12 이상, 일반 사용자 계정이 필요하다. 아래는 저장소 루트에서 Bash로 실행한다. `linux/amd64`를 쓰려면 준비와 실행 양쪽의 `platform`을 함께 바꾼다. 다른 플랫폼의 성공을 보장하지 않는다.

| 대상 | 공식 이미지 태그 정보 | 인덱스 SHA-256 |
| --- | --- | --- |
| 4.3.2 원본·대조군 | [Maven 3.9.16 · Temurin 8](https://hub.docker.com/v2/repositories/library/maven/tags/3.9.16-eclipse-temurin-8) | `0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175` |
| 5.1.0-Beta-2 원본 | [Maven 3.9.16 · Temurin 17](https://hub.docker.com/v2/repositories/library/maven/tags/3.9.16-eclipse-temurin-17) | `1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584` |

```bash
set -euo pipefail
platform=linux/arm64
out=build/phase7/15
mkdir -p "$out"
for line in line43 line51; do
  name="$line-${platform#linux/}"
  docker build --load --platform "$platform" --network=none --target "$line" \
    -t "egovframe-runtime:$name" verification/runtime/container
  docker image inspect --format '{{.Id}}' "egovframe-runtime:$name" > "$out/$name.iid"
done
```

`docker build --network=none`은 Docker가 베이스를 찾고 내려받는 동작까지 막지 않는다. 이 단계는 연결된 환경에서 끝낸다. 컨텍스트에는 Dockerfile과 [실행 스크립트](offline.sh)만 넣는다. `.iid`는 위 인덱스가 아니라 **로컬에서 생성한 이미지**의 ID다. 준비가 실패했거나 스크립트·베이스가 바뀌면 이전 ID를 쓰지 말고 이 단계를 다시 완료한다. `.iid`나 Docker 데몬을 신뢰할 수 없다면 실행하지 않는다.

## 2. 계열·대조군마다 별도 캐시 준비

[4.3.2 절차 A와 B](../line43.md), [5.1.0-Beta-2 절차](../line51.md)의 태그·커밋 확인과 `git archive` 추출, **빈 전용 저장소에서의 전체 패키징**까지만 각자 수행한다. 선택 MVC 시험은 필요 없다. 이 단계에는 GitHub, [Central](https://repo.maven.apache.org/maven2/), [센터](https://maven.egovframe.go.kr/maven/) 접속이 필요하다. Maven 3.9.16, 해당 JDK와 [공통 설정](../../web-sample/settings.xml)을 `-s`·`-gs` 양쪽에 쓰고, 전역 설치나 배포 없이 `-Dmaven.repo.local=절대경로`로 분리한다. `dependency:go-offline`만으로 플러그인과 전이 의존성이 모두 준비됐다고 판단하지 않는다.

| 작업 | Git 아카이브를 푼 디렉터리 | 전용 캐시 | 실제 Maven 목표 (`-fae -Dmaven.test.skip=true` 공통) |
| --- | --- | --- | --- |
| 4.3.2 원본 | `source43` | `maven43` | `clean package` |
| 4.3.2 대조군 | `control43` | `maven-control43` | `-pl '!Presentation/spring-modules-validation' clean package` |
| 5.1.0-Beta-2 원본 | `source51` | `maven51` | `clean verify` |

4.3.2 원본은 캐시 준비 중에도 MVC에서 `FieldChecks`를 찾지 못할 수 있다. 다운로드 오류가 없는지 따로 확인한다. 소스와 캐시를 함께 쓰거나 캐시끼리 합치지 않는다. `~/.m2`, 자격 증명 파일, Git 작업 복사본(`.git` 포함), 다른 사용자가 수정할 수 있는 경로는 입력하지 않는다. 두 입력은 실행 중 변경하지 않는다. 플랫폼별 의존성이 빠지면 해당 플랫폼에서 준비 단계를 다시 수행한다. 오프라인 실행에 네트워크 옵션을 추가하지 않는다.

## 3. 오프라인 실행과 판독

앞 절차의 작업 루트가 다르면 `r43`, `r51`을 각 `mktemp` 결과로 지정한다. 아래 예시는 같은 상위 디렉터리에 여섯 입력이 있는 경우다. 개별 명령의 종료 코드는 Docker와 Maven에서 그대로 반환한다. 예시는 원본의 실패가 나머지 실행을 막지 않도록 작업별 코드와 로그를 남긴다.

```bash
platform=linux/arm64
r43=build/phase7
r51=build/phase7
logs=$(mktemp -d build/phase7/15/logs-XXXXXXXX)
replay() {
  local job=$1 status=0
  shift
  python3 -m verification.runtime.container.run --platform "$platform" "$@" \
    > "$logs/$job.log" 2>&1 || status=$?
  printf '%s: exit=%s log=%s\n' "$job" "$status" "$logs/$job.log"
}
replay line43 --line line43 --source "$r43/source43" --repository "$r43/maven43"
replay control43 --line line43 --source "$r43/control43" --repository "$r43/maven-control43" --exclude-validation
replay line51 --line line51 --source "$r51/source51" --repository "$r51/maven51"
```

- [실행기](run.py)는 [루트 POM](../../../artifacts/releases.csv)과 해당 계열의 [spring-core JAR](../../../artifacts/checksums.csv)을 SHA-256으로 확인한다. 원본 4.3.2에는 validation 0.9 JAR을 허용하지 않는다. 대조군은 해당 [센터 JAR·POM](../../../artifacts/validation-inputs.md)의 크기·SHA-256과 `_remote.repositories`의 `egovframe` 표기를 요구한다. 이는 전체 트리나 캐시 파일 전부에 대한 검증이 아니다.
- 소스·캐시·설정은 [읽기 전용 바인드 마운트](https://docs.docker.com/engine/storage/bind-mounts/)다. 호스트의 비루트 UID:GID로 실행하므로 해당 계정이 읽을 수 있어야 한다. 루트 파일시스템은 읽기 전용이며 권한을 추가하지 않는다. 환경 변수를 비우고 Maven 초기화 스크립트를 건너뛴다. 외부 인터페이스 없이 [루프백만](https://docs.docker.com/engine/network/drivers/none/) 남는다.
- 매 실행마다 새 `/tmp` [tmpfs](https://docs.docker.com/engine/storage/tmpfs/)에 홈, 소스(`target` 제외), Maven 저장소 복사본을 만든다. 상한 2 GiB 외에 JVM용 메모리도 필요하다. 종료 시 복사본과 생성 JAR은 사라진다. 호스트 원본의 소유자·권한은 바꾸지 않는다. 로그에는 이미지 ID·대상·UID·플랫폼·목표와 Maven/JDK 버전, Reactor Summary가 남는다.
- [호스트 기준](../line43.md)은 원본 31개 중 MVC 하나만 `RteFieldChecks.java`의 `FieldChecks` 누락으로 실패, 대조군 30개 성공이다. [5.1 기준](../line51.md)은 34개 성공이다. 종료 코드와 실패 모듈·원인을 함께 비교한다. `offline mode`와 의존성·플러그인 해석 오류, 입력 검사 실패, 이미지·마운트·메모리 오류는 같은 소스 실패가 아니다. 대조군은 전체 소스 성공이 아니다. 시험 컴파일·실행, 배포본과의 바이트 일치, 공급자의 실제 빌드 환경은 검증하지 않는다.
