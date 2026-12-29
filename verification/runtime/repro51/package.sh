#!/bin/bash
# 컨테이너 안에서만 실행한다. 원본 JAR이나 센터 파일은 패키징에 넣지 않는다.
set -euo pipefail
[[ $EUID != 0 ]]
export HOME=/tmp/home LC_ALL=C.UTF-8 TZ=Asia/Seoul MAVEN_SKIP_RC=true
export MAVEN_OPTS="-Duser.home=$HOME -Duser.timezone=$TZ"
mkdir "$HOME"
cd /input
files=(pom.xml */*/pom.xml)
for project; do files+=("$project/target/classes"); done
IFS=,
for mask in 077 022; do
    umask "$mask"
    tree=/tmp/tree-$mask
    mkdir "$tree" "/output/$mask"
    # 두 사본 모두 원래 실행 비트 유무를 보존하고, 추출과 생성에 같은 마스크를 쓴다.
    tar --mode='u=rwX,go=rX' -cf - "${files[@]}" | tar --no-same-permissions -xf - -C "$tree"
    mvn -V -B -o -ntp -s /settings.xml -gs /settings.xml -f "$tree/pom.xml" \
        -Dmaven.repo.local="/tmp/repo-$mask" -Dmaven.repo.local.tail=/dependencies,/plugins \
        -pl "$*" org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
    cp "$tree"/*/*/target/*-5.1.0.jar "/output/$mask/"
done
