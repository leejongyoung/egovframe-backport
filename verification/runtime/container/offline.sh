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
printf 'target=%s uid=%s platform=linux/%s goals=%s\n' "$2" "$EUID" "$(uname -m)" "${goals[*]}"
mkdir "$HOME" /tmp/source /tmp/repository
# 이전 빌드 산출물은 제외하고, 두 입력 모두 컨테이너 전용 tmpfs에서만 변경한다.
tar -C /input/source --exclude=target --mode=u+rwX -cf - . | tar -C /tmp/source -xf -
cp -R /input/repository/. /tmp/repository/
chmod -R u+rwX /tmp/repository
cd /tmp/source
exec mvn -V -B -ntp -o -s /input/settings.xml -gs /input/settings.xml \
    -Dmaven.repo.local=/tmp/repository -fae -Dmaven.test.skip=true "${goals[@]}"
