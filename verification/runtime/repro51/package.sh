#!/bin/bash
# 컨테이너 안에서만 실행한다. 원본 JAR이나 센터 파일은 패키징에 넣지 않는다.
set -euo pipefail
[[ $EUID != 0 ]]
mask=$1
shift
umask "$mask"
flags=()
export HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul MAVEN_SKIP_RC=true
if [[ -n ${SOURCE_DATE_EPOCH:-} ]]; then
    TZ=UTC
    flags+=("-Dproject.build.outputTimestamp=$SOURCE_DATE_EPOCH")
fi
export MAVEN_OPTS="-Duser.home=$HOME -Duser.timezone=$TZ"
mkdir "$HOME"
cd /input
files=(pom.xml */*/pom.xml)
for project; do files+=("$project/target/classes"); done
IFS=,
tree=/tmp/tree
mkdir "$tree"
# 추출과 생성에 같은 마스크를 적용하며 원래 실행 비트 유무만 유지한다.
tar --mode='u=rwX,go=rX' -cf - "${files[@]}" | tar --no-same-permissions -xf - -C "$tree"
mvn -V -B -o -ntp -s /settings.xml -gs /settings.xml -f "$tree/pom.xml" \
    -Dmaven.repo.local=/tmp/repo -Dmaven.repo.local.tail=/dependencies,/plugins \
    "${flags[@]}" -pl "$*" org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
cp "$tree"/*/*/target/*-5.1.0.jar /output/
