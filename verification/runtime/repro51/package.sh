#!/bin/bash
# 컨테이너 안에서만 실행한다. 원본 JAR이나 센터 파일은 패키징에 넣지 않는다.
set -euo pipefail
[[ $EUID != 0 ]]
mode=$1
mask=$2
shift 2
umask "$mask"
flags=()
export HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul MAVEN_SKIP_RC=true
if [[ -n ${SOURCE_DATE_EPOCH:-} ]]; then
    TZ=UTC
    flags+=("-Dproject.build.outputTimestamp=$SOURCE_DATE_EPOCH")
fi
export MAVEN_OPTS="-Duser.home=$HOME -Duser.timezone=$TZ"
tree=/tmp/tree
mkdir "$HOME" "$tree" /tmp/repo
goals=()
case "$mode" in
    compile)
        # 입력은 호스트 작업 트리가 아니라 검증한 Git 아카이브 한 파일이다.
        printf '%s  /input\n' "$ARCHIVE_SHA256" | sha256sum -c -
        tar --no-same-permissions -xf /input -C "$tree"
        [[ -z $(find "$tree" \( -name target -o -name '*.class' -o -name '*.jar' \) -print -quit) ]]
        goals=(clean compile)
        ;;
    repack)
        cd /input
        files=(pom.xml */*/pom.xml)
        for project; do files+=("$project/target/classes"); done
        tar --mode='u=rwX,go=rX' -cf - "${files[@]}" | tar --no-same-permissions -xf - -C "$tree"
        ;;
    *) exit 2 ;;
esac
cd "$tree"
IFS=,
timeout -k 5s 180s mvn -V -B -o -ntp -s /settings.xml -gs /settings.xml -f "$tree/pom.xml" \
    -Dmaven.repo.local=/tmp/repo -Dmaven.repo.local.tail=/dependencies,/plugins \
    "${flags[@]}" -pl "$*" "${goals[@]}" org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
if [[ $mode == compile ]]; then
    for project; do
        receipt="/output/compiler/$project"
        mkdir -p "$receipt"
        cp "$project"/target/maven-status/maven-compiler-plugin/compile/default-compile/{inputFiles,createdFiles}.lst "$receipt/"
        (cd "$project/target/classes" && find . -type f -exec sha256sum {} +) > "$receipt/classes.sha256"
    done
fi
cp "$tree"/*/*/target/*-5.1.0.jar /output/
