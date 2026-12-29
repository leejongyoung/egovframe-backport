#!/usr/bin/env bash
# Linux에서 동적 attach를 금지한 대조군 하나만 실행한다. macOS 결과와 합산하지 않는다.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $# != 1 || ( $1 != original && $1 != premain ) ]]; then
    echo '사용법: bash verification/runtime/controls/macos-logging.sh original|premain' >&2
    exit 2
fi
module=Boot/org.egovframe.boot.starter.logging
db=build/phase5/runtime/objects.git
rev=617153f5854ed707b93a3783f2b95743035460b1
test "$(git -C "$db" rev-parse 'refs/tags/v5.1.0-Beta-2^{commit}')" = "$rev"
image=$(<build/phase9/12/line51-arm64.iid)
[[ $image =~ ^sha256:[0-9a-f]{64}$ && $(id -u) != 0 ]]
mkdir -p build/phase11/14
work=$(mktemp -d "$PWD/build/phase11/14/$1-XXXXXXXX")
echo "실험 폴더: $work"
mkdir "$work/src"
git -C "$db" archive "$rev" pom.xml "$module" | tar -xf - -C "$work/src"
if [[ $1 = premain ]]; then
    GIT_CEILING_DIRECTORIES="$work" git -C "$work/src" apply --whitespace=error \
        "$PWD/verification/runtime/controls/macos-logging.patch"
fi
status=0
docker run --rm --pull=never --platform linux/arm64 --network none --read-only \
    --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt no-new-privileges \
    --cpus 2 --memory 1536m --tmpfs /tmp:rw,nodev,nosuid,size=512m,mode=1777 \
    --mount "type=bind,src=$PWD/build/phase7/maven51,dst=/repo,readonly" \
    --mount "type=bind,src=$PWD/verification/web-sample/settings.xml,dst=/settings.xml,readonly" \
    --mount "type=bind,src=$work/src,dst=/source" -w /source --entrypoint /usr/bin/env "$image" \
    -i HOME=/tmp JAVA_HOME=/opt/java/openjdk PATH=/opt/java/openjdk/bin:/usr/share/maven/bin:/usr/bin:/bin \
    LC_ALL=C.UTF-8 TZ=Asia/Seoul MAVEN_SKIP_RC=1 \
    JAVA_TOOL_OPTIONS='-XX:+DisableAttachMechanism -Duser.home=/tmp -Djava.io.tmpdir=/tmp -Dfile.encoding=UTF-8' \
    mvn -V -B -ntp -o -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/repo \
        -f "$module/pom.xml" clean test > "$work/maven.log" 2>&1 || status=$?
echo "실행 종료: $status"
if [[ $status != 0 && $status != 1 ]]; then exit "$status"; fi
"$(mise where python@3.12.16)/bin/python3" -B - "$work/src" "$module" "$status" <<'PY'
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from verification.runtime.native.cases import collect

source = Path(sys.argv[1])
module = source / sys.argv[2]
java = module / 'src/test/java'
expected = {(str(path.relative_to(java).with_suffix('')).replace('/', '.'), name)
            for path in java.rglob('*Test.java')
            for name in re.findall(r'@Test\s+void (\w+)\(\)', path.read_text(encoding='utf-8'))}
reports = list((module / 'target/surefire-reports').glob('TEST-*.xml'))
observed = [(case.get('classname'), case.get('name')) for path in reports
            for case in ET.parse(path).iterfind('testcase')]
if len(reports) != 5 or len(observed) != 17 or set(observed) != expected:
    sys.exit('Boot Logging XML 5개·원본 시험 17건 불일치')
issues = collect(source, 'line51')['issues']
print(json.dumps(dict(tests=len(observed), issues=issues), indent=2))
if not (module / 'target/jacoco.exec').stat().st_size:
    sys.exit('JaCoCo 실행 자료 없음')
sys.exit(int(sys.argv[3]) or int(bool(issues)))
PY
