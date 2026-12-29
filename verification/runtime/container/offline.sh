#!/bin/bash
set -euo pipefail
umask 077
export JAVA_HOME=/opt/java/openjdk HOME=/tmp/home LC_ALL=C.UTF-8 TZ=UTC
export PATH="$JAVA_HOME/bin:/usr/share/maven/bin:/usr/bin:/bin"
export MAVEN_SKIP_RC=true MAVEN_CONFIG="$HOME/.m2" MAVEN_OPTS="-Duser.home=$HOME"

# 이미지 대상과 요청 계열이 다르면 Maven을 실행하지 않는다.
case "$1:${2-}" in
    line43:line43) goals=(clean package) ;;
    line43:control43) goals=(-pl '!Presentation/spring-modules-validation' clean package) ;;
    line51:line51) goals=(clean verify) ;;
    *) echo '이미지와 빌드 대상이 일치하지 않습니다.' >&2; exit 2 ;;
esac
if (( EUID == 0 )); then
    echo 'root 실행은 허용하지 않습니다.' >&2
    exit 2
fi
if (( $# == 3 )); then
    # 두 번의 빌드에서는 stdout을 결과 tar 전용으로 둔다.
    exec 3>&1 1>&2
    umask 022
elif (( $# != 2 )); then
    exit 2
fi
printf 'target=%s uid=%s platform=linux/%s goals=%s\n' "$2" "$EUID" "$(uname -m)" "${goals[*]}"
mkdir "$HOME" /tmp/source /tmp/repository
# 이전 빌드 산출물은 제외하고, 두 입력 모두 컨테이너 전용 tmpfs에서만 변경한다.
# 원본 압축을 풀 때 사용한 호스트 umask가 내장 POM·리소스의 ZIP 모드에 섞이지 않게 한다.
tar -C /input/source --exclude=target --mode='u=rwX,go=rX' -cf - . | tar -C /tmp/source -xf -
cp -R /input/repository/. /tmp/repository/
chmod -R u+rwX /tmp/repository
cd /tmp/source
build=(mvn -V -B -ntp -o -s /input/settings.xml -gs /input/settings.xml
       -Dmaven.repo.local=/tmp/repository -fae -Dmaven.test.skip=true)
if (( $# == 2 )); then
    exec "${build[@]}" "${goals[@]}"
fi

# 복사 직후의 실제 입력을 비교한다. 소유자·수정 시각은 지문에서 제외한다.
fingerprint() {
    tar --sort=name --mtime=@0 --owner=0 --group=0 -C "$1" -cf - . | sha256sum | cut -d' ' -f1
}
fingerprint /tmp/source > /tmp/source.sha256
fingerprint /tmp/repository > /tmp/repository.sha256
sha256sum /input/settings.xml | cut -d' ' -f1 > /tmp/settings.sha256
status=0
"${build[@]}" "-Dproject.build.outputTimestamp=$3" "${goals[@]}" 3>&- || status=$?
cd /tmp
printf '%s\n' "$status" > maven.exit
shopt -s nullglob
tar -cf - source.sha256 repository.sha256 settings.sha256 maven.exit \
    source/pom.xml source/*/*/pom.xml source/*/*/target/*.jar >&3
exit "$status"
