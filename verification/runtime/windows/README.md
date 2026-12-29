# 5.1.0-Beta-2 · Windows 전용 원본 시험 5건

[macOS의 기본 시험](../line51.md#전체-프로젝트의-기본-시험)에서 `@EnabledOnOs(OS.WINDOWS)`로 건너뛴 [EgovFilesTest 1건](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesTest.java#L238-L242)과 [EgovFilesSecurityTest 4건](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/Foundation/org.egovframe.rte.fdl.filehandling/src/test/java/org/egovframe/rte/fdl/filehandling/EgovFilesSecurityTest.java#L80-L119)만 대상으로 한다. [공통 교차 OS 시험](../../platform.md)과 별개이며 Windows 전체 모듈의 결과가 아니다.

## Windows Server 2025 실측

[검증 브랜치 실행 52456741973](https://github.com/leejongyoung/egovframe-backport/actions/runs/52456741973) · 시도 1 · Temurin 17.0.21.1 amd64 · Maven 3.9.16에서 **5/5 통과**, 실패·오류·건너뜀 0건. [보관한 요약](result.json)의 메서드 다섯 개를 고정 소스에서 추출한 목록과 다시 대조하고, 원격 ZIP의 크기와 SHA-256도 확인했다. 검증 브랜치만 push로 실행했고 [저장소 워크플로](../../../.github/workflows/windows-tests.yml)는 수동 실행 전용이다.

원본은 `* text=auto`를 사용한다. Windows에서 `core.autocrlf=false`만 지정한 첫 시도는 루트 POM 해시 불일치로 **시험 전**에 중단됐다. 보관본은 `core.eol=lf`까지 지정한 새 실행이다. 해시 기준이나 시험 선택 범위는 바꾸지 않았다.

## Windows에서 실행

**PowerShell 7.4 이상**에서 이 저장소 루트를 연다. Git, tar, Python 3.12 이상(`python`), JDK 17(`JAVA_HOME`), Maven 3.9.16(`mvn.cmd`) 및 네트워크가 필요하다. 경로 길이 제한을 피하려면 짧은 작업 경로를 쓴다. 원본의 드라이브 상대 경로 시험은 `C:`를 사용하므로 Java 임시 디렉터리도 `C:`에 둔다. WSL이나 `-Dos.name` 변경은 대체 수단이 아니다.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
chcp.com 65001 | Out-Null
$run = Join-Path 'C:\' ('egov-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$tmp = Join-Path $run 'tmp'
$env:JAVA_TOOL_OPTIONS = "-Dfile.encoding=UTF-8 -Djava.io.tmpdir=$tmp"
$src = Join-Path $run 'src'
$db = Join-Path $run 'objects.git'
$repo = Join-Path $run 'repo'
$settings = (Resolve-Path 'verification/web-sample/settings.xml').Path
$tag = 'refs/tags/v5.1.0-Beta-2'
$rev = '617153f5854ed707b93a3783f2b95743035460b1'
New-Item -Type Directory -Path $src,$repo,$tmp | Out-Null
Write-Host $run
git init --bare -q $db
git -C $db fetch --no-tags --depth=1 https://github.com/eGovFramework/egovframe-runtime.git "${tag}:${tag}"
if ((git -C $db rev-parse "$tag^{commit}") -ne $rev) { throw '태그 대상 불일치' }
git -C $db -c core.autocrlf=false -c core.eol=lf archive -o "$run/runtime.tar" $rev
tar -xf "$run/runtime.tar" -C $src
$cases = python -X utf8 -m tools.windows_cases --source $src --selector
if ($LASTEXITCODE -ne 0 -or !$cases) { throw '원본 시험 선택 실패' }
mvn.cmd -B -ntp -f "$src/pom.xml" -s $settings -gs $settings "-Dmaven.repo.local=$repo" `
  -pl :egovframe-rte-fdl-filehandling -am "-Dtest=$cases" '-Dsurefire.failIfNoSpecifiedTests=false' clean test
if ($LASTEXITCODE -ne 0) { throw 'Maven 실패' }
$reports = Join-Path $src 'Foundation/org.egovframe.rte.fdl.filehandling/target/surefire-reports'
python -X utf8 -m tools.windows_cases --source $src --reports $reports
if ($LASTEXITCODE -ne 0) { throw '시험 기록 불일치' }
```

## 판독 기준

[판독기](../../../tools/windows_cases.py)는 루트와 모듈 POM, `EgovFiles.java`, 두 시험 소스의 SHA-256을 확인하고 원본에서 메서드를 추출한다. 선행 모듈에는 선택한 시험이 없으므로 `failIfNoSpecifiedTests=false`를 사용한다. 이때 대상 시험이 하나도 실행되지 않아도 Maven은 성공할 수 있다.

**Maven 종료 코드 0과 판독기 성공이 모두 필요하다.** `TEST-*.xml` 두 개에서 같은 Windows·아키텍처·Java 17 버전, 각 클래스와 메서드의 정확한 일치, 중복 없이 1건과 4건, 실패·오류·건너뜀과 재시도 흔적 없음을 요구한다. JSON의 `cases`는 실제 XML에서 읽은 `클래스#메서드`다. 원본 XML에는 개인 경로가 있으므로 저장소에 올리지 않는다.

다른 기기에서 판독할 때는 같은 커밋의 압축을 푼 경로를 `--source`로, 해당 실행의 두 XML만 복사한 경로를 `--reports`로 지정한다. XML 속성만으로는 실행한 소스의 출처나 실행 시점을 증명할 수 없으므로 새 작업 경로에서 태그 확인부터 진행하고 Maven 결과와 함께 해석한다. macOS 집계의 건너뜀 5건은 그대로 유지한다.
