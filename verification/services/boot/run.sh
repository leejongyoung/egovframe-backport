#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$(dirname "$0")/../../.."
if [[ $# != 0 || -z ${JAVA_HOME:-} || ! -x $JAVA_HOME/bin/java ]] || ! "$JAVA_HOME/bin/java" -version 2>&1 | grep -q 'version "17\.'; then
    echo 'JAVA_HOME을 JDK 17로 지정하고 bash verification/services/boot/run.sh를 실행하세요.' >&2
    exit 2
fi
work=$PWD/build/phase9/26
repo=${EGOV_MAVEN_REPO:-$work/repo}
settings=$PWD/verification/web-sample/settings.xml
mkdir -p "$work" "$repo"
repo=$(cd "$repo" && pwd)
run=$(mktemp -d "$work/run.XXXXXXXX")
mkdir "$run/boot"
cp -R verification/services/boot/{pom.xml,src} "$run/boot/"
cd "$run/boot"
mvn -B -ntp -V -s "$settings" -gs "$settings" -Dmaven.repo.local="$repo" package
report=target/surefire-reports/TEST-org.egovframe.backport.boot.BootSampleTest.xml
python3 - "$report" <<'PY'
import sys
import xml.etree.ElementTree as ET

suite = ET.parse(sys.argv[1]).getroot()
cases = suite.findall('testcase')
if len(cases) != 3 or any(case.find(tag) is not None for case in cases for tag in ('failure', 'error', 'skipped')):
    sys.exit('Boot HTTP 시험 3건이 모두 통과하지 않았습니다.')
PY
printf 'Boot HTTP 시험 3건 통과 · 결과: %s/%s\n' "$PWD" "$report"
printf '실행: java -jar %s/target/boot-sample-1.0.0.jar\n' "$PWD"
