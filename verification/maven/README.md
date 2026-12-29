# Maven 3.9.16 준비와 계열별 격리 실행

저장소 루트에서 Python 3.12 이상을 사용한다. `setup`은 Maven만 설치하고, `run`은 [공통 회귀 시험](../README.md)을 한 계열씩 실행한다. 실행환경 원본의 전체 빌드나 재배포 승인을 뜻하지 않는다.

## 배포본 준비

Linux·macOS·Windows 모두 같은 명령을 쓴다. `python`이 없는 환경에서는 `python3`를 사용한다. `--output`은 **아직 없는** Maven 홈이다. 시스템 설치와 `PATH`를 바꾸지 않는다.

```sh
python -m verification.maven.setup --output build/phase10/27/maven
```

- 2026-12-29 KST 확인: Maven Central의 [Apache Maven 3.9.16](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/) `apache-maven-3.9.16-bin.tar.gz`와 [공식 SHA-512](https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.tar.gz.sha512). 설치 시에는 원격 체크섬을 새로 신뢰하지 않고 [입력 원장](../../artifacts/build-inputs.json)의 `reference_tools`에서 이 URL에 고정된 SHA-512를 사용한다. 서명이나 배포자 신원을 검증하는 절차는 아니다.
- 이미 받은 파일이 있으면 같은 명령에 `--archive 파일경로`를 추가한다. 이 경우 인터넷에 접속하지 않는다. 두 방식 모두 해시가 일치해야 압축을 풀고 `bin/mvn`과 `bin/mvn.cmd`를 확인한 뒤 설치 경로로 옮긴다. 실패하면 기존 설치를 덮어쓰거나 다른 버전으로 대체하지 않는다.
- [원본 시험 워크플로](../../.github/workflows/native.yml)는 이 설치 단계만 공유한다. 실행환경 원본에는 아래의 공통 시험 프로필을 적용하지 않는다. 원본 빌드 방법은 [4.3.2](../runtime/line43.md)와 [5.1.0-Beta-2](../runtime/line51.md)를 따른다.

## 공통 시험 실행

[기준 JDK](../jdks.csv)를 설치하고 `JAVA_HOME`을 `line43`은 JDK 8, `line51`은 JDK 17의 홈으로 지정한다. 아래 예에서 `JDK8_HOME`과 `JDK17_HOME`은 각 JDK의 실제 설치 경로를 담은 환경 변수다. Windows에서는 `export JAVA_HOME="$JDK8_HOME"` 대신 PowerShell의 `$env:JAVA_HOME = $env:JDK8_HOME`을 쓰고 17도 같은 방법으로 바꾼다. 긴 경로 제한이 있으면 설치·작업 경로를 짧게 지정한다.

```sh
export JAVA_HOME="$JDK8_HOME"
python -m verification.maven.run --maven build/phase10/27/maven --work build/phase10/27/work --line line43
export JAVA_HOME="$JDK17_HOME"
python -m verification.maven.run --maven build/phase10/27/maven --work build/phase10/27/work --line line51
```

- `--check`를 추가하면 Maven과 실행 JVM의 버전만 판정한다. `run`은 지정된 설치를 사용하며 배포본을 다시 내려받거나 설치 후 변경 여부를 재검증하지 않는다.
- 매번 새 홈과 임시 디렉터리를 만들고 `MAVEN_SKIP_RC=1`로 사용자 초기화 스크립트를 건너뛴다. 기존 `MAVEN_ARGS`, `MAVEN_OPTS` 및 JVM 옵션을 물려받지 않는다. [공통 설정](../web-sample/settings.xml)을 `-s`와 `-gs`에 모두 지정한다. `--work`에는 개인 저장소가 아닌 전용 경로를 쓴다. `-Dmaven.repo.local`은 그 아래 `line43/repository` 또는 `line51/repository`다.
- 처음에는 [Central](https://repo.maven.apache.org/maven2/)과 [센터](https://maven.egovframe.go.kr/maven/)에서 의존성과 플러그인을 받는다. 같은 계열의 캐시가 준비된 뒤 `--offline`을 추가하면 Maven `-o`로 재실행한다. 캐시가 부족하면 온라인으로 전환하지 않는다. 이 옵션은 운영체제의 네트워크 차단이 아니다.
- [공통 POM](../pom.xml)에 선택한 프로필 하나로 `clean test dependency:build-classpath`를 실행한다. 종료 코드와 `verification/target/surefire-reports/`를 함께 확인한다. `target/`은 공용이므로 병렬 실행하지 말고 다음 `clean` 전에 필요한 결과를 따로 보관한다. 클래스 경로, 원시 로그, 캐시와 배포본은 게시하지 않는다.

설치 오류·캐시 분리·버전 오판 방지 시험은 JDK와 네트워크 없이 `python -m unittest verification.maven.test_maven`으로 실행한다.
