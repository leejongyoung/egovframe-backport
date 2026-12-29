# 공개 바이너리 JAR 대조

[관리 좌표](coordinates.csv) 334개 중 일반 모듈 322개의 [공식 Maven 저장소](https://maven.egovframe.go.kr/maven/) 기본 JAR을 확인했다. [대조표](checksums.csv)에 기록한 본문 크기 합계는 102,626,016바이트다. 나머지 12개는 POM 전용 BOM으로 `not-applicable`이며 URL·해시·크기는 비워 두었다. 태그별로 중복 집계하지 않으며, 좌표별 적용 태그는 관리 좌표의 `tags`를 참조한다.

`url`은 `group`의 점을 `/`로 바꾼 경로 아래 `artifact/version/artifact-version.jar`를 붙인 공개 주소다. 브라우저에서 리디렉션 없이 받은 HTTP 200 응답의 ZIP 시작 표식을 확인하고, 파일 전체 바이트 수(`bytes`)와 Web Crypto로 계산한 SHA-256 소문자 16진수(`sha256`)를 `found` 행에 기록했다. **센터가 공표하거나 서명한 체크섬이 아니라 수집 당시 직접 계산한 관측값**이다. JAR은 저장소에 포함하지 않았고 압축을 풀거나 실행하지 않았다. 소스·POM·다른 분류자의 파일에는 이 값을 적용하지 않는다.

## 로컬 캐시와 비교

저장소 루트에서 Python 3.12 이상으로 실행한다. 캐시에 없는 파일은 내려받지 않으며 대조표나 캐시를 변경하지 않는다.

```sh
# 기본 캐시(~/.m2/repository)에서 한 좌표만 비교
python3 -m tools.checksums io.micrometer:micrometer-core:1.15.12-egov.2

# 전체 비교 (별도 캐시를 쓰면 실제 저장소 루트를 지정)
python3 -m tools.checksums
python3 -m tools.checksums --repository ./build/maven-repository
```

각 좌표와 결과를 탭으로 구분하고 마지막 줄에 결과별 개수를 출력한다. `url`을 파일 경로로 쓰지 않고 좌표에서 상대 경로를 계산한다. 크기가 같을 때만 파일을 순차적으로 읽어 해시를 계산한다.

| 결과 | 의미 |
|---|---|
| `match` | 크기와 해시가 모두 일치 |
| `size-mismatch`, `sha256-mismatch` | 크기 또는 같은 크기 파일의 해시 불일치 |
| `local-missing` | 로컬 캐시에 해당 파일이 없음 |
| `unreadable`, `outside-cache` | 일반 파일이 아니거나 읽기 실패, 또는 링크가 캐시 밖을 가리킴 |
| `reference-missing`, `reference-unknown` | 원격 관측이 각각 HTTP 404·410(`missing`) 또는 확인 불가(`unknown`)여서 대조 기준이 없음 |
| `not-applicable` | JAR 비교 대상이 아닌 BOM |

종료 코드는 일치 또는 대상 외만 있으면 `0`, 불일치나 확인 불가가 하나라도 있으면 `1`, 잘못된 인자·목록에 없는 좌표·대조표 형식 오류는 `2`다. 부분 캐시에서 전체 비교 시 누락도 `1`로 처리하므로 필요한 좌표만 지정할 수 있다.

일치는 기록된 바이트와의 동일성을 확인할 뿐 출처 인증, 실제 배포 여부, 패치 내용이나 보안 효과를 보장하지 않는다. 불일치 시에는 캐시와 공개 주소의 동일 좌표 여부부터 확인하고 대조표를 로컬 값으로 자동 교체하지 않는다.
