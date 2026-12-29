#!/usr/bin/env bash
# 복원한 validation과 세 시험 수정안을 새 사본에서만 결합한다.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $# != 1 ]]; then
    echo '사용법: bash verification/runtime/controls/regression.sh 조립_영수증_폴더' >&2
    exit 2
fi
assembly=$1
controls="$PWD/verification/runtime/controls"
mkdir -p build/phase10
work=$(mktemp -d "$PWD/build/phase10/services-XXXXXXXX")
echo "실험 폴더: $work"
python3 -m tools.recovery43 --prepare-only --work "$work/input" \
    --assembly "$assembly/spring-modules-validation-0.9.jar" --receipt "$assembly/receipt.json" \
    > "$work/assembly.json"
source43="$work/input/source43"
repo="$work/input/maven43"
# 원본 전용 캐시에 빠진 JUnit 4 제공자만 추가한다. 센터 validation JAR은 가져오지 않는다.
surefire=org/apache/maven/surefire
rsync -a --ignore-existing "build/phase7/maven-control43/$surefire/" "$repo/$surefire/"
(
    cd "$source43"
    export GIT_CEILING_DIRECTORIES="$work/input"
    for name in security-xsd file-home offline-io; do
        git apply "$controls/$name.patch"
    done
)
python3 -m tools.runtime43_tests --source "$source43" --kind services --output "$work/inventory.json"
status=0
bash verification/runtime/services/run.sh "$source43" "$repo" "$work/run" || status=$?
if [[ ! -s "$work/run/maven.status" || $(<"$work/run/maven.status") != "$status" ]]; then
    echo '서버 초기화·시험 실행·정리 상태를 확인하세요. Maven 시험 결과로 판정할 수 없습니다.' >&2
    exit 2
fi
# Maven 실패도 XML과 전체 로그를 대조한다. 건너뜀/미실행은 성공으로 바꾸지 않는다.
python3 -m tools.runtime43_tests --source "$source43" --kind services --log "$work/run/maven.log" \
    --exit-code "$status" --output "$work/results.json"
